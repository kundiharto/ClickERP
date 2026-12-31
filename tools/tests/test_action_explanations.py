"""Penjaga penjelasan tindakan: gagal untuk tombol yang mengubah data tanpa penjelasan, lulus untuk yang hanya membuka layar."""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location('check_action_explanations', ROOT / 'scripts/check_action_explanations.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

MODEL = """from odoo import fields, models


class Sewa(models.Model):
    _name = 'x.sewa'
    _inherit = ['x.dasar']

    line_ids = fields.One2many('x.sewa.baris', 'sewa_id')

    def action_confirm(self):
        self.write({'state': 'done'})

    def action_open(self):
        return {'type': 'ir.actions.act_window', 'res_id': self.id}


class Baris(models.Model):
    _name = 'x.sewa.baris'

    def action_drop(self):
        self.unlink()


class Dasar(models.AbstractModel):
    _name = 'x.dasar'

    def action_ask(self):
        self.state = 'waiting'
"""
IMPORT = 'from odoo.addons.clickerp_guide.action_info import describe, facts\n'
CONFIRM = "describe('x.sewa', 'action_confirm', 'high', 'Mengonfirmasi sewa.', undo='Klik “Batalkan”.', confirm='Ya, Konfirmasi Sewa')\n"


class ActionExplanations(unittest.TestCase):

    def run_on(self, buttons, catalogue='', allow=None, extra=None, init='from . import action_info\n'):
        view = f"""<odoo><record id="v" model="ir.ui.view"><field name="model">x.sewa</field><field name="arch" type="xml"><form>{buttons}</form></field></record></odoo>"""
        files = {
            'addons/clickerp_guide/action_info.py': (ROOT / 'addons/clickerp_guide/action_info.py').read_text(), 'addons/clickerp_x/__init__.py': init, 'addons/clickerp_x/models/a.py': MODEL,
            'addons/clickerp_x/views/a.xml': view, 'addons/clickerp_x/action_info.py': IMPORT + catalogue, 'scripts/action_explanations_allowlist.json': json.dumps(allow or {}), **(extra or {})}
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check.main(['--root', str(root), '--audit'])
            return code, out.getvalue(), json.loads((root / 'docs/ux/contextual_action_audit.json').read_text()), (root / 'docs/ux/CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md').read_text()

    def button(self, name, more=''):
        return f'<button name="{name}" type="object" string="Tombol" {more}/>'

    def test_a_button_that_changes_data_needs_an_explanation(self):
        code, out, _audit, _text = self.run_on(self.button('action_confirm'))
        self.assertEqual(code, 1)
        self.assertIn('jelas      addons/clickerp_x/views/a.xml: x.sewa action_confirm', out)
        self.assertEqual(self.run_on(self.button('action_confirm'), CONFIRM)[0], 0)

    def test_a_button_that_only_opens_a_screen_does_not(self):
        self.assertEqual(self.run_on(self.button('action_open'))[0], 0)

    def test_buttons_in_rows_belong_to_the_row(self):
        rows = f'<field name="line_ids"><list>{self.button("action_drop")}</list></field>'
        self.assertIn('x.sewa.baris action_drop', self.run_on(rows)[1])
        self.assertEqual(self.run_on(rows, "describe('x.sewa.baris', 'action_drop', 'medium', 'Menghapus baris.', undo='Tambah lagi.')\n")[0], 0)

    def test_an_explanation_on_the_parent_model_counts(self):
        self.assertEqual(self.run_on(self.button('action_ask'), "describe('x.dasar', 'action_ask', 'medium', 'Meminta persetujuan.', undo='Klik “Batalkan”.')\n")[0], 0)

    def test_a_confirmation_belongs_in_the_catalogue(self):
        button = self.button('action_confirm', 'confirm="Yakin?"')
        self.assertIn('konfirmasi', self.run_on(button, CONFIRM)[1])
        self.assertEqual(self.run_on(button, CONFIRM, {'own_confirm': {'x.sewa|action_confirm': 'Hanya tombol ini.'}})[0], 0)
        self.assertEqual(self.run_on(button, CONFIRM, {'own_confirm': {'x.sewa|action_confirm': ' '}})[0], 1)

    def test_vague_or_incomplete_entries_are_refused(self):
        for entry in (
                "describe('x.sewa', 'action_confirm', 'high', 'Mengonfirmasi sewa.', undo='Klik “Batalkan”.', confirm='Ya')\n",
                "describe('x.sewa', 'action_confirm', 'high', 'Mengonfirmasi sewa.', confirm='Ya, Konfirmasi Sewa')\n",
                "describe('x.sewa', 'action_confirm', 'high', 'Mengonfirmasi sewa.', undo='Klik “Batalkan”.')\n",
                "describe('x.sewa', 'action_confirm', 'medium', 'Mengubah state dokumen.', undo='Klik “Batalkan”.')\n",
                CONFIRM.replace("'high'", "'medium'").replace(", confirm='Ya, Konfirmasi Sewa'", '') + "\n\n@facts('x.sewa', 'action_confirm')\ndef _(records):\n    return []\n"):
            with self.subTest(entry=entry):
                code, out, _audit, _text = self.run_on(self.button('action_confirm'), entry)
                self.assertEqual(code, 1)
                self.assertIn('katalog', out)

    def test_a_catalogue_that_is_never_imported_is_reported(self):
        self.assertIn('belum diimpor', self.run_on(self.button('action_confirm'), CONFIRM, init='')[1])

    def test_catalogue_files_may_share_helpers(self):
        """Dulu berkas yang mengimpor tetangganya terlewat diam-diam."""
        extra = {'addons/clickerp_y/__init__.py': 'from . import action_info\n', 'addons/clickerp_y/action_info/__init__.py': 'from . import a, b\n',
                 'addons/clickerp_y/action_info/a.py': IMPORT + "from .b import TEXT\ndescribe('x.sewa', 'action_confirm', 'medium', TEXT, undo='Ulangi.')\n",
                 'addons/clickerp_y/action_info/b.py': IMPORT + "TEXT = 'Mengonfirmasi sewa.'\ndescribe('x.sewa', 'action_lain', 'low', TEXT)\n"}
        code, out, audit, _text = self.run_on(self.button('action_confirm'), extra=extra)
        self.assertEqual((code, {item['action'] for item in audit}), (0, {'action_confirm', 'action_lain'}), out)

    def test_icon_only_buttons_need_a_name(self):
        path = 'addons/clickerp_x/static/src/a.xml'
        icon = '<templates><t t-name="x"><button t-on-click="this.x"{}><i class="oi" data-icon="delete"/>{}</button></t></templates>'
        self.assertIn('ikon', self.run_on('', extra={path: icon.format('', '')})[1])
        for attrs, text in ((' title="Hapus"', ''), (' aria-label="Hapus"', ''), ('', 'Hapus')):
            self.assertEqual(self.run_on('', extra={path: icon.format(attrs, text)})[0], 0)

    def test_unused_exceptions_are_reported(self):
        self.assertIn('x.sewa|action_lama tidak dipakai lagi', self.run_on(self.button('action_open'), allow={'plain': ['x.sewa|action_lama']})[1])

    def test_the_report_lists_purpose_consequence_and_risk(self):
        _code, _out, audit, text = self.run_on(self.button('action_confirm'), CONFIRM)
        item, = audit
        self.assertEqual((item['module'], item['risk'], item['method'], item['confirm']), ('clickerp_x', 'high', 'dialog konfirmasi', 'Ya, Konfirmasi Sewa'))
        self.assertIn('| Tinggi | Mengonfirmasi sewa. | Klik “Batalkan”. | dialog konfirmasi: “Ya, Konfirmasi Sewa” |', text)

    def test_the_real_repository_is_clean(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.main([])
        self.assertEqual(code, 0, out.getvalue())


if __name__ == '__main__':
    unittest.main()
