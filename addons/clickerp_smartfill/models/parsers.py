"""Penguraian berbasis aturan (tanpa AI, tanpa jaringan). Fungsi murni: teks masuk, struktur keluar.

Dipakai oleh SmartFillService dan oleh profil modul lain. Setiap hasil berbentuk
`{'value': ..., 'source': 'rule', 'confidence': 'high'|'medium'|'low'}` (lihat `hasil()`).
"""
import re

from ..lib.identifiers import normalize_phone_e164

SOURCES = ('rule', 'lookup', 'ai')
CONFIDENCES = ('high', 'medium', 'low')

# Satuan yang umum ditulis di WhatsApp/email. Kunci = bentuk tertulis, nilai = nama yang dicari di uom.uom.
UNIT_WORDS = {
    'pcs': 'Units', 'pc': 'Units', 'unit': 'Units', 'units': 'Units', 'buah': 'Units', 'bh': 'Units', 'biji': 'Units', 'ea': 'Units',
    'set': 'Units', 'paket': 'Units', 'pak': 'Units', 'lembar': 'Units', 'btg': 'Units', 'batang': 'Units', 'roll': 'Units', 'rol': 'Units',
    'box': 'Units', 'dus': 'Units', 'karton': 'Units', 'lusin': 'Dozens',
    'kg': 'kg', 'kilo': 'kg', 'gr': 'g', 'gram': 'g', 'ton': 't', 'ltr': 'L', 'liter': 'L', 'l': 'L',
    'm': 'm', 'meter': 'm', 'mtr': 'm', 'cm': 'cm', 'mm': 'mm',
}
_UNIT_RE = '|'.join(sorted((re.escape(u) for u in UNIT_WORDS), key=len, reverse=True))
_NUM = r'\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?'

EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
PHONE_RE = re.compile(r'(?<![\w/])(?:\+62|62|0)8\d{2}[\s\-.]?\d{3,4}[\s\-.]?\d{2,5}(?!\d)|(?<![\w/])\+?62[\s\-.]?\d{2,3}[\s\-.]?\d{3,4}[\s\-.]?\d{3,5}(?!\d)')
COMPANY_RE = re.compile(r'\b(?:PT|CV|UD|PD|Koperasi|Yayasan|Toko)\.?\s+[A-Z][\w&.\- ]{2,60}', re.U)
_GREETING = re.compile(r'^(?:selamat\s+(?:pagi|siang|sore|malam)|halo|hai|hi|dear|yth|kepada|pak|bu|bapak|ibu|mohon|tolong|minta|permisi|terima kasih|thanks?)\b', re.I)
_BULLET = re.compile(r'^\s*(?:[-*•·–—]|\d{1,3}[.)]|\(\d{1,3}\))\s*')


def hasil(value, source='rule', confidence='high', **extra):
    """Bentuk keluaran baku SmartFill: {value, source, confidence} (+ kunci tambahan seperti `via`, `display`)."""
    if source not in SOURCES:
        raise ValueError(f'source harus salah satu dari {SOURCES}, bukan {source!r}')
    if confidence not in CONFIDENCES:
        raise ValueError(f'confidence harus salah satu dari {CONFIDENCES}, bukan {confidence!r}')
    out = {'value': value, 'source': source, 'confidence': confidence}
    out.update(extra)
    return out


def to_number(text):
    """'1.500' → 1500.0 ; '2,5' → 2.5 ; '1,500.75' → 1500.75 ; '0,125' → 0.125. Tanda titik/koma ganda diperlakukan sebagai pemisah ribuan."""
    s = text.strip()
    if s.startswith('-'):
        return -to_number(s[1:])
    if re.fullmatch(r'0+[.,]\d+', s):       # ribuan tidak pernah diawali nol
        return float(s.replace(',', '.'))
    if re.fullmatch(r'\d{1,3}(?:[.,]\d{3})+', s):
        return float(re.sub(r'[.,]', '', s))
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+,\d+', s):
        return float(s.replace('.', '').replace(',', '.'))
    if re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d+', s):
        return float(s.replace(',', ''))
    return float(s.replace(',', '.'))


def is_ambiguous_number(text):
    """'1.500' bisa seribu lima ratus atau satu koma lima. Dibaca sebagai ribuan; untuk angka teknis sebaiknya dicek."""
    return bool(re.fullmatch(r'-?[1-9]\d{0,2}[.,]\d{3}', text.strip()))


def normalize_phone(raw):
    """Nomor telepon Indonesia → bentuk +62…; kembalikan None bila tampak bukan nomor."""
    phone = normalize_phone_e164(raw)
    return phone if phone.startswith('+62') else None


def parse_contact(text):
    """Cari email, telepon, dan nama perusahaan dalam teks. Mengembalikan {field: hasil}."""
    out = {}
    emails = EMAIL_RE.findall(text or '')
    if emails:
        out['email_from'] = hasil(emails[0].lower(), 'rule', 'high' if len(set(emails)) == 1 else 'medium')
    phones = []
    for m in PHONE_RE.finditer(text or ''):
        phone = normalize_phone(m.group(0))
        if phone and phone not in phones:
            phones.append(phone)
    if phones:
        out['phone'] = hasil(phones[0], 'rule', 'high' if len(phones) == 1 else 'medium')
    companies = [c.strip(' .,-') for c in COMPANY_RE.findall(text or '')]
    if companies:
        out['customer_name'] = hasil(companies[0], 'rule', 'medium' if len(set(companies)) == 1 else 'low')
    else:
        signature = _signature_name(text or '')
        if signature:
            out['customer_name'] = hasil(signature, 'rule', 'low')
    return out


def _signature_name(text):
    """Nama di baris terakhir pesan ("Terima kasih, Budi") — hanya petunjuk, selalu keyakinan rendah."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    for ln in reversed(lines[-3:]):
        m = re.match(r'^(?:salam|regards|best regards|hormat kami|terima kasih)[,.:\s-]*([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+){0,2})$', ln)
        if m:
            return m.group(1)
    return None


def _split_cells(line):
    if '\t' in line:
        return [c.strip() for c in line.split('\t')]
    if line.count(';') >= 1 and ';' in line:
        return [c.strip() for c in line.split(';')]
    return None


_HEADER_WORDS = {
    'name': {'nama', 'nama barang', 'barang', 'item', 'produk', 'deskripsi', 'description', 'uraian', 'keterangan', 'product'},
    'qty': {'qty', 'jumlah', 'jml', 'kuantitas', 'quantity', 'volume', 'vol'},
    'uom': {'satuan', 'sat', 'uom', 'unit'},
    'target_price': {'harga', 'harga target', 'target', 'target harga', 'price', 'harga satuan'},
}


def _header_map(cells):
    mapping = {}
    for idx, cell in enumerate(cells):
        key = cell.strip().lower()
        for field, words in _HEADER_WORDS.items():
            if key in words and field not in mapping.values():
                mapping[idx] = field
                break
    return mapping if 'name' in mapping.values() else {}


def parse_request_lines(text):
    """Urai daftar kebutuhan produk dari teks WA/email atau baris tempelan Excel.

    Mengembalikan daftar baris: {'raw', 'name': hasil, 'qty': hasil, 'uom_text': hasil|None, 'target_price': hasil|None}.
    Keyakinan: high = jumlah & satuan terbaca jelas; medium = jumlah terbaca tanpa satuan; low = jumlah tidak ditemukan
    (jumlah diisi 1 sebagai usulan) atau baris tampak seperti kalimat biasa.
    """
    rows, header = [], {}
    lines = [ln.rstrip() for ln in (text or '').replace('\r', '').split('\n')]
    for ln in lines:
        if not ln.strip():
            continue
        cells = _split_cells(ln)
        if cells and len(cells) >= 2:
            hmap = _header_map(cells)
            if hmap and not rows:
                header = hmap
                continue
            row = _row_from_cells(cells, header)
            if row:
                rows.append(row)
            continue
        row = _row_from_free_text(ln)
        if row:
            rows.append(row)
    return rows


def _row_from_cells(cells, header):
    if header:
        data = {header[i]: c for i, c in enumerate(cells) if i in header and c}
    else:  # tanpa header: tebak — kolom pertama nama; angka pertama jumlah; kata satuan sesudahnya
        data = {'name': cells[0]}
        for c in cells[1:]:
            if 'qty' not in data and re.fullmatch(_NUM, c.strip()):
                data['qty'] = c
            elif 'uom' not in data and c.strip().lower() in UNIT_WORDS:
                data['uom'] = c
            elif 'target_price' not in data and re.fullmatch(_NUM, c.strip()):
                data['target_price'] = c
    name = (data.get('name') or '').strip()
    if len(name) < 2:
        return None
    conf = 'high' if header else 'medium'
    row = {'raw': '\t'.join(cells), 'name': hasil(name, 'rule', conf), 'uom_text': None, 'target_price': None}
    if data.get('qty'):
        try:
            row['qty'] = hasil(to_number(data['qty']), 'rule', conf)
        except ValueError:
            row['qty'] = hasil(1.0, 'rule', 'low', note='jumlah tidak terbaca')
    else:
        row['qty'] = hasil(1.0, 'rule', 'low', note='jumlah tidak ditemukan; diusulkan 1')
    if data.get('uom'):
        row['uom_text'] = hasil(data['uom'].strip(), 'rule', 'high' if header else 'medium')
    if data.get('target_price'):
        try:
            row['target_price'] = hasil(to_number(data['target_price']), 'rule', 'medium')
        except ValueError:
            pass
    return row


_COUNT_UNITS = '|'.join(sorted((re.escape(u) for u, name in UNIT_WORDS.items() if name in ('Units', 'Dozens')), key=len, reverse=True))
_SIZE_UNITS = '|'.join(sorted((re.escape(u) for u, name in UNIT_WORDS.items() if name not in ('Units', 'Dozens')), key=len, reverse=True))
_SIZE_AT_END = re.compile(rf'(?<![\w.,])(?:{_NUM})\s*(?:{_SIZE_UNITS})\s*$', re.I)
_COUNTED = re.compile(rf'(?<![\w.,/])(?P<qty>{_NUM})\s*(?P<uom>{_COUNT_UNITS})\b\.?', re.I)
_LEADING_NUMBER = re.compile(r'^(?P<qty>\d{1,4})(?P<times>\s*x)?\s+(?=[^\W\d])', re.I)


def _row_with_size(line, s):
    """Baris yang diakhiri ukuran barang ("2 unit Dehumidifier 20 liter"): jumlahnya angka bersatuan hitung (unit, set, …),
    ukurannya tetap di nama. Tanpa jumlah lain, angka di ujung memang jumlahnya ("Oli hidrolik 20 liter") → None."""
    if not _SIZE_AT_END.search(s):
        return None
    counted = list(_COUNTED.finditer(s))
    m = counted[0] if len(counted) == 1 else None if counted else _LEADING_NUMBER.match(s)
    if not m:
        return None
    sure = bool(counted or m.group('times'))
    name = re.sub(r'\s+', ' ', f'{s[:m.start()].rstrip(" -–:,(")} {s[m.end():].lstrip(" -–:,)")}').strip()
    qty = to_number(m.group('qty'))
    if qty <= 0 or _SIZE_AT_END.fullmatch(name):
        return None
    uom = m.groupdict().get('uom')
    note = {} if sure else {'note': 'angka di depan dibaca sebagai jumlah dan angka di ujung sebagai ukuran'}
    return {'raw': line.strip(), 'name': hasil(name, 'rule', 'high' if sure else 'medium'), 'qty': hasil(qty, 'rule', 'high' if sure else 'low', **note),
            'uom_text': hasil(uom, 'rule', 'high') if uom else None, 'target_price': None}


def _row_from_free_text(line):
    s = _BULLET.sub('', line).strip()
    if len(s) < 3 or _GREETING.match(s):
        return None
    if s.endswith(':'):  # kalimat pengantar ("mau tanya:"), bukan barang
        return None
    if EMAIL_RE.search(s) and len(s.split()) <= 4:
        return None
    if re.match(r'^(?:wa|hp|telp|tel|phone|email|e-mail|alamat|up|attn)\b\s*[:.]', s, re.I):
        return None
    sized = _row_with_size(line, s)
    if sized:
        return sized
    # pola: "<nama> x 5 pcs" | "<nama> - 5 unit" | "<nama> 5 unit" | "5 unit <nama>" | "5x <nama>"
    patterns = [
        (rf'^(?P<name>.+?)\s*[:\-–,(]?\s*(?:x|qty|jumlah)?\s*[:=]?\s*(?P<qty>{_NUM})\s*(?P<uom>{_UNIT_RE})\b\)?\s*$', 'high'),
        (rf'^(?P<qty>{_NUM})\s*(?P<uom>{_UNIT_RE})\b\.?\s+(?P<name>.+)$', 'high'),
        (rf'^(?P<qty>{_NUM})\s*x\s+(?P<name>.+)$', 'high'),
        (rf'^(?P<name>.+?)\s+[xX]\s*(?P<qty>{_NUM})\s*$', 'high'),
        (rf'^(?P<name>.+?)\s*[-–:]\s*(?P<qty>{_NUM})\s*$', 'medium'),
    ]
    for pattern, conf in patterns:
        m = re.match(pattern, s, re.I)
        if not m:
            continue
        name = m.group('name').strip(' -–:,.')
        if len(name) < 2 or re.fullmatch(_NUM, name):
            continue
        try:
            qty = to_number(m.group('qty'))
        except ValueError:
            continue
        if qty <= 0:
            continue
        uom = m.groupdict().get('uom')
        row = {'raw': line.strip(), 'name': hasil(name, 'rule', 'high' if conf == 'high' else 'medium'),
               'qty': hasil(qty, 'rule', conf if uom or conf == 'high' else 'medium'), 'uom_text': hasil(uom, 'rule', 'high') if uom else None,
               'target_price': None}
        # nomor spesifikasi seperti "0-60 m/s" membuat jumlah ambigu bila tanpa satuan
        if not uom and re.search(r'\d\s*[-–]\s*\d+\s*$', s):
            row['qty'] = hasil(qty, 'rule', 'low', note='angka di ujung baris bisa jadi bagian spesifikasi')
        return row
    # kalimat tanpa jumlah yang terbaca: anggap satu kebutuhan bila cukup pendek & tampak nama barang
    if len(s) <= 120 and len(s.split()) >= 1 and not s.endswith('?'):
        return {'raw': line.strip(), 'name': hasil(s.strip(' -–:,.'), 'rule', 'low', note='jumlah tidak ditemukan'),
                'qty': hasil(1.0, 'rule', 'low', note='jumlah tidak ditemukan; diusulkan 1'), 'uom_text': None, 'target_price': None}
    return None
