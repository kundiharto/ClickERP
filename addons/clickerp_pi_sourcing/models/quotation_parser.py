"""Penguraian teks penawaran pemasok — aturan murni (tanpa AI, tanpa jaringan, tanpa ORM).

`parse(text, today)` → {'header': {nama: hasil}, 'rows': [{'raw': str, 'cells': {nama: hasil}}], 'skipped': [str]}.
Keyakinan harga: high = bertanda mata uang; medium = "@"/"harga"; low = angka telanjang di ujung baris."""
import re
from datetime import date, timedelta

from odoo.addons.clickerp_smartfill.models import parsers
from odoo.addons.clickerp_smartfill.models.parsers import hasil

NUM = parsers._NUM
CURRENCIES = {'rp': 'IDR', 'idr': 'IDR', 'usd': 'USD', 'us$': 'USD', '$': 'USD', 'eur': 'EUR', '€': 'EUR', 'sgd': 'SGD', 's$': 'SGD',
              'cny': 'CNY', 'rmb': 'CNY', '¥': 'CNY'}
_CUR = r'(?:us\$|s\$|\$|€|¥|\b(?:rp|idr|usd|eur|sgd|cny|rmb)(?![a-z]))\.?'
_PER = r'(?:\s*,-)?(?:\s*(?:/|per\s+)\s*(?:unit|pcs|pc|set|buah|meter|m|kg)\b)?'
PRICE_PATTERNS = (
    (rf'(?:@\s*|\b(?:harga|price)\s*[:=]?\s*)?(?P<cur>{_CUR})\s*(?P<num>{NUM}){_PER}', 'high'),
    (rf'(?:@\s*|\b(?:harga|price)\s*[:=]?\s*)?(?P<num>{NUM})\s*(?P<cur>\b(?:idr|usd|eur|sgd|cny|rmb)\b){_PER}', 'high'),
    (rf'(?:@\s*|\b(?:harga|price)\s*[:=]\s*|\b(?:harga|price)\s+)(?P<num>{NUM}){_PER}', 'medium'),
    (rf'(?<![\w.,/-])(?P<num>\d{{1,3}}(?:[.,]\d{{3}})+|\d{{4,}})(?:[.,]\d{{2}})?{_PER}\s*$', 'low'),
)
MONTHS = {m: i for i, names in enumerate((
    ('januari', 'january', 'jan'), ('februari', 'february', 'feb'), ('maret', 'march', 'mar'), ('april', 'apr'), ('mei', 'may'),
    ('juni', 'june', 'jun'), ('juli', 'july', 'jul'), ('agustus', 'august', 'agu', 'aug'), ('september', 'sep'),
    ('oktober', 'october', 'okt', 'oct'), ('november', 'nov'), ('desember', 'december', 'des', 'dec')), 1) for m in names}
DURATION = {'hari': 1, 'day': 1, 'days': 1, 'minggu': 7, 'week': 7, 'weeks': 7, 'bulan': 30, 'month': 30, 'months': 30}
_LEAD = r'(?:lead\s*time|waktu\s+kirim|waktu\s+pengiriman|pengiriman|delivery|indent)\s*[:=]?\s*(?P<n>\d+)\s*(?:-\s*\d+\s*)?(?P<u>hari|days?|minggu|weeks?|bulan|months?)\b(?:\s+kerja)?'
_WARRANTY = r'(?:garansi|warranty|jaminan)\s*[:=]?\s*(?P<n>\d+)\s*(?P<u>bulan|months?|tahun|years?)\b'
_MOQ = r'\b(?:moq|min(?:imum|imal)?\.?\s*order)\s*[:=]?\s*(?P<n>\d+)\s*(?:unit|pcs|set|buah)?\b'
_TIER = r'(?:\bmin(?:imal|imum)?\.?\s*(?:beli|pembelian|qty)\s*[:=]?\s*|≥\s*|>=\s*)(?P<n>\d+)\s*(?:unit|pcs|set|buah)?\b'
_SKU = (r'\(\s*(?:p/?n|part\s*no\.?|sku|kode)\s*[:.]?\s*(?P<a>[^)]+?)\s*\)|\b(?:p/n|sku|kode|part\s*no\.?)\s*[:.]\s*(?P<b>[\w\-./]+)')
_SKU_BARE = r'\(\s*(?P<a>(?=[^)]*\d)[A-Z0-9][A-Z0-9\-./ ]{3,})\s*\)'
_INCOTERM = r'\b(EXW|FCA|FAS|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP)\b'
_NOT_ITEM = re.compile(r'^\s*(?:grand\s*total|sub\s*-?\s*total|total|ppn|pph|pajak|diskon|discount|ongkir|ongkos|biaya\s+kirim|dp\b|down\s*payment)', re.I)
_META_LINE = re.compile(r'^\s*(?:(?:harga|penawaran|quotation)\s+)?(?:berlaku|valid|no\b|nomor|ref\b|tanggal|date|alamat|npwp|telp|tel\b|hp\b|wa\b|fax)', re.I)
_HEADERS = {
    'description_supplier': {'nama', 'nama barang', 'barang', 'item', 'produk', 'deskripsi', 'description', 'uraian', 'product'},
    'supplier_sku': {'kode', 'kode barang', 'sku', 'part number', 'part no', 'p/n'},
    'unit_price': {'harga', 'harga satuan', 'unit price', 'price', 'harga/unit'},
    'moq': {'moq'}, 'lead_time_days': {'lead time', 'waktu kirim', 'pengiriman'}, 'warranty_months': {'garansi', 'warranty'},
    'min_qty': {'jumlah minimal', 'min qty'},
}


def _days(number, unit):
    return int(number) * DURATION[unit.lower()]


def _months(number, unit):
    return int(number) * (12 if unit.lower().startswith(('tahun', 'year')) else 1)


def _date(text):
    m = re.search(r'(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})', text)
    if m and m.group(2).lower() in MONTHS:
        parts = (int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    else:
        m = re.search(r'\b(\d{4})-(\d{2})-(\d{2})\b', text)
        if m:
            parts = tuple(int(x) for x in m.groups())
        else:
            m = re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b', text)
            if not m:
                return None
            parts = (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    try:
        return date(*parts)
    except ValueError:
        return None


def _header_line(line, today, header):
    """Baris tanpa harga: nomor penawaran, masa berlaku, lead time/garansi/MOQ umum, incoterm, syarat bayar."""
    m = re.search(r'(?:\b(?:no|nomor|ref|referensi)\b\.?\s*(?:penawaran|quotation|quote|sph|kutipan)|\b(?:quotation|quote|sph|penawaran)\s*(?:no|nomor|ref)\b\.?|^\s*ref\b\.?)\s*[:#]\s*(\S+)', line, re.I)
    if m:
        header['supplier_reference'] = hasil(m.group(1).strip('.,;')[:60], 'rule', 'high')
    if re.search(r'\b(?:berlaku|valid(?:ity)?)\b', line, re.I):
        until = _date(line)
        if until:
            header['valid_until_date'] = hasil(until.isoformat(), 'rule', 'high')
        else:
            m = re.search(r'(\d+)\s*(hari|days?|minggu|weeks?|bulan|months?)\b', line, re.I)
            if m:
                until = today + timedelta(days=_days(m.group(1), m.group(2)))
                header['valid_until_date'] = hasil(until.isoformat(), 'rule', 'medium')
    for key, pattern, convert in (('lead_time_days', _LEAD, _days), ('warranty_months', _WARRANTY, _months)):
        m = re.search(pattern, line, re.I)
        if m:
            header[key] = hasil(convert(m.group('n'), m.group('u')), 'rule', 'medium')
    m = re.match(r'^\s*' + _MOQ, line, re.I)
    if m:
        header['moq'] = hasil(float(m.group('n')), 'rule', 'medium')
    m = re.search(_INCOTERM, line)
    if m:
        header['incoterm_code'] = hasil(m.group(1), 'rule', 'high')
    if re.search(r'\b(?:pembayaran|payment|termin|top)\b', line, re.I):
        m = re.search(r'(\d{1,3})\s*(?:hari|days?)\b|\btop\s*[:=]?\s*(\d{1,3})\b|\bnet\s*(\d{1,3})\b', line, re.I)
        if m:
            header['payment_days'] = hasil(int(next(g for g in m.groups() if g)), 'rule', 'medium')


class _Line:
    """Baris yang dikikis: setiap pola yang cocok dibuang, sisanya jadi uraian."""

    def __init__(self, text):
        self.text = text

    def take(self, pattern, flags=re.I):
        m = re.search(pattern, self.text, flags)
        if m:
            self.text = self.text[:m.start()] + ' ' + self.text[m.end():]
        return m


def _item(raw):
    if _NOT_ITEM.match(raw) or _META_LINE.match(raw) or parsers.PHONE_RE.search(raw):
        return None
    line = _Line(parsers._BULLET.sub('', raw).strip())
    cells = {}
    for key, pattern, convert in (('lead_time_days', _LEAD, _days), ('warranty_months', _WARRANTY, _months)):
        m = line.take(pattern)
        if m:
            cells[key] = hasil(convert(m.group('n'), m.group('u')), 'rule', 'high')
    for key, pattern in (('moq', _MOQ), ('min_qty', _TIER)):
        m = line.take(pattern)
        if m:
            cells[key] = hasil(float(m.group('n')), 'rule', 'high')
    m = line.take(_SKU)
    if m:
        cells['supplier_sku'] = hasil((m.group('a') or m.group('b')).strip(), 'rule', 'high')
    else:
        m = line.take(_SKU_BARE, 0)
        if m:
            cells['supplier_sku'] = hasil(m.group('a').strip(), 'rule', 'medium')
    line.text = line.text.strip(' ,;.|')
    for pattern, confidence in PRICE_PATTERNS:
        if confidence == 'low' and _date(raw):   # tahun pada tanggal bukan harga
            continue
        m = line.take(pattern)
        if m:
            cells['unit_price'] = hasil(parsers.to_number(m.group('num')), 'rule', confidence)
            currency = m.groupdict().get('cur')
            if currency:
                cells['currency_code'] = hasil(CURRENCIES[currency.lower().rstrip('.')], 'rule', 'high')
            break
    if 'unit_price' not in cells:
        return None
    # jumlah yang diminta bukan tingkat harga: dibuang dari uraian, tidak dipetakan
    line.take(r'\b\d+\s*(?:x\b|(?:unit|pcs|pc|set|buah)\b)|\bx\s*\d+\b')
    name = re.sub(r'\s+', ' ', re.sub(r'\(\s*\)', ' ', line.text)).strip(' -–—:,;@|/.=')
    if len(name) < 2:
        return None
    cells['description_supplier'] = hasil(name[:200], 'rule', 'high' if cells['unit_price']['confidence'] == 'high' else 'medium')
    return {'raw': raw.strip(), 'cells': cells}


def _table_header(cells):
    mapping = {}
    for index, cell in enumerate(cells):
        key = re.sub(r'\(.*?\)', '', cell).strip().lower()
        for field, words in _HEADERS.items():
            if key in words and field not in mapping.values():
                mapping[index] = field
                if field == 'unit_price':
                    m = re.search(r'\((\w+)\)', cell)
                    if m and m.group(1).lower() in CURRENCIES:
                        mapping['currency'] = CURRENCIES[m.group(1).lower()]
    return mapping if {'description_supplier', 'unit_price'} <= set(mapping.values()) else None


def _table_row(cells, mapping):
    data = {mapping[i]: c.strip() for i, c in enumerate(cells) if i in mapping and c.strip()}
    if not data.get('description_supplier') or not data.get('unit_price'):
        return None
    price = re.search(rf'(?P<cur>{_CUR})?\s*(?P<num>{NUM})', data['unit_price'], re.I)
    if not price:
        return None
    out = {'description_supplier': hasil(data['description_supplier'][:200], 'rule', 'high'),
           'unit_price': hasil(parsers.to_number(price.group('num')), 'rule', 'high')}
    currency = CURRENCIES[price.group('cur').lower().rstrip('.')] if price.group('cur') else mapping.get('currency')
    if currency:
        out['currency_code'] = hasil(currency, 'rule', 'high')
    if data.get('supplier_sku'):
        out['supplier_sku'] = hasil(data['supplier_sku'], 'rule', 'high')
    for key in ('moq', 'min_qty', 'lead_time_days', 'warranty_months'):
        m = re.match(r'(\d+)\s*([A-Za-z]*)', data.get(key, ''))
        if not m:
            continue
        number, unit = m.group(1), m.group(2).lower()
        if key == 'lead_time_days':
            out[key] = hasil(_days(number, unit if unit in DURATION else 'hari'), 'rule', 'high' if unit in DURATION else 'medium')
        elif key == 'warranty_months':
            out[key] = hasil(_months(number, unit or 'bulan'), 'rule', 'high' if unit else 'medium')
        else:
            out[key] = hasil(float(number), 'rule', 'high')
    return {'raw': '\t'.join(cells), 'cells': out}


def parse(text, today):
    header, rows, skipped, mapping = {}, [], [], None
    for raw in (text or '').replace('\r', '').split('\n'):
        if not raw.strip():
            continue
        cells = parsers._split_cells(raw)
        if cells and len(cells) >= 2:
            found = _table_header(cells)
            if found:
                mapping = found
                continue
            if mapping:
                row = _table_row(cells, mapping)
                if row:
                    rows.append(row)
                    continue
        row = _item(raw)
        if row:
            rows.append(row)
        else:
            if _NOT_ITEM.match(raw):
                skipped.append(raw.strip())
            _header_line(raw, today, header)
    for row in rows:   # ketentuan umum berlaku untuk baris yang tidak menyebut sendiri
        for key in ('lead_time_days', 'warranty_months', 'moq'):
            if key in header and key not in row['cells']:
                row['cells'][key] = dict(header[key])
    return {'header': header, 'rows': rows, 'skipped': skipped}
