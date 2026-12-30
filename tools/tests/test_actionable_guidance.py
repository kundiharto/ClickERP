"""Skrip penjaga petunjuk: gagal untuk yang menyuruh mencari sendiri, lulus untuk yang bertombol atau berizin."""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location('check_actionable_guidance', ROOT / 'scripts/check_actionable_guidance.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

TARGETS = {
    'menus': [{'path': ['Aplikasi', 'Konfigurasi', 'Atribut Khusus'], 'action': 'clickerp_x.action_attr'}],
    'settings': [{'path': ['Pengaturan', 'Gudang', 'Titip Jual'], 'module': 'stock', 'setting': 'titip'}],
    'setting_ids': {'stock': ['titip']}, 'actions': {'clickerp_x.action_attr': {'type': 'ir.actions.act_window', 'model': 'x', 'groups': []}}}
RAISE = "from odoo.exceptions import ValidationError\ndef f(self):\n    raise {}\n"


class ActionableGuidance(unittest.TestCase):

    def run_on(self, files, allow=None):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name, text in {'docs/ux/navigation_targets.json': json.dumps(TARGETS), 'scripts/actionable_guidance_allowlist.json': json.dumps(allow or {}), **files}.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check.main(['--root', str(root), '--audit'])
            return code, out.getvalue(), json.loads((root / 'docs/ux/actionable_guidance_audit.json').read_text())

    def python(self, statement, allow=None):
        return self.run_on({'addons/clickerp_x/models/a.py': RAISE.format(statement)}, allow)

    def test_manual_instruction_fails_with_file_and_line(self):
        code, out, audit = self.python('ValidationError("Atur di Menu ▸ Submenu")')
        self.assertEqual(code, 1)
        self.assertIn('addons/clickerp_x/models/a.py:3: [manual]', out)
        self.assertEqual(audit['items'][0]['status'], 'todo')

    def test_manual_instruction_without_arrow_fails(self):
        for text in ('Buka menu Atribut Khusus dulu', 'Isi di Pengaturan Gudang', 'Lengkapi di Atribut Khusus', 'Atur di Gudang > Konfigurasi > Umum'):
            with self.subTest(text=text):
                self.assertEqual(self.python(f'ValidationError(self.env._("{text}"))')[0], 1)

    def test_split_and_formatted_messages_are_read_whole(self):
        self.assertEqual(self.python('ValidationError(self.env._("Belum diatur. "\n        "Atur di Menu ▸ Submenu."))')[0], 1)
        self.assertEqual(self.python('ValidationError(f"{self.name} diatur di Menu ▸ Submenu")')[0], 1)

    def test_ordinary_error_passes(self):
        self.assertEqual(self.python('ValidationError("Jumlahnya harus lebih dari nol.")')[0], 0)

    def test_converted_error_passes_and_is_listed(self):
        code, _out, audit = self.python('guide_error(self.env, "Atur di Konfigurasi ▸ Atribut Khusus.", "clickerp_x.action_attr", "Buka", {"default_x": 1})')
        self.assertEqual(code, 0)
        item, = audit['items']
        self.assertEqual((item['status'], item['target_action_xmlid_or_route'], item['prefilter_context']), ('converted', 'clickerp_x.action_attr', "{'default_x': 1}"))

    def test_unknown_action_path_or_setting_fails(self):
        self.assertIn('[aksi]', self.python('guide_error(self.env, "Belum ada.", "clickerp_x.action_hilang", "Buka")')[1])
        self.assertIn('[jalur]', self.python('guide_error(self.env, "Atur di Menu ▸ Lama.", "clickerp_x.action_attr", "Buka")')[1])
        self.assertIn('[aksi]', self.python('settings_error(self.env, "Belum nyala.", "stock", "bagian_hilang")')[1])
        self.assertEqual(self.python('settings_error(self.env, "Nyalakan di Pengaturan ▸ Gudang ▸ Titip Jual.", "stock", "titip")')[0], 0)

    def test_action_written_in_the_repository_is_known(self):
        code, *_rest = self.run_on({
            'addons/clickerp_x/models/a.py': RAISE.format('guide_error(self.env, "Belum ada.", "clickerp_x.action_baru", "Buka")'),
            'addons/clickerp_x/views/a.xml': '<odoo><record id="action_baru" model="ir.actions.act_window"/></odoo>'})
        self.assertEqual(code, 0)

    def test_allowlist_needs_a_reason_and_must_still_be_used(self):
        entry = {'file': 'addons/clickerp_x/models/a.py', 'contains': 'Menu ▸ Submenu', 'reason': 'Bukan di ClickERP.'}
        text = 'ValidationError("Atur di Menu ▸ Submenu")'
        self.assertEqual(self.python(text, {'exceptions': [entry]})[0], 0)
        self.assertEqual(self.python(text, {'exceptions': [{**entry, 'reason': ' '}]})[0], 1)
        self.assertIn('tidak terpakai', self.python('ValidationError("Lain")', {'exceptions': [entry]})[1])

    def test_banner_needs_its_link_component(self):
        view = '<odoo><record id="v" model="ir.ui.view"><field name="arch" type="xml"><form><div class="alert">Atur di Konfigurasi ▸ Atribut Khusus.{}</div></form></field></record></odoo>'
        self.assertEqual(self.run_on({'addons/clickerp_x/views/a.xml': view.format('')})[0], 1)
        self.assertEqual(self.run_on({'addons/clickerp_x/views/a.xml': view.format('<widget name="clickerp_guide_links"/>')})[0], 0)

    def test_loose_python_text_must_say_where_it_shows(self):
        files = {'addons/clickerp_x/models/a.py': 'NOTE = "Atur di Konfigurasi ▸ Atribut Khusus."\n'}
        self.assertEqual(self.run_on(files)[0], 1)
        self.assertEqual(self.run_on(files, {'shown_in': {'addons/clickerp_x/models/a.py': 'Banner'}})[0], 0)

    def test_repository_is_clean(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.main([])
        self.assertEqual(code, 0, out.getvalue())


if __name__ == '__main__':
    unittest.main()
