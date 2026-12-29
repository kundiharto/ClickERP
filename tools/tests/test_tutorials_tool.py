"""Tes alat Pusat Panduan: python3 -m unittest discover -s tools/tests

Setiap tes menyalin isi sungguhan ke folder sementara, merusak satu hal, lalu memastikan alatnya menolak dengan pesan yang tepat.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = ROOT / 'tools/tutorials_tool.py'
SECRET = 'RAHASIA-BAGIAN-DELAPAN'
KEYS = re.compile(r'API_KEY|TOKEN|SECRET|ANTHROPIC|OPENAI|GEMINI', re.I)

spec = importlib.util.spec_from_file_location('markdown_help', ROOT / 'addons/clickerp_help/markdown.py')
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


class ToolCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='panduan-'))
        self.addCleanup(shutil.rmtree, self.root)
        self.base = self.root / 'docs/tutorials'
        shutil.copytree(ROOT / 'docs/tutorials', self.base)
        shutil.copytree(ROOT / 'addons/clickerp_help/content', self.root / 'addons/clickerp_help/content')
        for name in ('tutorial/src/assets/layar', 'addons/clickerp_help/static/panduan'):      # ribuan KB; cukup ditautkan
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).symlink_to(ROOT / name)
        for name in ('cakupan.mjs', 'bab.mjs'):
            target = self.root / 'tutorial/src/data' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / 'tutorial/src/data' / name, target)
        # berkas bukti cukup ada; isinya dibaca dari repo asli lewat tautan
        for name in ('addons', 'odoo', 'docs', 'tools', 'tutorial', 'deploy'):
            source = ROOT / name
            target = self.root / name
            if source.is_dir():
                target.mkdir(exist_ok=True)
                for child in source.iterdir():
                    if not (target / child.name).exists():
                        os.symlink(child, target / child.name)
        self.pilot = next(p for p in sorted(self.base.glob('roles/*/*.md')))
        self.use_sample_friction()

    def use_sample_friction(self):
        """Daftar buatan: yang asli tidak ikut di repo, dan tes harus sama hasilnya dengan atau tanpa berkas itu."""
        shutil.rmtree(self.base / '_friction', ignore_errors=True)
        cases = {}
        for path in [*self.base.glob('roles/*/*.md'), *self.base.glob('end-to-end/*.md')]:
            text = path.read_text(encoding='utf-8')
            self.route = re.search(r'url: "([^"]+)"', text)[1].removesuffix('/new')
            for ref in re.findall(r'FRIC-[A-Z0-9-]+', re.search(r'friction_refs: \[([^\]]*)\]', text)[1]):
                cases.setdefault(ref, []).append(path.stem)
        items = [{
            'id': ref, 'tutorial_ids': codes, 'route_url': self.route, 'module_key': 'clickerp_help', 'title': f'Temuan buatan {ref}',
            'evidence': [{'path': 'docs/tutorials/README.md:1', 'what': 'bukti buatan'}], 'evidence_type': 'code_verified', 'confidence': 'high', 'pain_signals': ['retype_data'],
            'observed_steps': ['langkah satu', 'langkah dua'], 'control_steps': ['langkah dua'], 'current_steps_count': 2, 'target_steps_count': 1,
            'proposed_solution_type': 'ux_smart_default', 'proposed_permission_mode': 'always_on_default', 'requires_ai': False, 'deterministic_why_not': '', 'effort': 'S',
            'frequency': 'daily', 'error_risk': 'low', 'priority': 'P2', 'business_impact': 'Dampak buatan.', 'required_permission': 'base.group_user',
            'solution_brief': 'Penyelesaian buatan untuk tes.', 'success_metric': 'Ukuran buatan.', 'verification_requirement': 'Cara periksa buatan.', 'status': 'open',
        } for ref, codes in sorted(cases.items())]
        (self.base / '_friction/bagian-8').mkdir(parents=True)
        (self.base / '_friction/friction_backlog.json').write_text(json.dumps({'items': items}), encoding='utf-8')
        (self.base / f'_friction/bagian-8/{self.pilot.stem}.md').write_text(f'**{SECRET}** {items[0]["id"]}\n', encoding='utf-8')
        code, out = self.run_tool('build-index')
        self.assertEqual(code, 0, out)

    def run_tool(self, *args):
        env = {k: v for k, v in os.environ.items() if not KEYS.search(k)}
        done = subprocess.run([sys.executable, str(TOOL), '--root', str(self.root), *args], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout + done.stderr

    def refuse(self, text):
        code, out = self.run_tool('validate')
        self.assertNotEqual(code, 0, out)
        self.assertIn(text, out)
        before = (self.base / '_index/tutorials_index.json').read_bytes()
        code, out = self.run_tool('build-index')
        self.assertNotEqual(code, 0, 'build-index harus ikut menolak')
        self.assertEqual(before, (self.base / '_index/tutorials_index.json').read_bytes(), 'indeks lama tidak boleh tertimpa')

    def edit(self, old, new, path=None, count=1):
        path = path or self.pilot
        text = path.read_text(encoding='utf-8')
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, count), encoding='utf-8')

    def head(self, name, value):
        text = self.pilot.read_text(encoding='utf-8')
        text, hits = re.subn(rf'^{name}:.*$', f'{name}: {value}', text, count=1, flags=re.M)
        self.assertEqual(hits, 1)
        self.pilot.write_text(text, encoding='utf-8')

    def friction(self, change):
        path = self.base / '_friction/friction_backlog.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        change(data['items'])
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')


class TestValid(ToolCase):
    def test_repo_is_valid_and_deterministic(self):
        code, out = self.run_tool('validate')
        self.assertEqual(code, 0, out)
        files = [p for folder in (self.base, self.root / 'addons/clickerp_help/content') for p in folder.rglob('*') if p.is_file()]
        before = {p: p.read_bytes() for p in files}
        for _round in range(2):
            code, out = self.run_tool('build-index')
            self.assertEqual(code, 0, out)
            self.assertEqual(before, {p: p.read_bytes() for p in files})

    def test_works_without_the_private_list(self):
        """Salinan repo publik tidak memuat daftar kelemahan: semua perintah tetap jalan dan berkas yang di-commit tidak berubah."""
        pack = self.root / 'addons/clickerp_help/content'
        self.assertIn(SECRET, (pack / f'internal/{self.pilot.stem}.md').read_text(encoding='utf-8'))
        shutil.rmtree(self.base / '_friction')
        shutil.rmtree(pack / 'internal')
        (pack / 'friction_backlog.json').unlink()
        files = {p: p.read_bytes() for folder in (self.base, pack) for p in folder.rglob('*') if p.is_file()}
        for command in ('validate', 'build-index', 'rekap'):
            code, out = self.run_tool(command)
            self.assertEqual(code, 0, out)
        self.assertIn('tanpa daftar friction', self.run_tool('validate')[1])
        self.assertEqual(files, {p: p.read_bytes() for folder in (self.base, pack) for p in folder.rglob('*') if p.is_file()})

    def test_public_files_do_not_describe_the_private_list(self):
        self.friction(lambda items: items[0].update(title=f'{SECRET} di judul'))
        self.assertEqual(self.run_tool('build-index')[0], 0)
        pack = self.root / 'addons/clickerp_help/content'
        private = (self.base / '_friction', pack / 'internal', pack / 'friction_backlog.json')
        for folder in (self.base, pack):
            for path in folder.rglob('*'):
                if path.is_file() and not any(path == p or p in path.parents for p in private):
                    text = path.read_text(encoding='utf-8')
                    self.assertNotIn(SECRET, text, path.name)
                    self.assertNotIn('friction_summary', text, path.name)

    def test_registry_coverage(self):
        index = json.loads((self.base / '_index/tutorials_index.json').read_text(encoding='utf-8'))
        cases = index['tutorials']
        self.assertGreaterEqual(len(cases), 60)
        self.assertGreaterEqual(sum(c['primary_role'] == 'end-to-end' for c in cases), 6)
        for role in index['roles']:
            if role['slug'] != 'end-to-end':
                self.assertEqual({c['level'] for c in cases if c['primary_role'] == role['slug']}, {'L1', 'L2', 'L3', 'L4'}, role['slug'])
        for case in cases:
            waiting = case['feature_status'] in ('missing', 'stub', 'disabled')
            self.assertEqual(case['availability'] == 'gap_waiting_feature', waiting, case['id'])
            if waiting:
                self.assertFalse(case['deep_links'] or case['menu_paths'], case['id'])

    def test_internal_part_is_kept_apart(self):
        content = self.root / 'addons/clickerp_help/content'
        for path in (content / 'isi').glob('*.md'):
            self.assertNotIn('FRIC-', path.read_text(encoding='utf-8'))
            self.assertNotIn('PR Produk', path.read_text(encoding='utf-8'))
        for case in json.loads((content / 'tutorials_index.json').read_text(encoding='utf-8'))['tutorials']:
            self.assertNotIn('fric', case['searchable_text'].split())


class TestLinks(ToolCase):

    def test_a_link_opens_the_menu_of_its_reader(self):
        """Satu layar bisa punya dua menu. Yang dipakai menu pembaca utamanya, bukan yang kebetulan tertulis lebih dulu."""
        index = json.loads((self.base / '_index/tutorials_index.json').read_text(encoding='utf-8'))
        entries = json.loads((self.base / '_audit/actual_menu_map.json').read_text(encoding='utf-8'))['entries']
        packs, menus = {r['slug']: set(r['rbac']) for r in index['roles']}, {e['menu_xmlid']: e for e in entries}
        seen = lambda entry, item: packs[item['primary_role']] & set(entry['visible_to_roles'])      # noqa: E731
        locked = [f'{item["id"]} {link["label"]}' for item in index['tutorials'] for link in item['deep_links']
                  if not seen(menus[link['menu_xmlid']], item) and any(seen(e, item) for e in entries if e['route_url'] == link['url'])]
        self.assertEqual(locked, [])

    def test_the_wrong_permission_for_a_shared_screen_is_refused(self):
        path = next(self.base.glob('roles/*/SLP-L2-04.md'))
        text = path.read_text(encoding='utf-8')
        path.write_text(re.sub(r'(action_bond"\n\s+required_permissions: )\[[^]]*\]', r'\1[account.group_account_readonly]', text), encoding='utf-8')
        code, out = self.run_tool('validate')
        self.assertNotEqual(code, 0)
        self.assertIn('SLP-L2-04', out)
        self.assertIn('izin deep link', out)


class TestInvalid(ToolCase):
    def test_duplicate_id(self):
        shutil.copy(self.pilot, self.pilot.with_name('salinan.md'))
        self.refuse('sudah dipakai')

    def test_duplicate_registry_code(self):
        path = self.base / 'REGISTRY.md'
        row = next(line for line in path.read_text(encoding='utf-8').split('\n') if line.startswith('| `'))
        self.edit(row, f'{row}\n{row}', path)
        self.refuse('sudah dipakai di baris')

    def test_missing_front_matter_field(self):
        text = self.pilot.read_text(encoding='utf-8')
        self.pilot.write_text(re.sub(r'^summary:.*\n', '', text, count=1, flags=re.M), encoding='utf-8')
        self.refuse('summary wajib diisi')

    def test_empty_front_matter_field(self):
        self.head('summary', '""')
        self.refuse('summary terlalu pendek')

    def test_wrong_level(self):
        self.head('level', 'L9')
        self.refuse('level bernilai "L9"')

    def test_wrong_status(self):
        self.head('status', 'selesai')
        self.refuse('status bernilai "selesai"')

    def test_gap_is_not_a_writable_status(self):
        self.head('status', 'gap_waiting_feature')
        self.refuse('status bernilai "gap_waiting_feature"')

    def test_missing_heading(self):
        self.edit('## 5. Aturan & Guardrail di Balik Layar', '### Aturan')
        self.refuse('bagian "## 5. Aturan & Guardrail di Balik Layar" tidak ada')

    def test_unknown_route(self):
        self.edit('url: "/odoo/', 'url: "/odoo/karangan-')
        self.refuse('tidak ada di peta menu')

    def test_open_redirect(self):
        original = self.pilot.read_text(encoding='utf-8')
        for url in ('https://evil.example', '//evil.example', '/\\evil.example', 'javascript:alert(1)', '/odoo/../web/session/logout', '/odoo/%2e%2e/web'):
            with self.subTest(url=url):
                self.pilot.write_text(re.sub(r'url: "[^"]*"', lambda _m: f'url: {json.dumps(url)}', original, count=1), encoding='utf-8')
                self.refuse('bukan alamat relatif di dalam aplikasi')

    def test_verified_needs_working_screen(self):
        url = re.search(r'url: "([^"]+)"', self.pilot.read_text(encoding='utf-8'))[1].removesuffix('/new')
        path = self.base / '_audit/actual_menu_map.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        for entry in data['entries']:
            if entry['route_url'] == url:
                entry['implementation_status'] = 'disabled'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        code, out = self.run_tool('validate')
        self.assertNotEqual(code, 0)
        self.assertIn('berstatus disabled', out)

    def test_script_and_bad_link_in_body(self):
        original = self.pilot.read_text(encoding='utf-8')
        for payload, message in (('<script>alert(1)</script>', 'HTML mentah'), ('<img src=x onerror=alert(1)>', 'HTML mentah'), ('[klik](javascript:alert(1))', 'tidak diizinkan'),
                                 ('[klik](https://evil.example)', 'tidak diizinkan')):
            with self.subTest(payload=payload):
                self.pilot.write_text(original.replace('## 3. ', f'{payload}\n\n## 3. ', 1), encoding='utf-8')
                self.refuse(message)

    def test_unknown_friction_ref(self):
        self.edit('friction_refs: [', 'friction_refs: [FRIC-XX-99, ')
        self.refuse('FRIC-XX-99 tidak ada di friction_backlog.json')

    def test_friction_code_in_public_part(self):
        self.edit('## 3. ', 'Lihat FRIC-SO-01.\n\n## 3. ')
        self.refuse('hanya boleh disebut di _friction/')

    def test_internal_section_in_public_article(self):
        with self.pilot.open('a', encoding='utf-8') as handle:
            handle.write('\n## 8. Peluang Penyederhanaan & Otomasi (PR Produk)\n\nUsulan.\n')
        self.refuse('pindahkan ke _friction/bagian-8/')

    def test_internal_section_without_article(self):
        (self.base / '_friction/bagian-8/SLB-L4-99.md').write_text('Usulan.', encoding='utf-8')
        self.refuse('tidak punya artikel')

    def test_duplicate_friction(self):
        self.friction(lambda items: items.append(dict(items[0])))
        self.refuse('id kembar')

    def test_friction_enum(self):
        self.friction(lambda items: items[0].update(priority='P9'))
        self.refuse('priority bernilai "P9"')

    def test_ai_needs_reason(self):
        self.friction(lambda items: items[0].update(requires_ai=True, proposed_solution_type='ai_byok_assist', proposed_permission_mode='ai_draft_human_confirm', deterministic_why_not='  '))
        self.refuse('deterministic_why_not')

    def test_control_step_cannot_disappear(self):
        self.friction(lambda items: next(i for i in items if i['control_steps']).update(target_steps_count=0))
        self.refuse('menghapus langkah kendali')

    def test_simplified_friction_shortens_tutorial(self):
        self.pilot = next(p for p in sorted(self.base.glob('roles/*/*.md')) if 'friction_refs: [FRIC-' in p.read_text(encoding='utf-8'))
        ref = re.search(r'friction_refs: \[(FRIC-[A-Z0-9-]+)', self.pilot.read_text(encoding='utf-8'))[1]
        self.friction(lambda items: next(i for i in items if i['id'] == ref).update(status='done_simplified', resolution_evidence=['tes lulus']))
        self.head('current_step_count', '40')
        self.refuse('perpendek langkahnya')

    def test_stale_package(self):
        path = next((self.root / 'addons/clickerp_help/content/isi').glob('*.md'))
        path.write_text('usang', encoding='utf-8')
        code, out = self.run_tool('validate')
        self.assertNotEqual(code, 0)
        self.assertIn('build-index', out)


class TestImages(ToolCase):
    """Gambar panduan berasal dari situs tutorial, dan dikemas ke modulnya supaya aplikasi tidak bergantung pada internet."""

    def setUp(self):
        super().setUp()
        self.packed = self.root / 'addons/clickerp_help/static/panduan'
        self.packed.unlink()
        self.pictures = self.base / 'gambar.json'

    def put(self, data):
        self.pictures.write_text(json.dumps(data), encoding='utf-8')

    def test_only_used_pictures_are_packed(self):
        self.put({'SLB-L1-01': [{'nama': 'bank/01-impor', 'alt': 'Jendela Impor Mutasi Bank'}]})
        self.assertEqual(self.run_tool('build-index')[0], 0)
        self.assertEqual([str(p.relative_to(self.packed)) for p in self.packed.rglob('*.webp')], ['bank/01-impor.webp'])
        index = json.loads((self.root / 'addons/clickerp_help/content/tutorials_index.json').read_text(encoding='utf-8'))
        images = {t['id']: t['images'] for t in index['tutorials'] if t['images']}
        self.assertEqual(images, {'SLB-L1-01': [{'src': '/clickerp_help/static/panduan/bank/01-impor.webp', 'alt': 'Jendela Impor Mutasi Bank'}]})
        self.put({})
        code, out = self.run_tool('validate')
        self.assertEqual(code, 1, out)
        self.assertIn('tidak punya sumber lagi', out)
        self.assertEqual(self.run_tool('build-index')[0], 0)
        self.assertFalse(list(self.packed.rglob('*.webp')))

    def test_wrong_picture_is_refused(self):
        for data, text in (({'SLB-L9-99': []}, 'kasusnya tidak ada'), ({'SLB-L1-01': [{'nama': 'bank/99-hilang', 'alt': 'Layar yang tidak ada'}]}, 'gambarnya tidak ada'),
                           ({'SLB-L1-01': [{'nama': '../logo', 'alt': 'Keluar dari foldernya'}]}, 'gambarnya tidak ada'), ({'SLB-L1-01': [{'nama': 'bank/01-impor', 'alt': 'Bank'}]}, 'teks alternatif')):
            with self.subTest(text=text):
                self.put(data)
                self.refuse(text)


class TestReview(ToolCase):
    """Tutorial terverifikasi kehilangan tandanya begitu layarnya berubah, dan mendapatkannya lagi hanya lewat `verifikasi`."""

    def change_map(self, change):
        path = self.base / '_audit/actual_menu_map.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        url = re.search(r'url: "([^"]+)"', self.pilot.read_text(encoding='utf-8'))[1].removesuffix('/new')
        for entry in data['entries']:
            if entry['route_url'] == url:
                change(entry)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')

    def state(self):
        index = json.loads((self.base / '_index/tutorials_index.json').read_text(encoding='utf-8'))
        return next(t for t in index['tutorials'] if t['id'] == self.pilot.stem)['review_state']

    def test_changed_button_needs_review(self):
        if not re.search(r'^status: verified', self.pilot.read_text(encoding='utf-8'), re.M):
            self.skipTest('pilot pertama belum terverifikasi')
        self.assertEqual(self.run_tool('tinjau', '--ketat')[0], 0)
        self.assertEqual(self.state(), 'current')
        self.change_map(lambda entry: entry['key_actions'].append('Tombol Baru Sekali'))
        code, out = self.run_tool('tinjau', '--ketat')
        self.assertNotEqual(code, 0)
        self.assertIn(self.pilot.stem, out)
        self.assertEqual(self.run_tool('build-index')[0], 0)
        self.assertEqual(self.state(), 'needs_review')
        self.assertEqual(self.run_tool('verifikasi', self.pilot.stem, '--tanggal', '2026-12-31')[0], 0)
        self.assertEqual(self.run_tool('build-index')[0], 0)
        self.assertEqual(self.state(), 'current')


class TestMarkdown(unittest.TestCase):
    def test_hostile_markup(self):
        for text in ('<script>alert(1)</script>', '<img src=x onerror=alert(1)>', '[a](javascript:alert(1))', '[a](JaVaScRiPt:alert(1))', '[a](//evil.example)',
                     '[a](https://evil.example)', '[a](/odoo/../../etc)', '[a](/odoo/%2e%2e/x)', '[a](data:text/html,x)', '| <svg onload=x> | b |\n|---|---|\n| c | d |'):
            with self.subTest(text=text):
                html = md.render(text)
                self.assertNotRegex(html, r'<(script|img|svg|iframe)')
                self.assertNotRegex(html, r'href="(?!/odoo/|/help/|https://kundiharto\.github\.io/ClickERP/)')

    def test_numbering_continues_after_quote(self):
        self.assertIn('<ol start="3">', md.render('1. a\n2. b\n\n> estafet\n\n3. c'))

    def test_plain_markup(self):
        self.assertIn('<strong>Baru</strong>', md.render('Klik **Baru**.'))
        self.assertIn('href="/odoo/sales"', md.render('[Penawaran](/odoo/sales)'))


if __name__ == '__main__':
    unittest.main()
