"""Aturan yang hanya menghitung: merapikan isian, mengusulkan peran, dan mengelompokkan yang mungkin sama."""
import re
from collections import defaultdict

EMAIL = re.compile(r'^[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z0-9-]{2,}$')
EMPTY_HTML = re.compile(r'<[^>]*>|&nbsp;|\s')
LEGAL = re.compile(r'\b(pt|cv|ud|pd|tbk|persero|perum|koperasi|yayasan|toko|fa)\b')
SHARED_BY_MANY = 5      # lebih dari ini berarti alamat umum (info@…, nomor asal-asalan), bukan tanda perusahaan yang sama
MIN_WORK, SHARE = 10, .2
LOCAL_FREIGHT = 5000        # ongkir setinggi ini tidak mungkin dolar atau euro untuk satu barang; itu rupiah
PASTED = re.compile(r'<img[^>]+src=["\'](?:data:(image/[\w.+-]+);base64,([^"\']+)|/web/(?:image|content)/(\d+))', re.I)

# model, isian orang, isian tanggal, syarat, peran, sebutan
SIGNALS = (
    ('sale.order', 'user_id', 'date_order', (), 'clickerp_roles.role_sales', 'penawaran dan pesanan'),
    ('crm.lead', 'user_id', 'create_date', (), 'clickerp_roles.role_sales', 'peluang'),
    ('purchase.order', 'user_id', 'date_order', (), 'clickerp_roles.role_supply', 'pembelian'),
    ('stock.picking', 'write_uid', 'date_done', (('state', '=', 'done'),), 'clickerp_roles.role_warehouse', 'kiriman'),
    ('account.move', 'create_uid', 'create_date', (('move_type', '!=', 'entry'), ('state', '=', 'posted')), 'clickerp_roles.role_accountant', 'faktur dan tagihan'),
    ('helpdesk.ticket', 'user_id', 'create_date', (), 'clickerp_roles.role_service', 'tiket'),
    ('repair.order', 'create_uid', 'create_date', (), 'clickerp_roles.role_service', 'perbaikan'),
    ('mrp.production', 'user_id', 'create_date', (), 'clickerp_roles.role_production', 'order produksi'),
)
# Kata di jabatan, dari yang paling khusus. Dipakai hanya bila pekerjaannya tidak tercatat.
JOBS = (
    (r'human|personalia|\bhrd?\b|sdm|payroll', 'clickerp_roles.role_hr'), (r'financ|account|akunt|keuangan|pajak|\btax\b|kasir', 'clickerp_roles.role_accountant'),
    (r'purchas|procure|pembelian|import', 'clickerp_roles.role_supply'), (r'gudang|warehouse|logisti|driver|kurir|ekspedisi', 'clickerp_roles.role_warehouse'),
    (r'teknisi|technician|service|servis|support|helpdesk|customer care|kalibrasi', 'clickerp_roles.role_service'), (r'produksi|production|operator', 'clickerp_roles.role_production'),
    (r'sales|market|marcom|sosmed|social media|pemasaran|penjualan|content|desain|design|\bseo\b', 'clickerp_roles.role_sales'),
)
COMPUTERS = r'\bit\b|programmer|software|web engineer|developer|komputer'      # “operator komputer” bukan operator produksi; perannya dipilih administrator
LEADS = {'clickerp_roles.role_sales': 'clickerp_roles.role_sales_manager'}


def split_values(*texts):
    """Beberapa nilai yang ditulis dalam satu isian dipisah; urutannya tetap dan tanpa pengulangan."""
    found = []
    for text in texts:
        for part in re.split(r'[;,\n]|\s/\s', str(text or '')):
            part = ' '.join(part.split())
            if part and part.lower() not in {value.lower() for value in found}:
                found.append(part)
    return found


def emails(*texts):
    """(yang benar bentuknya, sisanya)"""
    values = split_values(*texts)
    return [value for value in values if EMAIL.match(value)], [value for value in values if not EMAIL.match(value)]


def person_name(text):
    """Nama tanpa spasi ganda dan tanpa koma yang tertinggal di ujungnya, karena ikut tercetak di sapaan surat."""
    return ' '.join(str(text or '').split()).strip(' ,;')


def phone_key(text):
    digits = re.sub(r'\D', '', str(text or ''))
    if digits.startswith('0'):
        digits = '62' + digits[1:]
    return digits if 9 <= len(digits) <= 15 and len(set(digits[2:])) > 2 else ''


def phones(*texts):
    """Nomor yang ditulis berbeda tetapi sama hanya disimpan sekali."""
    seen, found = set(), []
    for value in split_values(*texts):
        key = phone_key(value) or re.sub(r'\D', '', value)
        if key and key not in seen:
            seen.add(key)
            found.append(value)
    return found


def name_key(text):
    return re.sub(r'[^a-z0-9]', '', LEGAL.sub(' ', re.sub(r'[.,]', ' ', str(text or '').lower())))


def place_key(text):
    """“DKI Jakarta” dan “Daerah Istimewa Yogyakarta” sama dengan “Jakarta” dan “Yogyakarta”."""
    text = re.sub(r'\b(dki|di|daerah (khusus|istimewa)( ibukota)?|provinsi|propinsi)\b', ' ', str(text or '').lower()).replace('sumatera', 'sumatra')
    return re.sub(r'[^a-z0-9]', '', text)


def html_or_empty(text):
    return text if text and EMPTY_HTML.sub('', text) else ''


def _unscramble(match):
    try:
        return b''.join(char.encode('cp1252') if char not in '\x81\x8d\x8f\x90\x9d' and ord(char) not in range(0x80, 0xa0) else bytes([ord(char)]) for char in match[0]).decode('utf-8')
    except (UnicodeError, ValueError):
        return match[0]


def repaired(text):
    """“0.2Î¼m” menjadi “0.2μm”: huruf yang dulu rusak saat diimpor. Hanya diganti bila hasilnya pasti."""
    return re.sub(r'[\u0080-\uffff]{2,}', _unscramble, text) if text else text


def job_role(title):
    text = str(title or '').lower()
    jobs = JOBS[-1:] if re.search(COMPUTERS, text) else JOBS
    return next((role for words, role in jobs if re.search(words, text)), None)


def propose_roles(work, leads=False, job=''):
    """work: {peran: jumlah pekerjaan}. Yang hanya sesekali dikerjakan tidak dihitung sebagai perannya."""
    most = max(work.values(), default=0)
    roles = {role for role, count in work.items() if count >= MIN_WORK and count >= most * SHARE}
    if not roles and (hint := job_role(job)):
        roles = {hint}
    return sorted({LEADS.get(role, role) if leads else role for role in roles})


def same_groups(people, important):
    """Kelompok perusahaan berbeda yang memakai email atau nomor yang sama, dan sedikitnya satu pernah bertransaksi.

    people: [(id, id perusahaannya, {kunci})]. Hasilnya [(tuple id perusahaan, {kunci yang sama})]; satu kelompok hanya muncul sekali."""
    owners = defaultdict(set)
    for _person, company, keys in people:
        for key in keys:
            owners[key].add(company)
    groups = defaultdict(set)
    for key, companies in owners.items():
        if 1 < len(companies) <= SHARED_BY_MANY and companies & important:
            groups[tuple(sorted(companies))].add(key)
    return sorted(groups.items())


def last_number(prefix, suffix, names):
    """Nomor terakhir dengan format itu, atau 0. Bila formatnya bertahun, hanya tahun terbaru yang dihitung, karena banyak nomor diulang tiap tahun."""
    def pattern(text):
        pieces = re.split(r'%\((\w+)\)s', text or '')
        return ''.join(re.escape(piece) if place % 2 == 0 else r'(\d+)' if piece in ('year', 'y') else r'\d+' for place, piece in enumerate(pieces))
    before, after = pattern(prefix), pattern(suffix)
    shape, seat = re.compile(f'{before}(\\d+){after}' + (r'(?:\D.*)?' if suffix else '')), before.count('(\\d+)') + 1
    found = []
    for name in names:
        if match := shape.fullmatch(name or ''):
            values = [int(value) for value in match.groups()]
            number = values.pop(seat - 1)
            found.append((values, number))
    return max(found)[1] if found else 0


def pasted(html):
    """Gambar yang ditempel di uraian: (jenis, isi base64, nomor lampiran). Salah satu dari isi dan nomornya kosong."""
    return [(kind or '', re.sub(r'\s', '', content or ''), int(number or 0)) for kind, content, number in PASTED.findall(str(html or ''))]
