#!/usr/bin/env python3
"""Alat Pusat Panduan ClickERP. Hanya pustaka standar, tanpa jaringan, tanpa AI, dan hasilnya selalu sama untuk masukan yang sama.

    python3 tools/tutorials_tool.py validate          periksa semua isi; keluar 1 bila ada yang salah
    python3 tools/tutorials_tool.py build-index       tulis ulang semua berkas turunan (indeks, tabel, dan isi modul clickerp_help)
    python3 tools/tutorials_tool.py tinjau            tutorial terverifikasi yang layarnya berubah sejak diperiksa (--ketat: keluar 1)
    python3 tools/tutorials_tool.py verifikasi <ID>   catat bahwa tutorial sudah diperiksa ulang terhadap layar sekarang
    python3 tools/tutorials_tool.py peta <mentah>     gabungkan hasil tools/tutorials_audit.py dengan catatan audit
    python3 tools/tutorials_tool.py rekap             jumlah kasus per peran, level, dan status

Alur kerja lengkap: docs/tutorials/README.md
"""
import argparse
import hashlib
import importlib.util
import json
import re
import sys
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('clickerp_help_markdown', ROOT / 'addons/clickerp_help/markdown.py')
md = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(md)

SECTIONS = ['1. Kartu Identitas', '2. Skenario Lapangan', '3. Latihan Langsung di Data Sandbox 2026', '4. Langkah Penyelesaian & Titik Estafet',
            '5. Aturan & Guardrail di Balik Layar', '6. Jebakan Umum & Rencana Darurat (Fallback)', '7. Checklist Selesai dengan Benar']
INTERNAL_SECTION = '8. Peluang Penyederhanaan & Otomasi (PR Produk)'
COLUMNS = ['Kode', 'Judul', 'Peran terkait', 'Kategori', 'Modul', 'Menu', 'Fitur', 'Tutorial', 'Akses', 'Masalah lapangan']
FEATURE = ('active', 'partial', 'stub', 'disabled', 'missing')
STATUS = ('planned', 'draft', 'verified', 'deprecated')
USABLE = ('active', 'partial')
READY = ('draft', 'verified')
CODE = re.compile(r'[A-Z0-9]{3}-L[1-4]-[0-9]{2}')
FRIC = re.compile(r'FRIC-[A-Z0-9]{2,6}-[0-9]{2}')
PICTURE = re.compile(r'[a-z0-9-]+/[a-z0-9-]+')
CORE_NAME = re.compile(r'odoo', re.I)


class Fault(Exception):
    pass


# ------------------------------------------------------------------ pembaca
def scalar(text):
    text = text.strip()
    if text in ('null', '~', ''):
        return None
    if text in ('true', 'false'):
        return text == 'true'
    if re.fullmatch(r'-?\d+', text):
        return int(text)
    if text[0] == '[':
        if text[-1] != ']':
            raise Fault(f'daftar tidak ditutup: {text}')
        parts = re.findall(r'"(?:[^"\\]|\\.)*"|[^,\[\]]+', text[1:-1])
        return [scalar(p) for p in parts if p.strip()]
    if text[0] == '"':
        try:
            return json.loads(text)
        except ValueError:
            raise Fault(f'tanda kutip tidak benar: {text}') from None
    if text[0] in '{&*!|>\'%@`' or ': ' in text or ' #' in text:
        raise Fault(f'tulis nilai ini di dalam tanda kutip ganda: {text}')
    return text


def front_matter(text):
    """Bagian kecil YAML yang dipakai kepala tutorial: `kunci: nilai`, `[a, b]`, daftar `- nilai`, dan daftar objek. Bentuk lain ditolak."""
    match = re.match(r'---\n(.*?)\n---\n(.*)\Z', text, re.S)
    if not match:
        raise Fault('berkas harus diawali kepala YAML di antara dua baris ---')
    data, key, item = {}, None, None
    for number, line in enumerate(match[1].split('\n'), 2):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        top = re.match(r'([a-z_]+):(?: (.*))?$', line)
        entry = re.match(r'  - (.*)$', line)
        field = re.match(r'(?:  - |    )([a-z_]+):(?: (.*))?$', line)
        if top:
            key, item = top[1], None
            if key in data:
                raise Fault(f'baris {number}: {key} ditulis dua kali')
            data[key] = scalar(top[2]) if (top[2] or '').strip() else []
        elif key is not None and isinstance(data[key], list) and entry:
            if field:
                item = {field[1]: scalar(field[2] or '')}
                data[key].append(item)
            else:
                item = None
                data[key].append(scalar(entry[1]))
        elif item is not None and field:
            item[field[1]] = scalar(field[2] or '')
        else:
            raise Fault(f'baris {number} tidak dikenali: {line.strip()}')
    return data, match[2]


def check_schema(value, schema, where=''):
    """Pemeriksa JSON Schema untuk kata kunci yang dipakai di _schemas/. Kata kunci lain menghentikan alat, bukan diam-diam dilewati."""
    known = {'$schema', 'title', 'type', 'additionalProperties', 'required', 'properties', 'pattern', 'minLength', 'maxLength', 'enum', 'uniqueItems', 'items', 'minItems', 'minimum'}
    if set(schema) - known:
        raise SystemExit(f'Kata kunci skema belum didukung: {sorted(set(schema) - known)}')
    names = {str: 'string', bool: 'boolean', int: 'integer', list: 'array', dict: 'object', type(None): 'null'}
    kinds = schema.get('type')
    kinds = [kinds] if isinstance(kinds, str) else kinds
    label = where or 'isi'
    if kinds and names.get(type(value)) not in kinds:
        return [f'{label} harus bertipe {"/".join(kinds)}']
    out = []
    if 'enum' in schema and value not in schema['enum']:
        out.append(f'{label} bernilai "{value}", yang boleh: {", ".join(schema["enum"])}')
    if isinstance(value, str):
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            out.append(f'{label} "{value}" tidak sesuai pola {schema["pattern"]}')
        if len(value) < schema.get('minLength', 0):
            out.append(f'{label} terlalu pendek')
        if len(value) > schema.get('maxLength', 10 ** 9):
            out.append(f'{label} lebih dari {schema["maxLength"]} huruf')
    if isinstance(value, int) and not isinstance(value, bool) and value < schema.get('minimum', value):
        out.append(f'{label} harus paling sedikit {schema["minimum"]}')
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0):
            out.append(f'{label} tidak boleh kosong')
        if schema.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            out.append(f'{label} memuat nilai kembar')
        for number, child in enumerate(value, 1):
            out += check_schema(child, schema.get('items', {}), f'{label}[{number}]')
    if isinstance(value, dict):
        out += [f'{name} wajib diisi' for name in schema.get('required', []) if name not in value]
        for name, child in value.items():
            if name in schema.get('properties', {}):
                out += check_schema(child, schema['properties'][name], f'{where}.{name}' if where else name)
            elif schema.get('additionalProperties') is False:
                out.append(f'{name} tidak dikenal')
    return out


def normalize(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False) + '\n'


def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


# ------------------------------------------------------------------ isi repo
class Library:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.base = self.root / 'docs/tutorials'
        self.pack = self.root / 'addons/clickerp_help/content'
        # Gambarnya milik situs tutorial. Yang dipakai panduan dikemas ke modulnya, supaya tampil tanpa internet.
        self.pictures, self.shots = self.root / 'tutorial/src/assets/layar', self.root / 'addons/clickerp_help/static/panduan'
        self.errors, self.warnings = [], []
        self.schema = self.json('_schemas/tutorial.schema.json')
        self.friction_schema = self.json('_schemas/friction.schema.json')
        self.roles = self.json('_schemas/roles.json')['roles']
        self.map = self.json('_audit/actual_menu_map.json')
        # Daftar kelemahan tidak ikut di repo (.gitignore). Tanpa folder itu semua perintah tetap jalan, hanya tanpa bagian internal.
        self.private = self.base / '_friction'
        self.has_friction = (self.private / 'friction_backlog.json').is_file()
        self.friction = self.json('_friction/friction_backlog.json') if self.has_friction else {'items': []}
        lock = self.base / '_index/verifikasi.json'
        self.lock = json.loads(lock.read_text(encoding='utf-8')) if lock.exists() else {}
        self.by_code = {r['code']: r for r in self.roles}
        self.by_menu = {e['menu_xmlid']: e for e in self.map['entries']}
        self.by_route = {}
        for entry in self.map['entries']:
            self.by_route.setdefault(entry['route_url'], []).append(entry)
        self.paths = {e['menu_path']: e for e in self.map['entries']}
        self.images = self.json('gambar.json')
        self.registry = self.read_registry()
        self.articles = self.read_articles()
        self.internal = {p.stem: p.read_text(encoding='utf-8').strip() for p in sorted(self.private.glob('bagian-8/*.md'))} if self.has_friction else {}

    def json(self, name):
        try:
            return json.loads((self.base / name).read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise SystemExit(f'{name}: {error}') from None

    def error(self, where, text):
        self.errors.append(f'{where}: {text}')

    # ---- registry
    def read_registry(self):
        out, role, waiting = {}, None, False
        names = {r['name']: r['code'] for r in self.roles}
        for number, line in enumerate((self.base / 'REGISTRY.md').read_text(encoding='utf-8').split('\n'), 1):
            if line.startswith('## '):
                role = names.get(line[3:].split(' (')[0].strip())
            elif line.startswith('### '):
                waiting = line[4:].strip().lower().startswith('menunggu fitur')
            elif role and re.match(r'\| *`?[A-Z0-9]{3}-L', line):
                cells = [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
                where = f'REGISTRY.md:{number}'
                if len(cells) != len(COLUMNS):
                    self.error(where, f'harus {len(COLUMNS)} kolom, ditemukan {len(cells)}')
                    continue
                row = dict(zip(COLUMNS, cells))
                code = row['Kode'].strip('`')
                if code in out:
                    self.error(where, f'kode {code} sudah dipakai di baris {out[code]["line"]}')
                    continue
                split = lambda text: [] if text in ('', '-', '—') else [p.strip().strip('`') for p in text.split(',')]  # noqa: E731
                out[code] = {'id': code, 'line': number, 'role': role, 'title': row['Judul'], 'related': split(row['Peran terkait']), 'category': row['Kategori'],
                             'modules': split(row['Modul']), 'menus': split(row['Menu']), 'feature_status': row['Fitur'], 'status': row['Tutorial'],
                             'visibility': row['Akses'], 'problem': row['Masalah lapangan'], 'waiting': waiting}
        return out

    def check_registry(self):
        props = self.schema['properties']
        for code, row in self.registry.items():
            where = f'REGISTRY.md:{row["line"]} {code}'
            if not CODE.fullmatch(code) or code[:3] != row['role']:
                self.error(where, 'kode tidak sesuai pola atau berada di bagian peran yang salah')
            for name, value, allowed in (('Kategori', row['category'], props['category']['enum']), ('Akses', row['visibility'], props['visibility']['enum']),
                                         ('Fitur', row['feature_status'], FEATURE), ('Tutorial', row['status'], STATUS)):
                if value not in allowed:
                    self.error(where, f'{name} bernilai "{value}", yang boleh: {", ".join(allowed)}')
            if not row['title'] or not row['problem']:
                self.error(where, 'judul dan masalah lapangan wajib diisi')
            for other in row['related']:
                if other not in self.by_code or other == 'E2E':
                    self.error(where, f'peran {other} tidak dikenal')
            for module in row['modules']:
                if module not in self.map['modules']:
                    self.error(where, f'modul {module} tidak ada di peta menu')
            usable = row['feature_status'] in USABLE
            if usable == row['waiting']:
                self.error(where, 'baris dengan fitur active/partial ditulis di "Siap ditulis"; selain itu di "Menunggu fitur"')
            if usable and not row['menus']:
                self.error(where, 'fitur active/partial wajib menyebut menunya')
            if row['feature_status'] == 'missing' and row['menus']:
                self.error(where, 'fitur missing tidak boleh menunjuk menu')
            for menu in row['menus']:
                entry = self.by_menu.get(menu)
                if not entry:
                    self.error(where, f'menu {menu} tidak ada di peta menu')
                elif usable and entry['implementation_status'] not in USABLE:
                    self.error(where, f'menu {menu} berstatus {entry["implementation_status"]}, tidak bisa dipakai untuk fitur {row["feature_status"]}')
            if row['status'] in READY and code not in self.articles:
                self.error(where, f'berstatus {row["status"]} tetapi berkasnya tidak ada')
            if row['status'] in READY and not usable:
                self.error(where, f'tutorial {row["status"]} tidak boleh untuk fitur {row["feature_status"]}')
            if row['status'] == 'planned' and code in self.articles:
                self.error(where, 'berkasnya sudah ada, jadi statusnya bukan planned')

    # ---- artikel
    def read_articles(self):
        out = {}
        for path in sorted([*self.base.glob('roles/*/*.md'), *self.base.glob('end-to-end/*.md')]):
            where = str(path.relative_to(self.base))
            try:
                data, body = front_matter(path.read_text(encoding='utf-8'))
            except Fault as fault:
                self.error(where, str(fault))
                continue
            code = data.get('id')
            if not isinstance(code, str):
                self.error(where, 'id wajib diisi')
                continue
            if code in out:
                self.error(where, f'id {code} sudah dipakai {out[code]["where"]}')
                continue
            parts = re.split(r'^## (.+)$', body, flags=re.M)
            out[code] = {'where': where, 'path': path, 'data': data, 'body': body, 'intro': parts[0].strip(),
                         'sections': [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts), 2)]}
        return out

    def entries_for(self, url):
        """Entri peta untuk satu alamat. `/new` membuka formulir kosong dari daftar yang punya tombol Baru (pola dinamis yang didokumentasikan)."""
        if url in self.by_route:
            return self.by_route[url]
        if url.endswith('/new'):
            return [e for e in self.by_route.get(url[:-4], []) if 'Baru' in e['key_actions']]
        return []

    def entry_for(self, link, role):
        """Satu layar bisa punya beberapa menu, misalnya milik Penjualan dan milik Keuangan. Yang dipakai menu yang terlihat oleh peran utamanya,
        lalu yang izinnya sama dengan yang tertulis di panduannya."""
        packs, wanted = set(role['rbac']), sorted(link['required_permissions'])
        return max(self.entries_for(link['url']), key=lambda e: (bool(packs & set(e['visible_to_roles'])), sorted(e['required_permissions']) == wanted))

    def check_articles(self):
        fric = {f.get('id'): f for f in self.friction['items']}
        for code, art in self.articles.items():
            data, where = art['data'], art['where']
            faults = check_schema(data, self.schema)
            for fault in faults:
                self.error(where, fault)
            row = self.registry.get(code)
            if not row:
                self.error(where, f'{code} belum ada di REGISTRY.md')
            if faults or not row:
                continue
            role = self.by_code[row['role']]
            folder = 'end-to-end' if code.startswith('E2E') else f'roles/{role["slug"]}'
            if str(art['path'].parent.relative_to(self.base)) != folder or art['path'].stem != code:
                self.error(where, f'letakkan berkas di {folder}/{code}.md')
            same = {'title': row['title'], 'status': row['status'], 'category': row['category'], 'visibility': row['visibility'], 'level': code.split('-')[1],
                    'primary_role': role['slug'], 'department': role['department']}
            for name, value in same.items():
                if data[name] != value:
                    self.error(where, f'{name} "{data[name]}" tidak sama dengan REGISTRY.md/kode ("{value}")')
            if [self.by_code[c]['slug'] for c in row['related'] if c in self.by_code] != data['related_roles']:
                self.error(where, 'related_roles tidak sama dengan REGISTRY.md')
            if data['modules'] != row['modules']:
                self.error(where, 'modules tidak sama dengan REGISTRY.md')
            if data['visibility'] == 'role_restricted' and not data['required_permissions']:
                self.error(where, 'visibility role_restricted wajib menyebut required_permissions')
            for group in data['required_permissions']:
                if group not in self.map['groups'] and group not in self.map['roles']:
                    self.error(where, f'izin {group} tidak ada di peta menu')
            for path in data['menu_paths']:
                if path not in self.paths:
                    self.error(where, f'menu "{path}" tidak ada di peta menu')
            self.check_links(where, data)
            self.check_body(where, data, art)
            if data['status'] == 'verified' and not data['last_verified_at']:
                self.error(where, 'tutorial verified wajib punya last_verified_at')
            if data['status'] == 'verified' and code not in self.lock:
                self.error(where, f'belum ada catatan verifikasi; jalankan: tools/tutorials_tool.py verifikasi {code}')
            for name in data.get('evidence_files', []):
                if not (self.root / name).is_file():
                    self.error(where, f'berkas bukti {name} tidak ada')
            refs = data.get('friction_refs', [])
            for ref in sorted(set(refs) | set(FRIC.findall(self.internal.get(code, '')))) if self.has_friction else ():
                if ref not in fric:
                    self.error(where, f'{ref} tidak ada di friction_backlog.json')
                elif fric[ref].get('status') == 'done_simplified' and data.get('current_step_count', 0) > fric[ref].get('target_steps_count', 0) > 0:
                    self.error(where, f'{ref} sudah disederhanakan: perpendek langkahnya dan perbarui current_step_count')
            if data.get('friction_level', 'smooth') != 'smooth' and not refs:
                self.error(where, 'friction_level selain smooth wajib menyebut friction_refs')

    def check_links(self, where, data):
        for link in data['deep_links']:
            url = link['url']
            if not md.internal_route(url):
                self.error(where, f'deep link {url} bukan alamat relatif di dalam aplikasi')
                continue
            entries = self.entries_for(url)
            if not entries:
                self.error(where, f'deep link {url} tidak ada di peta menu')
                continue
            usable = [e for e in entries if e['implementation_status'] in USABLE]
            if data['status'] == 'verified' and not usable:
                self.error(where, f'tutorial verified menunjuk {url} yang berstatus {entries[0]["implementation_status"]}')
            role = next((r for r in self.roles if r['slug'] == data['primary_role']), None)
            entry = self.entry_for(link, role) if role else entries[0]
            if sorted(link['required_permissions']) != sorted(entry['required_permissions']):
                self.error(where, f'izin deep link {url} tidak sama dengan peta menu: {entry["required_permissions"]}')
        known = {label for link in data['deep_links'] for e in self.entries_for(link['url']) for label in e['key_actions']}
        for button in data.get('key_buttons', []):
            if button not in known:
                self.error(where, f'tombol "{button}" tidak ada di layar yang ditautkan')

    def check_body(self, where, data, art):
        titles = [title for title, _text in art['sections']]
        if data['status'] in READY:
            for title in SECTIONS:
                if title not in titles:
                    self.error(where, f'bagian "## {title}" tidak ada')
                elif not dict(art['sections'])[title]:
                    self.error(where, f'bagian "{title}" kosong')
            if [t for t in titles if t in SECTIONS] != SECTIONS and all(t in titles for t in SECTIONS):
                self.error(where, 'urutan bagian tidak sesuai templat')
        for title in titles:
            if title == INTERNAL_SECTION:
                self.error(where, f'bagian 8 terbaca publik di sini; pindahkan ke _friction/bagian-8/{data["id"]}.md')
            elif title not in SECTIONS:
                self.error(where, f'bagian "{title}" tidak dikenal templat')
        if art['intro']:
            self.error(where, 'tidak boleh ada teks sebelum bagian pertama')
        if FRIC.search(art['body']):
            self.error(where, 'kode FRIC hanya boleh disebut di _friction/, yang tidak ikut di repo')
        text = art['body'] + '\n\n' + self.internal.get(data['id'], '')
        for tag in md.raw_html(text):
            self.error(where, f'HTML mentah tidak didukung: {tag}')
        urls = {link['url'] for link in data['deep_links']}
        for url in md.links(text):
            if not md.safe_url(url):
                self.error(where, f'tautan {url} tidak diizinkan')
            elif url.startswith('/odoo/') and url not in urls:
                self.error(where, f'tautan {url} harus terdaftar di deep_links')
            elif url.startswith('/help/') and url.split('/')[2].split('?')[0] not in self.registry:
                self.error(where, f'tautan {url} menunjuk kasus yang tidak ada')
        seen = ' '.join([data['title'], data['summary'], data['sandbox_anchor'] or '', re.sub(r'\]\([^)]*\)', ']', re.sub(r'`[^`]*`', '', text))])
        if CORE_NAME.search(seen):
            self.error(where, 'teks yang dibaca pengguna tidak menyebut nama inti ERP')

    # ---- friction
    def check_images(self):
        for code, images in self.images.items():
            if code not in self.registry:
                self.error(f'gambar.json {code}', 'kasusnya tidak ada')
            for image in images:
                if not PICTURE.fullmatch(image['nama']) or not (self.pictures / f'{image["nama"]}.webp').is_file():
                    self.error(f'gambar.json {code}', f'gambarnya tidak ada: {image["nama"]}')
                elif len(image.get('alt', '')) < 15:
                    self.error(f'gambar.json {code}', f'{image["nama"]} belum punya teks alternatif yang jelas')

    def check_friction(self):
        seen = set()
        for code in self.internal:
            if code not in self.articles:
                self.error(f'_friction/bagian-8/{code}.md', 'tidak punya artikel')
        for number, item in enumerate(self.friction['items'], 1):
            where = f'friction_backlog.json {item.get("id") or "#%d" % number}'
            faults = check_schema(item, self.friction_schema)
            for fault in faults:
                self.error(where, fault)
            if item.get('id') in seen:
                self.error(where, 'id kembar')
            seen.add(item.get('id'))
            if item.get('requires_ai') is True and not str(item.get('deterministic_why_not') or '').strip():
                self.error(where, 'requires_ai true wajib menjelaskan deterministic_why_not')
            if faults:
                continue
            if not self.entries_for(item['route_url']):
                self.error(where, f'route {item["route_url"]} tidak ada di peta menu')
            if item['module_key'] not in self.map['modules']:
                self.error(where, f'modul {item["module_key"]} tidak ada di peta menu')
            if item['observed_steps'] and len(item['observed_steps']) != item['current_steps_count']:
                self.error(where, 'current_steps_count tidak sama dengan jumlah observed_steps')
            if not item['observed_steps'] and item['evidence_type'] == 'code_verified':
                self.error(where, 'code_verified wajib memuat observed_steps')
            if not set(item['control_steps']) <= set(item['observed_steps']):
                self.error(where, 'control_steps harus bagian dari observed_steps')
            if item['target_steps_count'] < len(item['control_steps']):
                self.error(where, 'target_steps_count menghapus langkah kendali yang wajib')
            if item['target_steps_count'] > item['current_steps_count']:
                self.error(where, 'target_steps_count lebih banyak daripada sekarang')
            if item['requires_ai'] != (item['proposed_solution_type'] == 'ai_byok_assist') or item['requires_ai'] != (item['proposed_permission_mode'] == 'ai_draft_human_confirm'):
                self.error(where, 'requires_ai, ai_byok_assist, dan ai_draft_human_confirm harus sejalan')
            if item['status'] == 'done_simplified' and not item.get('resolution_evidence'):
                self.error(where, 'done_simplified wajib menyertakan resolution_evidence')
            for code in item['tutorial_ids']:
                if code not in self.registry:
                    self.error(where, f'kasus {code} tidak ada di REGISTRY.md')
            for proof in item['evidence']:
                self.check_evidence(where, proof['path'])
        for code, art in self.articles.items():
            for ref in art['data'].get('friction_refs', []) if isinstance(art['data'].get('friction_refs'), list) else []:
                item = next((f for f in self.friction['items'] if f.get('id') == ref), None)
                if item and code not in item.get('tutorial_ids', []):
                    self.error(art['where'], f'{ref} belum menyebut {code} di tutorial_ids')

    def check_evidence(self, where, path):
        name, _, line = path.partition(':')
        target = self.root / name
        if '..' in name or not re.match(r'(addons|docs|odoo|tools|tutorial)/', name):
            return self.error(where, f'bukti {path} di luar repo')
        if name.startswith('odoo/') and not (self.root / 'odoo/addons').is_dir():
            return None         # submodule tidak diambil di salinan ini
        if not target.is_file():
            return self.error(where, f'bukti {name} tidak ada')
        first = re.match(r'\d+', line)
        if first and int(first[0]) > len(target.read_text(encoding='utf-8', errors='replace').split('\n')):
            return self.error(where, f'bukti {path} melebihi panjang berkas')
        return None

    # ---- verifikasi ulang
    def snapshot(self, code):
        data = self.articles[code]['data']
        screens = {}
        for link in data['deep_links']:
            for entry in self.entries_for(link['url']):
                screens[entry['menu_xmlid']] = {k: entry[k] for k in ('menu_path', 'route_url', 'required_permissions', 'visible_to_roles', 'implementation_status', 'key_actions')}
        files = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest()[:16] for name in data.get('evidence_files', []) if (self.root / name).is_file()}
        return {'screens': dict(sorted(screens.items())), 'files': dict(sorted(files.items()))}

    def review(self, code):
        """Yang berubah sejak tutorial terakhir diperiksa. Kosong berarti masih sesuai."""
        if code not in self.lock or code not in self.articles or not isinstance(self.articles[code]['data'].get('deep_links'), list):
            return []
        names = {'menu_path': 'nama menu', 'route_url': 'alamat', 'required_permissions': 'izin', 'visible_to_roles': 'peran yang melihat', 'implementation_status': 'status fitur', 'key_actions': 'tombol'}
        old, new, out = self.lock[code], self.snapshot(code), []
        for menu in sorted(set(old['screens']) | set(new['screens'])):
            before, after = old['screens'].get(menu), new['screens'].get(menu)
            if not after:
                out.append(f'{before["menu_path"]}: menu tidak ada lagi')
            elif not before:
                out.append(f'{after["menu_path"]}: tautan baru, belum diperiksa')
            else:
                out += [f'{before["menu_path"]}: {names[k]} berubah' for k in names if before[k] != after[k]]
        out += [f'{name}: berkas berubah' for name in sorted(set(old['files']) | set(new['files'])) if old['files'].get(name) != new['files'].get(name)]
        return out

    # ---- turunan
    def index(self):
        chapters = self.chapters()
        tutorials, routes = [], {}
        order = [r['code'] for r in self.roles]
        for code in sorted(self.registry, key=lambda c: (order.index(self.registry[c]['role']), c)):
            row, art = self.registry[code], self.articles.get(code)
            role = self.by_code[row['role']]
            data = art['data'] if art and row['status'] in READY else {}
            review = self.review(code) if row['status'] == 'verified' else []
            item = {
                'id': code, 'title': row['title'], 'summary': data.get('summary') or row['problem'], 'problem': row['problem'],
                'primary_role': role['slug'], 'related_roles': [self.by_code[c]['slug'] for c in row['related']], 'department': role['department'],
                'level': code.split('-')[1], 'category': row['category'], 'modules': row['modules'], 'tags': data.get('tags', []),
                'visibility': row['visibility'],
                # kasus yang belum ditulis belum menyebut izinnya: pembacanya pemegang peran utama dan peran terkait
                'required_permissions': data.get('required_permissions') or sorted({g for c in (row['role'], *row['related']) if c in self.by_code for g in self.by_code[c]['rbac']}),
                'status': row['status'], 'feature_status': row['feature_status'],
                # turunan dari dua status di atas, tidak pernah ditulis tangan
                'availability': 'ready' if row['status'] in READY else 'gap_waiting_feature' if row['feature_status'] not in USABLE else 'deprecated' if row['status'] == 'deprecated' else 'planned',
                'review_state': 'needs_review' if review else 'current' if row['status'] == 'verified' else None, 'review_reasons': review,
                'sandbox_anchor': data.get('sandbox_anchor'), 'last_verified_at': data.get('last_verified_at'),
                'menu_paths': data.get('menu_paths') or [self.by_menu[m]['menu_path'] for m in row['menus'] if m in self.by_menu],
                'images': [{'src': f'/clickerp_help/static/panduan/{i["nama"]}.webp', 'alt': i['alt']} for i in self.images.get(code, [])] if data else [],
                'deep_links': [], 'friction': {k: data[k] for k in ('friction_level', 'current_step_count', 'automation_potential', 'friction_refs') if k in data},
            }
            for link in data.get('deep_links', []):
                entry = self.entry_for(link, role)
                item['deep_links'].append({**link, 'menu_xmlid': entry['menu_xmlid'], 'action_xmlid': entry['action_xmlid']})
            targets = {link['url'].removesuffix('/new') for link in item['deep_links']} | {self.by_menu[m]['route_url'] for m in row['menus'] if m in self.by_menu}
            for route in sorted(targets):
                if row['feature_status'] in USABLE and row['status'] != 'deprecated':
                    routes.setdefault(route, []).append(code)
            words = [code, row['title'], row['problem'], item['summary'], role['name'], *(self.by_code[c]['name'] for c in row['related']), *item['tags'], *item['menu_paths'],
                     *row['modules'], *(self.map['modules'].get(m, {}).get('name', '') for m in row['modules'])]
            if data:
                words += [text for _title, text in art['sections']]
            item['searchable_text'] = ' '.join(dict.fromkeys(normalize(' '.join(words)).split()))
            tutorials.append(item)
        used = sorted({m for t in tutorials for m in t['modules']})
        return {
            'schema_version': 1,
            'roles': self.roles,
            'modules': {m: {'name': self.map['modules'][m]['name'].removeprefix('ClickERP — '), **({'chapter': chapters[m]} if m in chapters else {})} for m in used if m in self.map['modules']},
            'tutorials': tutorials,
            'route_to_tutorials': {r: sorted(routes[r], key=lambda c: (c not in self.articles, c)) for r in sorted(routes)},
            'route_targets': {r: self.by_route[r][0]['target'] for r in sorted(routes)},
        }

    def chapters(self):
        """{modul: {title, url}} dari peta cakupan situs tutorial, supaya bab bergambar tidak ditulis ulang di sini."""
        try:
            cover = (self.root / 'tutorial/src/data/cakupan.mjs').read_text(encoding='utf-8')
            titles = dict(re.findall(r"id: '([^']+)', judul: '([^']+)', siap: true", (self.root / 'tutorial/src/data/bab.mjs').read_text(encoding='utf-8')))
        except OSError:
            return {}
        pairs = re.findall(r"^\s*(\w+): \['[^']*', '([^']+)'\]", cover, re.M)
        for page, names in re.findall(r"^\s*\.\.\.P\('([^']+)', '([^']+)'\)", cover, re.M):
            pairs += [(name, page) for name in names.split()]
        return {m: {'title': titles[page], 'url': f'{md.DOCS_SITE}{page}/'} for m, page in pairs if page in titles}

    def outputs(self):
        """{berkas: isi} untuk semua berkas turunan."""
        out = {}
        index = dump(self.index())
        out[self.base / '_index/tutorials_index.json'] = index
        out[self.base / '_audit/ACTUAL_MENU_MAP.md'] = self.menu_table()
        out[self.pack / 'tutorials_index.json'] = index
        if self.has_friction:
            out[self.private / 'FRICTION_BACKLOG.md'] = self.friction_table()
            out[self.pack / 'friction_backlog.json'] = dump(self.friction)
        for code, art in self.articles.items():
            if self.registry[code]['status'] not in READY:
                continue
            out[self.pack / 'isi' / f'{code}.md'] = '\n\n'.join(f'## {t}\n\n{x}' for t, x in art['sections']) + '\n'
            if self.internal.get(code):
                out[self.pack / 'internal' / f'{code}.md'] = self.internal[code] + '\n'
        for name in sorted({i['nama'] for images in self.images.values() for i in images}):
            out[self.shots / f'{name}.webp'] = (self.pictures / f'{name}.webp').read_bytes()
        return {path: text.encode() if isinstance(text, str) else text for path, text in out.items()}

    def extra_files(self, outputs):
        packed = [p for folder in (('isi', 'internal') if self.has_friction else ('isi',)) for p in (self.pack / folder).glob('*')]
        return sorted(p for p in (*packed, *self.shots.glob('*/*')) if p not in outputs)

    def friction_table(self):
        names = {'P0': 'P0: uang, data, atau kepatuhan', 'P1': 'P1: sering dan rawan salah', 'P2': 'P2: mengganggu', 'P3': 'P3: kecil'}
        lines = ['# Peluang penyederhanaan (friction backlog)', '',
                 '> Dibuat oleh `tools/tutorials_tool.py build-index` dari `friction_backlog.json`. Jangan disunting langsung.', '',
                 f'{len(self.friction["items"])} temuan. Langkah kendali yang wajib tidak dihitung sebagai friction dan tidak boleh hilang dari target. Rincian bukti, langkah, dan cara membuktikannya selesai ada di berkas JSON.']
        for priority, title in names.items():
            items = [i for i in self.friction['items'] if i['priority'] == priority]
            lines += ['', f'## {title} ({len(items)})', '']
            if not items:
                lines.append('Tidak ada.')
                continue
            lines += ['| Kode | Masalah | Langkah | Solusi | Mode izin | AI | Bukti | Status |', '|---|---|---|---|---|---|---|---|']
            for i in items:
                control = f' ({len(i["control_steps"])} wajib)' if i['control_steps'] else ''
                lines.append('| ' + ' | '.join(cell(x) for x in (
                    f'`{i["id"]}`', f'**{i["title"]}** {i["solution_brief"]}', f'{i["current_steps_count"]} → {i["target_steps_count"]}{control}', f'`{i["proposed_solution_type"]}`',
                    f'`{i["proposed_permission_mode"]}`', 'opsional' if i['requires_ai'] else 'tidak', f'{i["evidence_type"]}, {i["confidence"]}: `{i["evidence"][0]["path"]}`', f'`{i["status"]}`')) + ' |')
        return '\n'.join(lines) + '\n'

    def menu_table(self):
        entries, modules = self.map['entries'], self.map['modules']
        total = Counter(e['implementation_status'] for e in entries)
        names = {**self.map['roles']}
        lines = ['# Peta menu aktual', '',
                 '> Dibuat oleh `tools/tutorials_tool.py` dari `actual_menu_map.json`. Jangan disunting langsung. Cara mengaudit ulang: [README](../README.md#mengaudit-ulang-menu).', '',
                 self.map.get('basis', ''), '',
                 f'**{len(entries)} menu yang membuka layar** dari {len(modules)} modul, {len(self.by_route)} alamat berbeda: ' + ', '.join(f'{total[s]} `{s}`' for s in FEATURE if total[s]) + '.', '',
                 '- `active`: tampil untuk sedikitnya satu peran pada pengaturan bawaan. `partial`: layarnya ada, tetapi sebagian fungsinya belum ada atau belum terbukti; alasannya di kolom Catatan.',
                 '- `disabled`: menunya ada di kode, tetapi tertutup oleh opsi fitur, mode pengembang, atau diarsipkan.',
                 '- Izin: salah satu grup itu cukup. Kolom Peran menghitung paket peran yang benar-benar melihat menunya, diuji dengan pengguna contoh per peran. Daftar lengkap grup, peran, tombol, dan berkas sumber ada di berkas JSON.', '',
                 '## Gap / Belum Tersedia', '', '| Yang dicari | Status | Yang ada sekarang | Bukti |', '|---|---|---|---|']
        for gap in self.map.get('gaps', []):
            lines.append('| ' + ' | '.join(cell(x) for x in (f'**{gap["name"]}**', f'`{gap["status"]}`', gap['actual'], ', '.join(f'`{p}`' for p in gap['evidence']))) + ' |')
        lines += ['', '## Modul tanpa menu sendiri', '', 'Bekerja di layar modul lain atau di belakang layar.', '']
        lines += [f'- `{m}`: {v["name"]}' for m, v in modules.items() if not v['menus']]
        apps = {}
        for entry in entries:
            apps.setdefault(entry['menu_path'].split(' ▸ ')[0], []).append(entry)
        lines += ['', '## Menu per aplikasi']
        for app, rows in apps.items():
            lines += ['', f'### {app}', '', '| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |', '|---|---|---|---|---|---|---|']
            for e in rows:
                seen = [names[r] for r in e['visible_to_roles']]
                roles = 'semua' if len(seen) == len(names) else ', '.join(seen[:3]) + (f', +{len(seen) - 3}' if len(seen) > 3 else '') if seen else '-'
                lines.append('| ' + ' | '.join(cell(x) for x in (e['menu_path'].split(' ▸ ', 1)[-1], f'`{e["route_url"]}`', e['implementation_status'], roles, ', '.join(e['key_actions'][:5]) or '-',
                                                                 f'`{e["view_or_component"]}`', e['notes'] or '-')) + ' |')
        lines += ['', '## Alamat HTTP modul ClickERP', '', 'Bukan menu: halaman publik, unduhan, dan titik akhir yang dipanggil layar.', '', '| Alamat | Jenis | Masuk | Sumber |', '|---|---|---|---|']
        lines += [f'| `{r["url"]}` | {r["type"]} | {r["auth"]} | `{r["source"]}` |' for r in self.map['http_routes']]
        return '\n'.join(lines) + '\n'

    # ---- perintah
    def check_map(self):
        for entry in self.map['entries']:
            if entry['implementation_status'] not in FEATURE:
                self.error(f'peta menu {entry["menu_xmlid"]}', f'status {entry["implementation_status"]} tidak dikenal')
        changed = [name for name, old in self.map['source_digests'].items()
                   if not (self.root / name).is_file() or hashlib.sha256((self.root / name).read_bytes()).hexdigest()[:16] != old]
        if changed:
            self.warnings.append(f'{len(changed)} berkas layar berubah sejak audit menu ({", ".join(changed[:3])}{", ..." if len(changed) > 3 else ""}). Audit ulang menunya: docs/tutorials/README.md')

    def validate(self, generated=True):
        self.check_map()
        self.check_registry()
        self.check_articles()
        self.check_friction()
        self.check_images()
        if generated and not self.errors:
            outputs = self.outputs()
            for path, text in outputs.items():
                if not path.is_file() or path.read_bytes() != text:
                    self.error(str(path.relative_to(self.root)), 'tidak sama dengan sumbernya; jalankan tools/tutorials_tool.py build-index')
            for path in self.extra_files(outputs):
                self.error(str(path.relative_to(self.root)), 'berkas turunan ini tidak punya sumber lagi; jalankan build-index')
        for code in self.registry:
            if self.registry[code]['status'] == 'verified':
                self.warnings += [f'{code} perlu ditinjau ulang: {reason}' for reason in self.review(code)]
        return not self.errors


def report(library):
    for text in library.warnings:
        print(f'PERINGATAN  {text}', file=sys.stderr)
    for text in library.errors:
        print(f'SALAH  {text}', file=sys.stderr)


def cmd_validate(args):
    library = Library(args.root)
    ok = library.validate()
    report(library)
    if not ok:
        print(f'{len(library.errors)} kesalahan.', file=sys.stderr)
        return 1
    status = Counter(r['status'] for r in library.registry.values())
    friction = f'{len(library.friction["items"])} friction' if library.has_friction else 'tanpa daftar friction'
    print(f'Beres: {len(library.registry)} kasus ({", ".join(f"{status[s]} {s}" for s in STATUS if status[s])}), {friction}, {len(library.map["entries"])} menu.')
    return 0


def cmd_build(args):
    library = Library(args.root)
    if not library.validate(generated=False):
        report(library)
        print('Indeks tidak dibuat.', file=sys.stderr)
        return 1
    report(library)
    outputs = library.outputs()
    changed = 0
    for path in library.extra_files(outputs):
        path.unlink()
        changed += 1
    for path, text in outputs.items():
        if not path.is_file() or path.read_bytes() != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text)
            changed += 1
    print(f'{len(outputs)} berkas turunan, {changed} berubah.')
    return 0


def cmd_review(args):
    library = Library(args.root)
    found = {code: reasons for code in library.registry if library.registry[code]['status'] == 'verified' and (reasons := library.review(code))}
    for code, reasons in found.items():
        print(f'{code}  {library.registry[code]["title"]}')
        print('\n'.join(f'  - {reason}' for reason in reasons))
    print(f'{len(found)} tutorial perlu ditinjau ulang.' if found else 'Semua tutorial terverifikasi masih sesuai dengan peta menu dan berkas buktinya.')
    return 1 if found and args.ketat else 0


def cmd_verify(args):
    library = Library(args.root)
    if args.kode not in library.articles or not CODE.fullmatch(args.kode):
        print(f'{args.kode} tidak punya berkas tutorial.', file=sys.stderr)
        return 1
    today = args.tanggal or date.today().isoformat()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', today):
        print('Tanggal ditulis TTTT-BB-HH.', file=sys.stderr)
        return 1
    path = library.articles[args.kode]['path']
    text = path.read_text(encoding='utf-8')
    path.write_text(re.sub(r'^last_verified_at:.*$', f'last_verified_at: "{today}"', text, count=1, flags=re.M), encoding='utf-8')
    library.lock[args.kode] = {'verified_at': today, **library.snapshot(args.kode)}
    (library.base / '_index/verifikasi.json').write_text(dump(dict(sorted(library.lock.items()))), encoding='utf-8')
    print(f'{args.kode} dicatat sudah diperiksa pada {today}. Lanjutkan dengan build-index.')
    return 0


def cmd_map(args):
    base = Path(args.root) / 'docs/tutorials/_audit'
    raw = json.loads(Path(args.mentah).read_text(encoding='utf-8'))
    notes = json.loads((base / 'catatan_audit.json').read_text(encoding='utf-8'))
    for module, note in notes['partial_modules'].items():
        if module not in raw['modules']:
            raise SystemExit(f'catatan_audit.json: modul {module} tidak ada di hasil audit')
        raw['modules'][module].update(status='partial', note=note['why'], evidence=note['evidence'])
    menus = {e['menu_xmlid']: e for e in raw['entries']}
    for menu, note in notes['menus'].items():
        if menu not in menus:
            raise SystemExit(f'catatan_audit.json: menu {menu} tidak ada di hasil audit')
        entry = menus[menu]
        if note.get('status'):
            entry['implementation_status'] = note['status']
        entry['notes'] = ' '.join(filter(None, [entry['notes'], note['note']]))
        entry['note_evidence'] = note['evidence']
    raw = {'schema_version': raw['schema_version'], 'basis': notes['basis'], **{k: v for k, v in raw.items() if k != 'schema_version'}, 'gaps': notes['gaps']}
    lines = ['{']
    for number, (key, value) in enumerate(raw.items()):
        comma = ',' if number < len(raw) - 1 else ''
        if isinstance(value, list) and value:
            body = '[\n' + ',\n'.join('  ' + json.dumps(v, ensure_ascii=False) for v in value) + '\n ]'
        elif isinstance(value, dict) and value:
            body = '{\n' + ',\n'.join(f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in value.items()) + '\n }'
        else:
            body = json.dumps(value, ensure_ascii=False)
        lines.append(f' {json.dumps(key)}: {body}{comma}')
    (base / 'actual_menu_map.json').write_text('\n'.join([*lines, '}']) + '\n', encoding='utf-8')
    print(f'{len(raw["entries"])} menu, {len(raw["gaps"])} gap. Lanjutkan dengan tinjau dan build-index.')
    return 0


def cmd_recap(args):
    library = Library(args.root)
    print(f'{"Peran":<26}{"L1":>4}{"L2":>4}{"L3":>4}{"L4":>4}{"Jumlah":>8}{"Menunggu fitur":>16}')
    rows = library.registry.values()
    for role in [*library.roles, None]:
        own = [r for r in rows if not role or r['role'] == role['code']]
        levels = Counter(r['id'].split('-')[1] for r in own)
        print(f'{role["name"] if role else "Semua":<26}' + ''.join(f'{levels[l]:>4}' for l in ('L1', 'L2', 'L3', 'L4')) + f'{len(own):>8}{sum(r["feature_status"] not in USABLE for r in own):>16}')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', default=ROOT, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest='perintah', required=True)
    commands.add_parser('validate').set_defaults(run=cmd_validate)
    commands.add_parser('build-index').set_defaults(run=cmd_build)
    review = commands.add_parser('tinjau')
    review.add_argument('--ketat', action='store_true')
    review.set_defaults(run=cmd_review)
    verify = commands.add_parser('verifikasi')
    verify.add_argument('kode')
    verify.add_argument('--tanggal')
    verify.set_defaults(run=cmd_verify)
    build = commands.add_parser('peta')
    build.add_argument('mentah')
    build.set_defaults(run=cmd_map)
    commands.add_parser('rekap').set_defaults(run=cmd_recap)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == '__main__':
    sys.exit(main())
