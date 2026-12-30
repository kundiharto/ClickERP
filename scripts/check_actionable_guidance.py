#!/usr/bin/env python3
"""Menjaga petunjuk ClickERP tetap bisa diklik. Tidak memerlukan Odoo, database, atau pustaka tambahan.

    python3 scripts/check_actionable_guidance.py                 memeriksa; keluar 1 bila ada pelanggaran
    python3 scripts/check_actionable_guidance.py --audit         memeriksa, lalu menulis docs/ux/actionable_guidance_audit.json
    python3 scripts/check_actionable_guidance.py --root <folder> memeriksa folder lain (dipakai ujinya)

Yang diperiksa:
  manual   galat (UserError, ValidationError, AccessError) yang menyuruh mencari menu sendiri, tanpa guide_error/settings_error
  jalur    jalur "A ▸ B ▸ C" yang tidak ada di menu maupun Pengaturan, jadi tidak bisa dijadikan tombol
  aksi     ID XML aksi, modul, atau id bagian Pengaturan yang dipakai helper tetapi tidak terdaftar
  izin     isi scripts/actionable_guidance_allowlist.json yang tanpa alasan atau sudah tidak terpakai: `exceptions` untuk petunjuk yang memang
           tidak bisa diberi tombol, `shown_in` untuk teks Python yang tombolnya muncul di tempat tampilnya

Daftar tujuan dibaca dari docs/ux/navigation_targets.json (dibuat scripts/navigation_targets.py) ditambah aksi yang ditulis di addons/.
"""
import argparse
import ast
import collections
import importlib.util
import json
import pathlib
import re
import sys
from xml.parsers import expat

HERE = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('guide_paths', HERE / 'addons/clickerp_guide/lib/paths.py')
paths = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paths)

ERRORS = {'UserError', 'ValidationError', 'AccessError'}
SETTINGS = 'base_setup.action_general_configuration'
HELPERS = {'guide_error', 'guide_note', 'guide_toast', 'settings_error'}
SEP = re.compile(r'\s[▸›‣]\s')
# Kata yang menyuruh ke tempat lain, walau tanpa tanda ▸
ORDER = re.compile(r'\b(?:di|ke|lewat|dari|pada|[Bb]uka) (?:menu|halaman|layar) (?:“|")?(?!ClickERP)[A-Z]|\b(?:di|ke|lewat|dari) (?:Pengaturan|Konfigurasi)\b|[A-Za-z] (?:>|->|→) [A-Z]\w+ (?:>|->|→) ')
GENERIC = {'Dokumen', 'Produk', 'Kontak', 'Laporan', 'Pesanan', 'Label', 'Tim', 'Tahap', 'Kategori', 'Aturan', 'Karyawan', 'Target', 'Riwayat', 'Tugas', 'Proyek', 'Lokasi', 'Jurnal', 'Pembayaran', 'Barcode', 'Vendor', 'Pelanggan', 'Bank', 'Tagihan', 'Faktur', 'Peran', 'WhatsApp', 'Persetujuan', 'Penjualan', 'Penawaran', 'Pembelian', 'Rekonsiliasi', 'Website', 'Kalender', 'Peralatan', 'Pencadangan'}
SKIP_CALLS = {'debug', 'info', 'error', 'exception', 'critical', 'getLogger', 'compile', 'execute', 'has_group', 'ref'}


class Node:
    def __init__(self, tag, attrib, line, parent):
        self.tag, self.attrib, self.line, self.parent, self.text, self.tail, self.kids = tag, attrib, line, parent, '', '', []

    def walk(self):
        yield self
        for kid in self.kids:
            yield from kid.walk()

    def content(self):
        return self.text + ''.join(kid.content() + kid.tail for kid in self.kids)

    def up(self):
        node = self
        while node:
            yield node
            node = node.parent


def parse_xml(path):
    parser, stack, roots = expat.ParserCreate(), [], []

    def start(tag, attrib):
        node = Node(tag, attrib, parser.CurrentLineNumber, stack[-1] if stack else None)
        (stack[-1].kids if stack else roots).append(node)
        stack.append(node)

    def data(text):
        node = stack[-1]
        if node.kids:
            node.kids[-1].tail += text
        else:
            node.text += text
    parser.StartElementHandler, parser.EndElementHandler, parser.CharacterDataHandler = start, lambda tag: stack.pop(), data
    parser.Parse(path.read_bytes(), True)
    return roots[0]


def text_of(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return ''.join(text_of(value) if isinstance(value, ast.Constant) else '…' for value in node.values)
    if isinstance(node, ast.BinOp):
        return text_of(node.left) + (text_of(node.right) if isinstance(node.op, ast.Add) else '')
    if isinstance(node, ast.IfExp):
        return ' '.join(filter(None, [text_of(node.body), text_of(node.orelse)]))
    return ''


def name_of(func):
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ''


def squeeze(text):
    return ' '.join(str(text).split())


class Targets:
    def __init__(self, root):
        source = root / 'docs/ux/navigation_targets.json'
        data = json.loads((source if source.exists() else HERE / 'docs/ux/navigation_targets.json').read_text())
        self.actions, self.setting_ids = data['actions'], data['setting_ids']
        self.menus = [(tuple(item['path']), item['action'], '', '') for item in data['menus']]
        self.settings = [(tuple(item['path']), None, item['module'], item['setting']) for item in data['settings']]
        self.labels = sorted({path[-1] for path, *_rest in self.menus if path[-1] not in GENERIC and len(path[-1]) > 7}, key=len, reverse=True)
        self.named = re.compile(r'(?<!“)\b(?:di|ke|lewat|dari|[Bb]uka|[Ll]ihat) (?:menu |halaman |daftar )?[“"]?(' + '|'.join(map(re.escape, self.labels)) + r')\b') if self.labels else None

    def add_repo_actions(self, addons):
        for path in addons.glob('*/**/*.xml'):
            if 'tests' in path.parts or b'ir.actions.' not in path.read_bytes():
                continue
            module = path.relative_to(addons).parts[0]
            for node in parse_xml(path).walk():
                if node.tag == 'record' and node.attrib.get('model', '').startswith('ir.actions.') and node.attrib.get('id'):
                    self.actions.setdefault(f"{module}.{node.attrib['id']}" if '.' not in node.attrib['id'] else node.attrib['id'], {'type': node.attrib['model'], 'model': '', 'groups': []})

    def find(self, text):
        """[(label, aksi, konteks)] untuk jalur di teks."""
        out = []
        for spot in paths.find_paths(text, self.menus, self.settings):
            targets = {entry[1:] for entry in spot}
            if len(targets) == 1:
                extra = f'module={spot[0][2]}' + (f', bagian={spot[0][3]}' if spot[0][3] else '') if spot[0][2] else ''
                out.append((' ▸ '.join(spot[0][0]), spot[0][1] or SETTINGS, extra))
        return out


class Scan:
    def __init__(self, root, targets, allow):
        self.root, self.addons, self.targets, self.allow, self.shown = root, root / 'addons', targets, allow.get('exceptions', []), allow.get('shown_in', {})
        self.problems, self.items, self.used, self.modules, self.placed = [], [], set(), set(), set()

    # ------------------------------------------------------------------ pencatatan
    def allowed(self, file, text):
        for index, entry in enumerate(self.allow):
            if entry.get('file') == file and entry.get('contains') and entry['contains'] in text:
                self.used.add(index)
                return entry
        return None

    def problem(self, file, line, kind, message):
        self.problems.append((file, line, kind, message))

    def item(self, file, line, surface, text, label='', action='', context='', status='todo', fallback=False, note=''):
        self.items.append({
            'module': file.split('/')[1], 'file': file, 'line': line, 'surface_type': surface, 'current_text': squeeze(text)[:600], 'target_menu_label': label,
            'target_action_xmlid_or_route': action, 'prefilter_context': context,
            'required_group_or_perm': ', '.join(self.targets.actions.get(action, {}).get('groups', []))[:300] or ('hak model tujuan' if action else ''),
            'rbac_fallback_needed': fallback, 'status': status, **({'note': note} if note else {})})

    def is_manual(self, text):
        return bool(SEP.search(text) or ORDER.search(text) or self.targets.named and self.targets.named.search(text))

    def loose_text(self, file, line, surface, text, linked):
        """Teks yang bukan galat: jalurnya harus nyata. `linked`: permukaannya menampilkan tombol dari jalur itu."""
        if not SEP.search(text) or not re.search(r'[A-Za-z]{3}', text):
            return
        entry = self.allowed(file, text)
        if entry:
            self.item(file, line, surface, text, status=entry.get('status', 'no_target_gap'), note=entry['reason'])
            return
        found = self.targets.find(text)
        if not found:
            self.problem(file, line, 'jalur', f'Jalur menu tidak dikenali: “{squeeze(text)[:140]}”')
            return
        indirect = surface in ('python_text', 'field_help')
        place = self.shown.get(file) if indirect else None
        if indirect:
            self.placed.add(file)
            if not place:
                linked = False
                self.problem(file, line, 'manual', f'Belum tercatat di mana teks ini tampil dan bagaimana tombolnya muncul (shown_in): “{squeeze(text)[:120]}”')
        for label, action, context in found:
            self.item(file, line, surface, text, label, action, context, 'converted' if linked else 'todo', True, note=place or '')

    # ------------------------------------------------------------------ Python
    def python(self, path):
        file, tree = str(path.relative_to(self.root)), ast.parse(path.read_text())
        parent = {kid: node for node in ast.walk(tree) for kid in ast.iter_child_nodes(node)}
        done = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and name_of(node.func) in HELPERS:
                self.helper(file, node)
                done |= {id(kid) for kid in ast.walk(node)}
            elif isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and name_of(node.exc.func) == 'RedirectWarning' and len(node.exc.args) > 2:
                texts = [text_of(kid) for kid in ast.walk(node.exc.args[0]) if isinstance(kid, (ast.Constant, ast.JoinedStr))]
                self.item(file, node.lineno, 'RedirectWarning', ' '.join(filter(None, texts)), action='aksi yang disusun di kode', status='already_clickable')
                done |= {id(kid) for kid in ast.walk(node)}
        for node in ast.walk(tree):
            if id(node) in done or not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call) or name_of(node.exc.func) not in ERRORS:
                continue
            # rangkaian literal utuh lebih dulu, supaya teks yang dipotong ke beberapa baris tetap terbaca
            text = squeeze(' '.join(filter(None, (text_of(kid) for kid in ast.walk(node.exc) if isinstance(kid, (ast.Constant, ast.JoinedStr)) and not isinstance(parent.get(kid), ast.JoinedStr)))))
            done |= {id(kid) for kid in ast.walk(node)}
            if not self.is_manual(text):
                continue
            entry = self.allowed(file, text)
            if entry:
                self.item(file, node.lineno, name_of(node.exc.func), text, status=entry.get('status', 'no_target_gap'), note=entry['reason'])
            else:
                self.problem(file, node.lineno, 'manual', f'Galat menyuruh mencari sendiri: “{text[:140]}”. Pakai guide_error atau settings_error.')
                self.item(file, node.lineno, name_of(node.exc.func), text)
        for node in ast.walk(tree):
            if id(node) in done or not isinstance(node, (ast.Constant, ast.JoinedStr)) or isinstance(parent.get(node), (ast.JoinedStr, ast.FormattedValue)):
                continue
            if isinstance(parent.get(node), ast.Expr):
                continue        # docstring
            up, surface, skip = parent.get(node), 'python_text', False
            while up and not isinstance(up, (ast.stmt,)):
                if isinstance(up, ast.keyword) and up.arg == 'help':
                    surface = 'field_help'
                if isinstance(up, ast.Call):
                    skip = skip or name_of(up.func) in SKIP_CALLS
                    surface = name_of(up.func) if name_of(up.func) in ('message_post', 'activity_schedule', 'message_notify') else surface
                up = parent.get(up)
            if not skip:
                # tampil di dialog galat, di samping <GuideLinks/>, atau di halaman yang memakainya
                self.loose_text(file, node.lineno, surface, text_of(node), linked=True)

    def helper(self, file, call):
        name, args = name_of(call.func), call.args
        keywords = {key.arg: key.value for key in call.keywords}
        if len(args) < 3:
            return
        text = squeeze(' '.join(filter(None, (text_of(kid) for kid in ast.walk(args[1]) if isinstance(kid, (ast.Constant, ast.JoinedStr))))))
        target = text_of(args[2])
        if name == 'settings_error':
            setting = text_of(args[3]) if len(args) > 3 else text_of(keywords.get('setting'))
            if target not in self.targets.setting_ids:
                self.problem(file, call.lineno, 'aksi', f'Pengaturan aplikasi “{target}” tidak terdaftar')
            elif setting and setting not in self.targets.setting_ids[target]:
                self.problem(file, call.lineno, 'aksi', f'Bagian Pengaturan “{setting}” tidak ada di aplikasi “{target}”')
            action, context, label = SETTINGS, f'module={target}' + (f', bagian={setting}' if setting else ''), 'Pengaturan'
        else:
            action, context = target, '; '.join([ast.unparse(args[4])] if len(args) > 4 else []) + '; '.join(f'{key}={ast.unparse(value)}' for key, value in keywords.items() if key in ('context', 'domain', 'res_id'))
            label = next((' ▸ '.join(path) for path, xmlid, *_rest in self.targets.menus if xmlid == action), '')
            if not isinstance(args[2], ast.Constant):
                return      # helper yang meneruskan tujuannya; diperiksa di pemanggilnya
            if action not in self.targets.actions:
                self.problem(file, call.lineno, 'aksi', f'Aksi “{action}” tidak terdaftar')
        if SEP.search(text) and not self.targets.find(text) and not self.allowed(file, text):
            self.problem(file, call.lineno, 'jalur', f'Jalur menu tidak dikenali: “{text[:140]}”')
        surface = {'guide_note': 'chatter_activity', 'guide_toast': 'toast'}.get(name) or (ast.unparse(keywords['kind']) if 'kind' in keywords else 'UserError')
        self.item(file, call.lineno, surface, text, label, action, context, 'converted', True)

    # ------------------------------------------------------------------ XML dan JavaScript
    INLINE = {'b', 'i', 'em', 'strong', 'span', 'br', 'a', 'code', 'u', 'small', 't', 'widget', 'GuideLinks', 'button', 'field'}

    def xml(self, path):
        file, root = str(path.relative_to(self.root)), parse_xml(path)
        component = 'static' in path.parts
        for node in root.walk():
            for key, value in node.attrib.items():
                if key in ('help', 'title', 'placeholder', 'confirm', 'string', 'data-tooltip', 'options') and SEP.search(value):
                    self.loose_text(file, node.line, f'attr_{key}', value, linked=key == 'options' or any(k.attrib.get('name') == 'clickerp_guide_links' for k in node.walk()))
            if node.tag in ('odoo', 'data', 'record', 'templates') or not SEP.search(node.content()) or any(SEP.search(kid.content()) and kid.tag not in self.INLINE for kid in node.kids):
                continue
            if node.tag in self.INLINE and node.tag != 'field' and node.parent and node.parent.tag not in ('odoo', 'data', 'record', 'templates'):
                continue
            chain = list(node.up())
            field = next((n for n in chain if n.tag == 'field' and n.attrib.get('name')), None)
            record = next((n for n in chain if n.tag == 'record'), None)
            model = record.attrib.get('model', '') if record else ''
            marker = any(n.tag == 'GuideLinks' or n.attrib.get('name') == 'clickerp_guide_links' or n.tag == 'a' and '/odoo/action-' in n.attrib.get('href', '') for n in node.walk())
            if model == 'clickerp.guide.rule':
                surface, linked = 'guide_rule', field is not None and field.attrib['name'] in ('steps', 'body', 'reader_body')
            elif model.startswith('ir.actions.') and field is not None and field.attrib['name'] == 'help':
                surface, linked = 'empty_state', True
            elif any('alert' in n.attrib.get('class', '').split() for n in chain):
                surface, linked = 'banner', marker
            else:
                surface, linked = 'component' if component else 'form_text', marker
            text = squeeze(node.content())
            if not linked and not self.allowed(file, text):
                self.problem(file, node.line, 'manual', f'Petunjuk tanpa tombol: “{text[:140]}”. Tambahkan <widget name="clickerp_guide_links"/> atau <GuideLinks/>.')
            self.loose_text(file, node.line, surface, text, linked)

    def javascript(self, path):
        file, source = str(path.relative_to(self.root)), path.read_text()
        code = re.sub(r'/\*.*?\*/|(?m:^\s*//.*$)', lambda match: re.sub(r'[^\n]', ' ', match[0]), source, flags=re.S)
        for match in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'|`([^`]*)`', code):
            text = next(group for group in match.groups() if group is not None)
            if SEP.search(text):
                self.loose_text(file, code[:match.start()].count('\n') + 1, 'javascript', text, linked=True)

    def run(self):
        for path in sorted(self.addons.glob('*/**/*')):
            if not path.is_file() or path.suffix not in ('.py', '.xml', '.js') or 'tests' in path.parts or 'migrations' in path.parts or 'content' in path.parts or 'lib' in path.parts and 'static' in path.parts:
                continue
            self.modules.add(path.relative_to(self.addons).parts[0])
            if path.suffix == '.py':
                self.python(path)
            elif path.suffix == '.xml':
                self.xml(path)
            elif path.suffix == '.js' and 'static' in path.parts:
                self.javascript(path)
        for index, entry in enumerate(self.allow):
            if not str(entry.get('reason') or '').strip():
                self.problem('scripts/actionable_guidance_allowlist.json', 0, 'izin', f"Pengecualian tanpa alasan: {entry.get('file')}")
            elif index not in self.used:
                self.problem('scripts/actionable_guidance_allowlist.json', 0, 'izin', f"Pengecualian tidak terpakai lagi: {entry.get('file')} “{entry.get('contains')}”")
        for file in sorted(set(self.shown) - self.placed):
            self.problem('scripts/actionable_guidance_allowlist.json', 0, 'izin', f'Catatan tempat tampil tidak terpakai lagi: {file}')
        return self


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=pathlib.Path, default=HERE)
    parser.add_argument('--audit', action='store_true')
    options = parser.parse_args(argv)
    root = options.root.resolve()
    allowlist = root / 'scripts/actionable_guidance_allowlist.json'
    targets = Targets(root)
    targets.add_repo_actions(root / 'addons')
    scan = Scan(root, targets, json.loads(allowlist.read_text()) if allowlist.exists() else {}).run()
    for file, line, kind, message in sorted(scan.problems):
        print(f'{file}:{line}: [{kind}] {message}')
    counts = collections.Counter(item['status'] for item in scan.items)
    if options.audit:
        out = root / 'docs/ux/actionable_guidance_audit.json'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({'modules_scanned': sorted(scan.modules), 'summary': dict(counts), 'items': scan.items}, ensure_ascii=False, indent=1) + '\n')
    print(f"{len(scan.modules)} modul diperiksa. " + ', '.join(f'{key} {value}' for key, value in sorted(counts.items())) + f'. Pelanggaran: {len(scan.problems)}.')
    return 1 if scan.problems else 0


if __name__ == '__main__':
    sys.exit(main())
