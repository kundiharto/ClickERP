"""Kondisi aturan sebagai data bertipe. Tidak ada SQL, kode, atau ekspresi yang dijalankan di sini.

Bentuk: {'match': 'all'|'any', 'groups': [{'match': 'all'|'any', 'negate': bool, 'items': [{'fact': kode, 'op': operator, 'value': nilai | 'other': kode}]}]}

Logikanya tiga nilai: benar, salah, dan tidak diketahui (None). Data yang kosong tidak pernah dianggap memenuhi syarat, juga saat dibalik dengan `negate`."""
import re
from datetime import date, datetime, timedelta

MAX_GROUPS, MAX_ITEMS = 6, 10
COMPARE = {'=': '=', '!=': '≠', '>': '>', '>=': '≥', '<': '<', '<=': '≤'}
NUMERIC = ('number', 'money', 'percent', 'days')
OPS = {
    'numeric': {'>=': 'minimal', '>': 'lebih dari', '<=': 'paling banyak', '<': 'kurang dari', '=': 'sama dengan', '!=': 'tidak sama dengan', 'between': 'antara', 'set': 'terisi', 'not_set': 'kosong'},
    'selection': {'in': 'salah satu dari', 'not_in': 'bukan salah satu dari'},
    'boolean': {'yes': 'ya', 'no': 'tidak'},
    'text': {'contains': 'memuat', '=': 'sama dengan', 'set': 'terisi', 'not_set': 'kosong'},
    'date': {'overdue': 'sudah lewat', 'within': 'dalam … hari ke depan', 'older': 'lebih dari … hari yang lalu', 'set': 'terisi', 'not_set': 'kosong'},
}
NO_VALUE = {'set', 'not_set', 'yes', 'no', 'overdue'}


class ConditionError(ValueError):
    """Kondisi tidak sah; pesannya aman ditampilkan."""


def family(kind):
    return 'numeric' if kind in NUMERIC else kind


def operators(kind):
    return OPS[family(kind)]


def items(conditions):
    for group in (conditions or {}).get('groups') or []:
        yield from group.get('items') or []


def facts_used(conditions):
    out = []
    for item in items(conditions):
        out += [c for c in (item.get('fact'), item.get('other')) if c and c not in out]
    return out


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_value(kind, op, value, selection=None):
    fam = family(kind)
    if op in NO_VALUE:
        return
    if op == 'between':
        if not (isinstance(value, (list, tuple)) and len(value) == 2 and all(map(_number, value)) and value[0] <= value[1]):
            raise ConditionError('Isi batas bawah dan batas atas; batas bawah tidak boleh lebih besar.')
    elif fam == 'numeric' or fam == 'date':
        if not _number(value) or fam == 'date' and value < 0:
            raise ConditionError('Nilainya harus berupa angka.')
    elif fam == 'selection':
        if not isinstance(value, (list, tuple)) or not value:
            raise ConditionError('Pilih minimal satu nilai.')
        unknown = [v for v in value if selection is not None and v not in selection]
        if unknown:
            raise ConditionError('Pilihan tidak dikenal: %s.' % ', '.join(map(str, unknown)))
    elif not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ConditionError('Isi teks yang dicari.')


def validate(conditions, catalog):
    """`catalog`: {kode: {'type', 'label', 'selection'}} yang diizinkan untuk dokumen ini. Melempar ConditionError bila ada yang di luar daftar."""
    if not isinstance(conditions, dict) or set(conditions) - {'match', 'groups'} or conditions.get('match', 'all') not in ('all', 'any'):
        raise ConditionError('Susunan syarat tidak dikenal.')
    groups = conditions.get('groups')
    if not isinstance(groups, list) or not groups:
        raise ConditionError('Tambahkan minimal satu syarat.')
    if len(groups) > MAX_GROUPS:
        raise ConditionError('Paling banyak %s kelompok syarat.' % MAX_GROUPS)
    for group in groups:
        if not isinstance(group, dict) or set(group) - {'match', 'negate', 'items'} or group.get('match', 'all') not in ('all', 'any') or not isinstance(group.get('negate', False), bool):
            raise ConditionError('Susunan kelompok syarat tidak dikenal.')
        rows = group.get('items')
        if not isinstance(rows, list) or not rows:
            raise ConditionError('Ada kelompok syarat yang masih kosong.')
        if len(rows) > MAX_ITEMS:
            raise ConditionError('Paling banyak %s syarat dalam satu kelompok.' % MAX_ITEMS)
        for item in rows:
            if not isinstance(item, dict) or set(item) - {'fact', 'op', 'value', 'other'}:
                raise ConditionError('Susunan syarat tidak dikenal.')
            fact = catalog.get(item.get('fact'))
            if not fact:
                raise ConditionError('Data “%s” tidak tersedia untuk dokumen ini.' % item.get('fact'))
            if item.get('op') not in operators(fact['type']):
                raise ConditionError('Perbandingan “%s” tidak berlaku untuk %s.' % (item.get('op'), fact['label']))
            if item.get('other'):
                other = catalog.get(item['other'])
                if not other or item['op'] not in COMPARE or family(other['type']) != 'numeric' or family(fact['type']) != 'numeric' or (other['type'] == 'money') != (fact['type'] == 'money'):
                    raise ConditionError('%s hanya bisa dibandingkan dengan data angka yang sejenis.' % fact['label'])
                continue
            try:
                _check_value(fact['type'], item['op'], item.get('value'), fact.get('selection'))
            except ConditionError as error:
                raise ConditionError('%s: %s' % (fact['label'], error)) from error


def to_day(value, today):
    """Tanggal dari nilai data. Kasus uji boleh memakai tanggal relatif, misalnya '@+3' untuk tiga hari lagi, supaya tidak basi."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    relative = re.fullmatch(r'@([+-]\d{1,4})', str(value))
    return today + timedelta(days=int(relative[1])) if relative else date.fromisoformat(str(value)[:10])


def _compare(op, left, right):
    return {'=': left == right, '!=': left != right, '>': left > right, '>=': left >= right, '<': left < right, '<=': left <= right}[op]


def check(item, kind, values, today):
    """→ True, False, atau None (tidak diketahui)."""
    value, op = values.get(item['fact']), item['op']
    empty = value is None or value is False and family(kind) != 'boolean' or value == ''
    if op in ('set', 'not_set'):
        return empty if op == 'not_set' else not empty
    if empty:
        return None
    fam = family(kind)
    if item.get('other'):
        other = values.get(item['other'])
        return None if other is None or other is False else _compare(op, value, other)
    target = item.get('value')
    if fam == 'numeric':
        return target[0] <= value <= target[1] if op == 'between' else _compare(op, value, target)
    if fam == 'selection':
        return (value in target) == (op == 'in')
    if fam == 'boolean':
        return bool(value) == (op == 'yes')
    if fam == 'text':
        return target.lower() in value.lower() if op == 'contains' else value.strip().lower() == target.strip().lower()
    day = to_day(value, today)
    gap = (day - today).days
    return gap < 0 if op == 'overdue' else 0 <= gap <= target if op == 'within' else -gap > target


def _fold(results, match):
    results = list(results)
    if match == 'any':
        return True if True in results else None if None in results else False
    return False if False in results else None if None in results else True


def evaluate(conditions, types, values, today):
    """→ (memenuhi, [syarat yang terbukti benar]). `types`: {kode: tipe}."""
    outcomes, proven = [], []
    for group in conditions['groups']:
        checked = [(item, check(item, types[item['fact']], values, today)) for item in group['items']]
        result = _fold((r for _i, r in checked), group.get('match', 'all'))
        negate = group.get('negate')
        if negate and result is not None:
            result = not result
        outcomes.append(result)
        if result:
            proven += [item for item, r in checked if r is (not negate)]
    return _fold(outcomes, conditions.get('match', 'all')) is True, proven
