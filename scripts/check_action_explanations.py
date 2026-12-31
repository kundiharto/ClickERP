#!/usr/bin/env python3
"""Menjaga setiap tombol ClickERP menjelaskan akibatnya. Tidak memerlukan Odoo, database, atau pustaka tambahan.

    python3 scripts/check_action_explanations.py                 memeriksa; keluar 1 bila ada pelanggaran
    python3 scripts/check_action_explanations.py --audit         memeriksa, lalu menulis docs/ux/contextual_action_audit.json dan CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md
    python3 scripts/check_action_explanations.py --root <folder> memeriksa folder lain (dipakai ujinya)

Yang diperiksa:
  katalog     isi action_info.py yang tidak sah: tanpa cara mengoreksi, label konfirmasi umum seperti "Ya" atau "OK", kalimat terlalu panjang
  jelas       tombol di tampilan ClickERP yang mengubah data, tetapi belum dijelaskan di katalog
  konfirmasi  `confirm` yang ditulis di XML; tempatnya di katalog supaya menyebut dokumen dan akibatnya
  ikon        tombol tanpa teks di komponen layar yang tidak punya title atau aria-label
  izin        isi scripts/action_explanations_allowlist.json yang sudah tidak terpakai atau tanpa alasan

Tombol yang hanya membuka layar tidak perlu dijelaskan. Yang ditulis di ClickERP dikenali dari kodenya; sisanya, juga yang hanya mencari atau menghitung, didaftarkan di `plain`: namanya sudah cukup.
"""
import argparse
import ast
import collections
import importlib
import importlib.util
import json
import pathlib
import re
import sys
import types
from xml.etree import ElementTree

HERE = pathlib.Path(__file__).resolve().parent.parent
WRITES = {'write', 'create', 'unlink', 'copy', 'send', 'post', 'message_post', 'activity_schedule', 'action_archive', 'action_unarchive', 'toggle_active', 'execute', 'send_mail', 'commit'}
READS = {
    'ensure_one', '_', 'ref', 'get', 'browse', 'search', 'search_read', 'search_count', 'filtered', 'filtered_domain', 'mapped', 'sorted', 'sudo', 'with_context', 'with_company', '_for_xml_id',
    'check_access', 'has_group', 'has_access', 'len', 'dict', 'list', 'str', 'int', 'bool', 'sum', 'any', 'all', 'max', 'min', 'next', 'iter', 'set', 'tuple', 'format', 'join', 'literal_eval', 'update',
    'append', 'exists', '_read_group', 'today', 'context_today', 'now', 'get_str', 'get_bool', 'get_int', 'zip', 'range', 'super', 'with_user', 'UserError', 'AccessError', 'guide_error', 'settings_error',
    'items', 'values', 'keys', 'strip', 'replace', 'split', 'isoformat', 'union', 'grouped', 'pop', 'clean_context', 'getattr', 'isinstance'}
OPENERS = ('_get', 'get_', 'action_open', 'action_view', '_open', 'open_')
WORDS = re.compile(r'\b(record|state|field|unlink|odoo|wizard|stage)\b', re.I)
PURPOSE = 125


# ---------------------------------------------------------------------- katalog
def load_catalogue(root):
    """Muat semua action_info.py. `odoo` diganti tiruan: fungsi faktanya hanya didaftarkan, tidak dijalankan."""
    for name in [name for name in sys.modules if name == 'odoo' or name.startswith('odoo.')]:
        del sys.modules[name]

    class Stub(types.ModuleType):
        __path__ = []

        def __getattr__(self, name):
            if name.startswith('__'):
                raise AttributeError(name)
            return lambda *a, **k: None

    class Finder:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if (name == 'odoo' or name.startswith('odoo.')) and '.action_info.' not in name:       # berkas katalog dimuat sungguhan
                return importlib.util.spec_from_loader(name, Finder)

        @staticmethod
        def create_module(spec):
            return Stub(spec.name)

        @staticmethod
        def exec_module(module):
            pass

    spec = importlib.util.spec_from_file_location('odoo.addons.clickerp_guide.action_info', root / 'addons/clickerp_guide/action_info.py')
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    sys.meta_path.insert(0, Finder)
    where, problems = {}, []
    try:
        importlib.import_module('odoo.addons.clickerp_guide')
        sys.modules['odoo.addons.clickerp_guide.action_info'] = core
        for path in sorted([*root.glob('addons/*/action_info.py'), *root.glob('addons/*/action_info/*.py')]):
            module = path.relative_to(root / 'addons').parts[0]
            if module == 'clickerp_guide' or path.name == '__init__.py':
                continue
            before = set(core.ACTIONS)
            try:
                package = path.parent.name == 'action_info'
                name = f'odoo.addons.{module}.action_info' + (f'.{path.stem}' if package else '')
                if package and f'odoo.addons.{module}.action_info' not in sys.modules:
                    home = types.ModuleType(f'odoo.addons.{module}.action_info')     # supaya impor antarberkasnya jalan
                    home.__path__ = [str(path.parent)]
                    sys.modules[home.__name__] = home
                if name not in sys.modules:
                    part = importlib.util.spec_from_file_location(name, path)
                    sys.modules[name] = importlib.util.module_from_spec(part)
                    part.loader.exec_module(sys.modules[name])
            except Exception as error:  # noqa: BLE001
                problems.append((path, 0, f'{type(error).__name__}: {error}'))
            where.update({key: path for key in core.ACTIONS if key not in before})
            if 'action_info' not in (root / 'addons' / module / '__init__.py').read_text():
                problems.append((path, 0, 'belum diimpor di __init__.py modulnya, jadi tidak pernah dipakai'))
    finally:
        sys.meta_path.remove(Finder)
        for name in [name for name in sys.modules if name == 'odoo' or name.startswith('odoo.')]:
            del sys.modules[name]
    for (model, name), info in core.ACTIONS.items():
        text = ' '.join([info.purpose, *info.effects, info.undo, info.check])
        if len(info.purpose) > PURPOSE:
            problems.append((where[model, name], 0, f'{model} {name}: tujuannya {len(info.purpose)} huruf, paling banyak {PURPOSE}'))
        for word in set(WORDS.findall(text)):
            problems.append((where[model, name], 0, f'{model} {name}: istilah teknis "{word}"'))
    for store in (core.FACTS, core.ASKS):
        for model, name in store:
            if (model, name) in where and not core.ACTIONS[model, name].confirm:
                problems.append((where[model, name], 0, f'{model} {name}: punya fakta atau syarat bertanya, tetapi tidak pernah ditanyakan'))
    return core, where, problems


# ---------------------------------------------------------------------- kode Python
class Code:
    """Yang perlu diketahui dari Python: turunan model, model tujuan sebuah isian, dan apakah metodenya mengubah data."""

    def __init__(self, root):
        self.parents, self.comodels, self.methods = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list)
        for path in sorted(root.glob('addons/**/*.py')):
            if '/tests/' in str(path):
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ClassDef):
                    self._read(node)

    def _read(self, node):
        values, links = {}, {}
        for item in node.body:
            if isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Name):
                name = item.targets[0].id
                if name in ('_name', '_inherit'):
                    try:
                        values[name] = ast.literal_eval(item.value)
                    except ValueError:
                        continue
                elif isinstance(item.value, ast.Call) and getattr(item.value.func, 'attr', '') in ('One2many', 'Many2many', 'Many2one') and item.value.args and isinstance(item.value.args[0], ast.Constant):
                    links[name] = item.value.args[0].value
        inherit = values.get('_inherit') or []
        inherit = [inherit] if isinstance(inherit, str) else list(inherit)
        model = values.get('_name') or (inherit[0] if inherit else None)
        if not model:
            return
        self.parents[model].update(name for name in inherit if name != model)
        for name, comodel in links.items():
            self.comodels[name].add(comodel)
            self.comodels[model, name].add(comodel)
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                self.methods[model, item.name].append(item)

    def family(self, model):
        found, queue = [], [model]
        while queue:
            name = queue.pop(0)
            if name not in found:
                found.append(name)
                queue += sorted(self.parents.get(name, ()))
        return found

    def rows_of(self, models, name):
        """Model baris di sebuah isian: menurut modelnya bila dikenal, kalau tidak menurut nama isiannya."""
        exact = {comodel for model in models if model for parent in self.family(model) for comodel in self.comodels.get((parent, name), ())}
        return sorted(exact or self.comodels.get(name, ())) or [None]

    def only_opens(self, model, name):
        """Benar bila semua metodenya ditulis di ClickERP dan jelas hanya membaca lalu membuka layar."""
        nodes = [node for parent in self.family(model) for node in self.methods.get((parent, name), [])]
        return bool(nodes) and all(self._reads(node) for node in nodes)

    @staticmethod
    def _reads(node):
        for item in ast.walk(node):
            if isinstance(item, (ast.Assign, ast.AugAssign)):
                if any(isinstance(target, ast.Attribute) for target in (item.targets if isinstance(item, ast.Assign) else [item.target])):
                    return False
            if isinstance(item, ast.Call):
                name = item.func.attr if isinstance(item.func, ast.Attribute) else getattr(item.func, 'id', '')
                if name in WRITES or name not in READS and not name.startswith(OPENERS):
                    return False
        return True


# ---------------------------------------------------------------------- tampilan
def buttons(root, code):
    """Tombol `object` di semua tampilan ClickERP: (berkas, model yang mungkin, nama, teks, punya confirm sendiri)."""
    for path in sorted(root.glob('addons/*/**/*.xml')):
        if '/static/' in str(path):
            continue
        try:
            tree = ElementTree.parse(path)
        except ElementTree.ParseError:
            continue
        for record in tree.iter('record'):
            if record.get('model') != 'ir.ui.view':
                continue
            fields = {item.get('name'): item for item in record.findall('field')}
            model, arch = fields.get('model'), fields.get('arch')
            if model is None or arch is None:
                continue
            yield from _walk(path, arch, [(model.text or '').strip()], code)


def _walk(path, node, models, code):
    for item in node:
        if item.tag == 'button' and (item.get('type') or 'object') == 'object' and item.get('name') and item.get('special') is None:
            text = ' '.join(' '.join(item.itertext()).split())
            yield path, models, item.get('name'), item.get('string') or text or item.get('title') or '', item.get('confirm')
        inner = models
        if item.tag == 'field' and len(item) and item.get('name'):
            inner = code.rows_of(models, item.get('name'))
        elif item.tag == 'xpath':
            names = re.findall(r"field\[@name=['\"](\w+)['\"]\]/", item.get('expr') or '')
            inner = code.rows_of(models, names[-1]) if names else models
        yield from _walk(path, item, inner, code)


def nameless_icons(root):
    """Tombol di komponen layar yang hanya berisi ikon, tanpa keterangan yang bisa dibaca."""
    for path in sorted(root.glob('addons/*/static/src/**/*.xml')):
        try:
            tree = ElementTree.parse(path)
        except ElementTree.ParseError:
            continue
        for item in tree.iter('button'):
            told = any(item.get(name) for name in ('title', 'aria-label', 't-att-title', 't-att-aria-label', 't-attf-title', 't-attf-aria-label', 'data-tooltip', 't-att-data-tooltip'))
            spoken = any((part.text or '').strip() for part in item.iter() if part.tag != 'i') or any((part.tail or '').strip() for part in item.iter() if part is not item)
            dynamic = any(part.get(name) for part in item.iter() for name in ('t-out', 't-esc', 't-call', 't-slot')) or any(part.tag[:1].isupper() for part in item.iter())
            if not (told or spoken or dynamic):
                yield path, item.get('class') or item.get('t-on-click') or '?'


# ---------------------------------------------------------------------- periksa
def check(root):
    core, where, problems = load_catalogue(root)
    found = [('katalog', path, text) for path, _line, text in problems]
    code = Code(root)
    allowed = json.loads((root / 'scripts/action_explanations_allowlist.json').read_text()) if (root / 'scripts/action_explanations_allowlist.json').exists() else {}
    plain, own = set(allowed.get('plain', [])), allowed.get('own_confirm', {})
    by_name = collections.defaultdict(list)
    for model, name in core.ACTIONS:
        by_name[name].append(model)
    used, rows = set(), {}
    for path, models, name, label, confirm in buttons(root, code):
        info = model = None
        if models == [None]:        # model baris yang tidak dikenali dari kode ClickERP; cocokkan dari namanya saja
            model = by_name[name][0] if by_name[name] else None
            info = core.ACTIONS.get((model, name))
        for candidate in [m for m in models if m]:
            info = info or next((core.ACTIONS[parent, name] for parent in code.family(candidate) if (parent, name) in core.ACTIONS), None)
            model = model or candidate
        keys = {f'{m}|{name}' for m in models if m} | ({key for key in plain if key.endswith(f'|{name}')} if models == [None] else set())
        listed = keys & plain
        used |= listed
        reads = bool(listed) or any(code.only_opens(m, name) for m in models if m)
        if not info and not reads:
            found.append(('jelas', path, f'{"/".join(m or "?" for m in models)} {name} ("{label}") mengubah data atau tidak dikenali, tetapi belum dijelaskan'))
        if confirm:
            reasons = {key for key in {f'{m}|{name}' for m in models} | {f'{model}|{name}'} if key in own}
            used |= reasons
            if not reasons:
                found.append(('konfirmasi', path, f'{model} {name}: pindahkan `confirm` ke action_info.py'))
        row = rows.setdefault((model or '?', name), {'module': path.relative_to(root / 'addons').parts[0], 'model': model or '?', 'action': name, 'labels': [], 'files': [], 'info': info, 'reads': reads})
        row['info'] = row['info'] or info
        for key, value in (('labels', label), ('files', str(path.relative_to(root)))):
            if value and value not in row[key]:
                row[key].append(value)
    found += [('ikon', path, f'tombol "{name}" hanya berisi ikon; beri title atau aria-label') for path, name in nameless_icons(root)]
    source = root / 'scripts/action_explanations_allowlist.json'
    found += [('izin', source, f'`plain` {key} tidak dipakai lagi') for key in sorted(plain - used)]
    found += [('izin', source, f'`own_confirm` {key} tidak dipakai lagi') for key in sorted(set(own) - used)]
    found += [('izin', source, f'`own_confirm` {key} tanpa alasan') for key, why in own.items() if not (why or '').strip()]
    return found, rows, core, where


def method(info):
    if not info:
        return 'cukup namanya'
    if info.confirm:
        return 'dialog konfirmasi'
    return 'jendela isian' if info.opens else 'tooltip'


def audit(root, rows, core, where):
    out = []
    for key in sorted({*rows, *core.ACTIONS}):
        row, info = rows.get(key), core.ACTIONS.get(key) or (rows.get(key) or {}).get('info')
        source = where.get(key)
        out.append({
            'module': row['module'] if row else source.relative_to(root / 'addons').parts[0],
            'model': key[0], 'action': key[1], 'labels': row['labels'] if row else [], 'files': row['files'] if row else [],
            'described_in': str(source.relative_to(root)) if source else '', 'risk': info.risk if info else 'low',
            'purpose': info.purpose if info else '', 'effects': [*info.effects, *core.ADDED.get(key, [])] if info else [], 'undo': info.undo if info else '',
            'check': info.check if info else '', 'confirm': info.confirm if info else '', 'method': method(info), 'why_no_dialog': info.opens if info else '',
            'conditional': key in core.ASKS, 'computes_facts': key in core.FACTS, 'status': 'dijelaskan' if info else 'namanya sudah cukup'})
    return out


LEVELS = {'critical': 'Kritis', 'high': 'Tinggi', 'medium': 'Sedang', 'low': 'Rendah'}
MEANING = {'critical': 'Tidak bisa dibatalkan. Dialognya menaruh fokus di “Batal”; untuk banyak data harus dicentang dulu.', 'high': 'Berdampak ke stok, uang, pesan keluar, atau orang lain. Ditanyakan lebih dulu.',
           'medium': 'Mengubah data, tetapi mudah dikoreksi. Dijelaskan saat ditunjuk.', 'low': 'Membuka, mencari, atau menyiapkan. Dijelaskan bila namanya kurang jelas.'}
# Keadaan sebelum penjelasan tindakan ada, dihitung dari 1.554 tampilan hidup pada database berisi semua modul (30 Desember 2026).
BEFORE = {'buttons': 2350, 'menu': 239, 'help': 53, 'confirm': 145}


def report(root, items):
    cell = lambda text: ' '.join(str(text).split()).replace('|', '\\|')     # noqa: E731
    told = [item for item in items if item['purpose']]
    asked, risks = [item for item in told if item['confirm']], collections.Counter(item['risk'] for item in told)
    out = ['# Audit Penjelasan Tindakan', '',
           'Dibuat oleh `scripts/check_action_explanations.py --audit` dari katalog `action_info.py` tiap modul dan tampilannya. Jangan disunting dengan tangan. '
           'Bentuk mesinnya di [contextual_action_audit.json](contextual_action_audit.json). Cara menulisnya di [STANDAR_PANDUAN_PENGGUNA.md](../STANDAR_PANDUAN_PENGGUNA.md#8-penjelasan-tindakan).', '', '## Ringkasan', '',
           '| | Sebelum | Sesudah |', '|---|---:|---:|', f"| Tindakan yang punya penjelasan | {BEFORE['help']} | {len(told)} |",
           f"| Tindakan yang ditanyakan lebih dulu | {BEFORE['confirm']} | {len(asked)} |", f"| … di antaranya hanya pada keadaan tertentu | 0 | {sum(item['conditional'] for item in asked)} |",
           f"| … di antaranya menyebut angka dokumennya | 0 | {sum(item['computes_facts'] for item in asked)} |", '',
           f"Sebelumnya diperiksa {BEFORE['buttons']} tombol berbeda dan {BEFORE['menu']} tindakan di menu Tindakan pada database berisi semua modul. "
           f"{sum(not item['purpose'] for item in items)} tombol di tampilan ClickERP hanya membuka layar, mencari, atau menghitung; namanya sudah cukup, jadi tidak diberi penjelasan tambahan.", '',
           '| Risiko | Artinya | Jumlah |', '|---|---|---:|', *[f'| {LEVELS[risk]} | {MEANING[risk]} | {risks[risk]} |' for risk in reversed(list(risks and ('low', 'medium', 'high', 'critical')))], '',
           'Hapus dan Arsipkan di semua daftar dan formulir juga memakai dialog yang sama: jumlah datanya, data lain yang ikut terhapus, dan apakah bisa dikembalikan.', '']
    for title, levels in (('Yang berisiko tinggi dan kritis', ('critical', 'high')), ('Yang berisiko sedang dan rendah', ('medium', 'low'))):
        out += [f'## {title}', '']
        groups = collections.defaultdict(list)
        for item in told:
            if item['risk'] in levels:
                groups[item['module']].append(item)
        for module, rows in sorted(groups.items()):
            out += [f'### {module}', '', '| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |', '|---|---|---|---|---|']
            for item in rows:
                label = ' / '.join(item['labels'][:2])
                name = f"{label} · `{item['model']}` `{item['action']}`" if label else f"`{item['model']}` `{item['action']}`"
                source = (item['files'] or [item['described_in']])[0]
                how = item['method'] + (f": “{item['confirm']}”" if item['confirm'] else '') + (', bila perlu' if item['conditional'] else '')
                out.append('| ' + ' | '.join(cell(text) for text in (f'[{name}](../../{source})', LEVELS[item['risk']], item['purpose'], ' '.join([*item['effects'], item['undo']]) or 'Tidak mengubah data lain.', how)) + ' |')
            out.append('')
    return '\n'.join(out).rstrip() + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=pathlib.Path, default=HERE)
    parser.add_argument('--audit', action='store_true')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    found, rows, core, where = check(root)
    for kind, path, text in found:
        print(f'{kind:<11}{path.relative_to(root)}: {text}')
    risks = collections.Counter(info.risk for info in core.ACTIONS.values())
    print(f'{len(rows)} tombol di tampilan ClickERP, {len(core.ACTIONS)} tindakan dijelaskan ({", ".join(f"{risk} {risks[risk]}" for risk in core.RISKS)}), {len(found)} pelanggaran.')
    if args.audit:
        target = root / 'docs/ux/contextual_action_audit.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        items = audit(root, rows, core, where)
        target.write_text('[\n' + ',\n'.join(json.dumps({key: value for key, value in item.items() if value}, ensure_ascii=False) for item in items) + '\n]\n')
        (target.parent / 'CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md').write_text(report(root, items))
    return bool(found)


if __name__ == '__main__':
    sys.exit(main())
