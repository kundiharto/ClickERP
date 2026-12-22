"""Penguraian GS1-128 dasar (tanpa bergantung modul `barcodes_gs1_nomenclature`).

AI yang didukung: 00 (SSCC), 01 (GTIN), 02 (GTIN isi), 10 (lot), 11/13/15/17 (tanggal),
21 (serial), 30/37 (jumlah), 310x–315x (berat/ukuran, digit terakhir = posisi desimal).
Bentuk masukan: string mentah dengan pemisah FNC1 (GS, \\x1d) atau bentuk tampilan "(01)...(10)...".
"""
import calendar
import re
from datetime import date

GS = '\x1d'
SYMBOLOGY_PREFIXES = (']C1', ']e0', ']d2', ']Q3', ']J1')

# AI -> (panjang, tetap?)  untuk yang variabel, panjang = maksimum
FIXED = {'00': 18, '01': 14, '02': 14, '11': 6, '13': 6, '15': 6, '17': 6, '20': 2}
VARIABLE = {'10': 20, '21': 20, '30': 8, '37': 8, '91': 30, '92': 30}
MEASURE_RE = re.compile(r'^(31|32|33|34|35|36)\d{2}$')   # 4 digit, nilai 6 digit
NAMES = {
    '00': 'sscc', '01': 'gtin', '02': 'gtin_content', '10': 'lot', '11': 'prod_date', '13': 'pack_date',
    '15': 'best_before', '17': 'expiry', '21': 'serial', '30': 'qty', '37': 'qty',
}


def check_digit_ok(number):
    """Digit pemeriksa GS1 (modulo 10) untuk 00/01/02 (panjang tetap, digit terakhir = pemeriksa)."""
    if not number.isdigit() or len(number) < 2:
        return False
    body, check = number[:-1], int(number[-1])
    total = 0
    for i, ch in enumerate(reversed(body)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return (10 - total % 10) % 10 == check


def parse_date(value):
    """YYMMDD -> date; DD=00 berarti akhir bulan; YY<=50 -> 20YY."""
    if len(value) != 6 or not value.isdigit():
        return None
    yy, mm, dd = int(value[:2]), int(value[2:4]), int(value[4:])
    year = 2000 + yy if yy <= 50 else 1900 + yy
    if not 1 <= mm <= 12:
        return None
    if dd == 0:
        dd = calendar.monthrange(year, mm)[1]
    try:
        return date(year, mm, dd)
    except ValueError:
        return None


def _strip_prefix(code):
    for prefix in SYMBOLOGY_PREFIXES:
        if code.startswith(prefix):
            return code[len(prefix):]
    return code


def looks_like_gs1(code):
    """Heuristik murah sebelum menguraikan penuh: mulai dengan AI yang dikenal dan cukup panjang."""
    code = _strip_prefix(code or '')
    if code.startswith('('):
        return True
    if GS in code:
        return True
    return len(code) >= 16 and code[:2] in ('00', '01', '02', '10', '11', '13', '15', '17', '21', '30', '37') and code.isalnum() and code[:2].isdigit()


def _item(ai, value):
    item = {'ai': ai, 'raw': value, 'name': NAMES.get(ai)}
    if ai in ('11', '13', '15', '17'):
        d = parse_date(value)
        if not d:
            return None
        item['value'] = d.isoformat()
    elif ai in ('30', '37'):
        if not value.isdigit():
            return None
        item['value'] = int(value)
    elif MEASURE_RE.match(ai):
        if not value.isdigit():
            return None
        item['value'] = int(value) / (10 ** int(ai[3]))
        item['name'] = 'measure'
    elif ai in ('00', '01', '02'):
        if not check_digit_ok(value):
            return None
        item['value'] = value
    else:
        item['value'] = value
    return item


def parse(code):
    """Uraikan kode GS1 -> daftar item [{'ai','value','raw','name'}] atau None bila bukan GS1 yang sah."""
    code = _strip_prefix((code or '').strip('\r\n'))
    if not code:
        return None
    items = []
    if code.startswith('('):
        parts = re.findall(r'\((\d{2,4})\)([^(]*)', code)
        if not parts or ''.join('(%s)%s' % p for p in parts) != code:
            return None
        for ai, value in parts:
            if ai in FIXED and len(value) != FIXED[ai]:
                return None
            if ai in VARIABLE and not 1 <= len(value) <= VARIABLE[ai]:
                return None
            if not (ai in FIXED or ai in VARIABLE or MEASURE_RE.match(ai)):
                return None
            item = _item(ai, value)
            if not item:
                return None
            items.append(item)
        return items
    pos = 0
    n = len(code)
    while pos < n:
        if code[pos] == GS:
            pos += 1
            continue
        ai = None
        if MEASURE_RE.match(code[pos:pos + 4]):
            ai, length, variable = code[pos:pos + 4], 6, False
            pos += 4
        elif code[pos:pos + 2] in FIXED:
            ai = code[pos:pos + 2]
            length, variable = FIXED[ai], False
            pos += 2
        elif code[pos:pos + 2] in VARIABLE:
            ai = code[pos:pos + 2]
            length, variable = VARIABLE[ai], True
            pos += 2
        else:
            return None
        if variable:
            end = code.find(GS, pos)
            end = n if end == -1 else end
            value = code[pos:end]
            if not value or len(value) > length:
                return None
            pos = end
        else:
            value = code[pos:pos + length]
            if len(value) != length:
                return None
            pos += length
        item = _item(ai, value)
        if not item:
            return None
        items.append(item)
    return items or None


def is_gtin(code):
    """Kode polos dengan panjang GTIN dan digit pemeriksa yang benar."""
    if not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return False
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(code[:-1])))
    return (10 - total % 10) % 10 == int(code[-1])


def gtin_candidates(gtin):
    """Variasi barcode produk yang setara dengan GTIN-14 (EAN-13, UPC-12, EAN-8 dengan nol di depan)."""
    stripped = gtin.lstrip('0')
    cands = {gtin, stripped}
    for width in (8, 12, 13, 14):
        if len(stripped) <= width:
            cands.add(stripped.rjust(width, '0'))
    cands.discard('')
    return cands
