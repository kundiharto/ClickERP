"""Isi profil ⇄ data. Yang dibaca, dibandingkan, dan ditulis selalu lewat sini, jadi "sudah sama" berarti hal yang sama di mana-mana.

Rujukan ditulis dengan nama yang dikenal orang (login, kode akun, nama tim), atau `#modul.id` untuk data bawaan yang sama di setiap database.
"""
import base64
import binascii
import re
from datetime import date

from odoo import Command, fields
from odoo.tools import html2plaintext

SKIP = {'id', 'create_uid', 'create_date', 'write_uid', 'write_date', 'display_name', 'company_id', 'parent_path', 'favorite_user_ids', 'color', 'version', 'sequence_id',
        'setup_step', 'setup_done', 'last_assigned_id', 'alias_id'}
SKIP_PREFIXES = ('message_', 'activity_', 'rating_', 'website_')
SKIP_MODELS = ('mail.', 'rating.', 'ir.attachment', 'account.move')
TYPES = {'char', 'text', 'html', 'integer', 'float', 'monetary', 'boolean', 'selection', 'date', 'binary', 'many2one', 'many2many', 'one2many'}
REF = {'res.users': 'login', 'res.currency': 'name', 'res.country': 'code', 'account.account': 'code', 'account.journal': 'code', 'product.product': 'default_code',
       'product.category': 'complete_name', 'hr.department': 'complete_name', 'stock.location': 'complete_name', 'stock.warehouse': 'code'}
PATHS = ('product.category', 'hr.department')       # “Induk / Anak”
CHILD_KEYS = ('code', 'kind', 'source', 'user_id', 'group_id', 'categ_id', 'used', 'name')

# Rahasia tidak pernah masuk profil: yang memegang berkasnya memegang kuncinya.
SECRET_NAME = re.compile(r'(?i)(^|_)(password|passwd|pass|sandi|token|secret|rahasia|api_?key|private_?key|kunci|credentials?)(_|$)')
SECRET_VALUE = re.compile(r'(-----BEGIN [A-Z ]*PRIVATE KEY|\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}|\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.)')


class Trouble(Exception):
    """Isi profil yang tidak bisa dipakai, dengan kalimat untuk orang."""


class Waiting(Trouble):
    """Rujukannya belum ada, tetapi akan dibuat bagian lain dari profil yang sama."""


# ---------------------------------------------------------------------- isian yang boleh diatur
def shape(model, names=None, skip=()):
    """{nama: isian} yang boleh ditulis pengguna ini. Tanpa `names`, semua isian yang memang pilihan orang."""
    chosen = {}
    for name, field in model._fields.items():
        if (name in names if names else _is_choice(name, field)) and name not in skip and field.type in TYPES and model.has_field_access(field, 'write'):
            chosen[name] = field
    return {name: chosen[name] for name in names if name in chosen} if names else chosen


def _is_choice(name, field):
    return (name not in SKIP and not name.startswith(SKIP_PREFIXES) and not field.readonly and bool(field.store or field.inverse or field.company_dependent)
            and not (field.relational and field.comodel_name.startswith(SKIP_MODELS)) and not (field.type in ('char', 'text') and SECRET_NAME.search(name)))


def child_shape(env, field):
    return shape(env[field.comodel_name], skip=(field.inverse_name,)) if field.type == 'one2many' else {}


# ---------------------------------------------------------------------- data → profil
def ref(record):
    record = record.sudo()
    if record._name not in REF:
        xmlid = record.get_external_id().get(record.id) or ''
        if xmlid and not xmlid.startswith(('__', 'studio')):
            return f'#{xmlid}'
    return record[REF.get(record._name) or record._rec_name or 'display_name'] or record.display_name or ''


def dump(record, name, field):
    value = record[name]
    match field.type:
        case 'many2one':
            return ref(value) if value else ''
        case 'many2many':
            return sorted(ref(item) for item in value)
        case 'one2many':
            inside = child_shape(record.env, field)
            return [{key: dump(line, key, part) for key, part in inside.items()} for line in value]
        case 'binary':
            return value.to_base64() if value else ''
        case 'date':
            return value.isoformat() if value else ''
        case 'boolean':
            return bool(value)
        case 'integer':
            return value or 0
        case 'float' | 'monetary':
            return round(value or 0.0, 6)
    return str(value or '')


# ---------------------------------------------------------------------- profil → bentuk yang bisa dibandingkan
def norm(env, name, field, value):
    label = field._description_string(env) or name
    kind = field.type
    if kind == 'boolean':
        if not isinstance(value, bool):
            raise Trouble(f'{label}: harus ya atau tidak (true atau false).')
        return value
    if kind in ('integer', 'float', 'monetary'):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or kind == 'integer' and value != int(value):
            raise Trouble(f'{label}: harus angka.')
        return int(value) if kind == 'integer' else round(float(value), 6)
    if kind in ('many2many', 'one2many'):
        if not isinstance(value, list):
            raise Trouble(f'{label}: harus berupa daftar.')
        if kind == 'many2many':
            return sorted({norm_text(label, item) for item in value})
        inside = child_shape(env, field)
        return [norm_row(env, inside, row, label) for row in value]
    value = norm_text(label, value)
    if kind == 'selection' and value and value not in field.get_values(env):
        raise Trouble(f'{label}: “{value}” bukan pilihan yang ada.')
    if kind == 'date' and value:
        try:
            date.fromisoformat(value)
        except ValueError as error:
            raise Trouble(f'{label}: tanggalnya harus berbentuk 2027-01-31.') from error
    if kind == 'binary' and value:
        try:
            base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise Trouble(f'{label}: berkasnya tidak terbaca.') from error
    return value


def norm_text(label, value):
    if value is None or value is False:
        return ''
    if not isinstance(value, str):
        raise Trouble(f'{label}: harus berupa teks.')
    return value


def norm_row(env, inside, row, label):
    if not isinstance(row, dict):
        raise Trouble(f'{label}: setiap baris harus punya nama isian.')
    if strange := [key for key in row if key not in inside]:
        raise Trouble(f'{label}: isian “{strange[0]}” tidak dikenal.')
    return {key: norm(env, key, inside[key], value) for key, value in row.items()}


def pair(current, wanted):
    """Baris yang sama dicocokkan lewat pengenalnya bila unik di kedua sisi, kalau tidak lewat urutannya. → [(nomor baris sekarang atau None, isinya)]"""
    for key in CHILD_KEYS:
        if wanted and all(key in row for row in (*current, *wanted)):
            mine, theirs = [str(row[key]) for row in current], [str(row[key]) for row in wanted]
            if len(set(mine)) == len(mine) and len(set(theirs)) == len(theirs):
                return [(mine.index(value) if value in mine else None, row) for value, row in zip(theirs, wanted, strict=True)]
    return [(index if index < len(current) else None, row) for index, row in enumerate(wanted)]


def aim(field, current, wanted):
    """Keadaan yang dituju. Isian baris yang tidak disebut di profil dibiarkan seperti sekarang."""
    if field.type != 'one2many':
        return wanted
    return [{**(current[index] if index is not None else {}), **row} for index, row in pair(current, wanted)]


def same(field, one, other):
    if field.type == 'html':
        return html2plaintext(one or '').split() == html2plaintext(other or '').split()
    if field.type == 'one2many':
        return len(one) == len(other) and all(set(a) == set(b) and all(a[key] == b[key] for key in a) for a, b in zip(sorted(one, key=repr), sorted(other, key=repr), strict=True))
    if field.type in ('char', 'text'):
        return (one or '').strip() == (other or '').strip()
    return one == other


# ---------------------------------------------------------------------- mencari yang dirujuk, dan menulis
def find(env, company, model, text, label, promised=frozenset()):
    """Satu data yang dimaksud. Tidak pernah menebak bila ada dua yang bernama sama."""
    if text.startswith('#'):
        record = env.ref(text[1:], raise_if_not_found=False)
        if not record or record._name != model:
            raise Trouble(f'{label}: “{text[1:]}” tidak ada di sini.')
        return record
    target = env[model].with_company(company)
    if model in PATHS:
        record = _walk(target, text, company)
        if record is not None:
            return record.with_env(target.env)
        domain = []
    elif model == 'product.product':
        domain = ['|', ('default_code', '=', text), ('name', '=', text)]
    else:
        domain = [(REF.get(model) or target._rec_name or 'name', '=', text)]
    if domain and 'company_id' in target._fields and model != 'res.users':
        domain += [('company_id', 'in', (False, company.id))]
    found = domain and (target.sudo().search(domain, limit=2) or target.sudo().with_context(active_test=False).search(domain, limit=2))
    if found and len(found) == 1:
        return found.with_env(target.env)
    if found:
        raise Trouble(f'{label}: ada lebih dari satu “{text}”.')
    if (model, text) in promised:
        raise Waiting(f'{label}: menunggu “{text}” dari bagian lain.')
    raise Trouble(f'{label}: “{text}” belum ada.')


def _walk(target, text, company):
    """Menelusuri “Induk / Anak” satu tingkat demi satu tingkat. Pencarian nama lengkap bawaan ikut membawa semua turunannya."""
    here = target.sudo().with_context(active_test=False).browse()
    for name in text.split(' / '):
        domain = [('name', '=', name), ('parent_id', '=', here.id)]
        if 'company_id' in target._fields:
            domain.append(('company_id', 'in', (False, company.id)))
        found = here.search(domain)
        here = found.filtered('active')[:1] or found[:1]
        if not here:
            return None
    return here


def to_write(record, name, field, target, company):
    """Nilai untuk write(). Baris yang sudah ada diperbarui, bukan dihapus lalu dibuat lagi."""
    env, label = record.env, field._description_string(record.env) or name
    if field.type == 'many2one':
        return find(env, company, field.comodel_name, target, label).id if target else False
    if field.type == 'many2many':
        return [Command.set([find(env, company, field.comodel_name, text, label).id for text in target])]
    if field.type != 'one2many':
        return target if field.type in ('boolean', 'integer', 'float', 'monetary') else target or False
    inside, lines, current = child_shape(env, field), record[name], dump(record, name, field)
    commands, kept = [], set()
    for index, row in pair(current, target):
        line = lines[index] if index is not None else env[field.comodel_name]
        changed = {key: value for key, value in row.items() if index is None or not same(inside[key], current[index][key], value)}
        values = {key: to_write(line, key, inside[key], value, company) for key, value in changed.items()}
        if index is None:
            commands.append(Command.create(values))
        else:
            kept.add(index)
            if values:
                commands.append(Command.update(line.id, values))
    return [Command.delete(line.id) for index, line in enumerate(lines) if index not in kept] + commands


def check_refs(env, company, name, field, value, promised):
    """Semua rujukan di sebuah isian bisa ditemukan, atau akan dibuat bagian lain."""
    label = field._description_string(env) or name
    if field.type == 'many2one' and value:
        find(env, company, field.comodel_name, value, label, promised)
    elif field.type == 'many2many':
        for text in value:
            find(env, company, field.comodel_name, text, label, promised)
    elif field.type == 'one2many':
        inside = child_shape(env, field)
        for row in value:
            for key, item in row.items():
                check_refs(env, company, key, inside[key], item, promised)


# ---------------------------------------------------------------------- untuk dibaca orang
def show(env, name, field, value):
    kind = field.type
    if kind == 'boolean':
        return 'Ya' if value else 'Tidak'
    if kind in ('float', 'monetary'):
        return f'{value:,.4f}'.rstrip('0').rstrip('.').replace(',', '_').replace('.', ',').replace('_', '.')
    if kind == 'integer':
        return f'{value:,}'.replace(',', '.')
    if not value:
        return 'Kosong'
    if kind == 'selection':
        return str(dict(field._description_selection(env)).get(value, value))
    if kind == 'binary':
        return f'Berkas {max(1, len(value) * 3 // 4096)} KB'
    if kind == 'html':
        return _short(html2plaintext(value))
    if kind == 'date':
        return fields.Date.to_date(value).strftime('%d/%m/%Y')
    if kind == 'many2one':
        return _named(env, value)
    if kind == 'many2many':
        return _short(', '.join(_named(env, text) for text in value))
    if kind == 'one2many':
        inside = child_shape(env, field)
        return _short('; '.join(' · '.join(show(env, key, inside[key], item) for key, item in row.items() if key in inside and item not in ('', [], False, 0) and key != 'sequence') for row in value), 400)
    return _short(value)


def _named(env, text):
    record = env.ref(text[1:], raise_if_not_found=False) if text.startswith('#') else None
    return record.sudo().display_name if record else text


def _short(text, limit=200):
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + '…'


def secrets(content, known=frozenset(), path=''):
    """Letak hal yang tampak seperti rahasia, tanpa menyebut isinya. `known`: isian aturan yang namanya memang memuat kata itu."""
    if isinstance(content, dict):
        for key, value in content.items():
            here = f'{path}.{key}' if path else str(key)
            if isinstance(value, str) and value and key not in known and SECRET_NAME.search(str(key)):
                yield here
            else:
                yield from secrets(value, known, here)
    elif isinstance(content, list):
        for index, value in enumerate(content, 1):
            yield from secrets(value, known, f'{path}[{index}]')
    elif isinstance(content, str) and len(content) < 20000 and SECRET_VALUE.search(content):
        yield path
