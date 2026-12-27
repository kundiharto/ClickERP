"""Membaca isi PO pelanggan dari tabel atau teks. Fungsi murni: tidak ada AI, jaringan, atau tebakan yang tidak bisa diperiksa.

Angka seperti "15.000" bisa berarti lima belas ribu atau lima belas. Bila PO menyebut jumlah harga, tafsir yang dipakai adalah
yang membuat jumlah × harga = jumlah harga."""
import re
from itertools import product

from odoo.addons.clickerp_smartfill.lib.identifiers import compact, plain_text
from odoo.addons.clickerp_smartfill.models.parsers import UNIT_WORDS, parse_request_lines, to_number

HEADERS = {
    'code': ('kode', 'kode barang', 'part number', 'part no', 'pn', 'item code', 'code', 'sku', 'model', 'tipe', 'type', 'no part', 'material'),
    'name': ('nama', 'nama barang', 'barang', 'item', 'produk', 'deskripsi', 'description', 'uraian', 'keterangan', 'product', 'item description',
             'nama barang jasa', 'deskripsi barang', 'material description', 'spesifikasi'),
    'qty': ('qty', 'jumlah', 'jml', 'kuantitas', 'quantity', 'volume', 'vol', 'banyaknya', 'order qty'),
    'uom': ('satuan', 'sat', 'uom', 'unit', 'units'),
    'price': ('harga', 'harga satuan', 'price', 'unit price', 'harga unit', 'hrg satuan', 'price unit', 'harga sat'),
    'amount': ('jumlah harga', 'total harga', 'total', 'amount', 'subtotal', 'sub total', 'nilai', 'total price', 'ext price', 'jumlah rp', 'extended price', 'total amount'),
}
TOTALS = ('grand total', 'total keseluruhan', 'total po', 'total order', 'total', 'sub total', 'subtotal', 'jumlah')
SKIP = ('ppn', 'pajak', 'vat', 'tax', 'dpp', 'diskon', 'discount', 'terbilang', 'ongkir', 'ongkos kirim', 'freight', 'dp')
PO_NUMBER = re.compile(r'(?:\b(?:no|nomor|number)\b\.?\s*(?:po\b|purchase\s+order\b|pesanan\b)|\b(?:po|purchase\s+order)\b\s*(?:no|number|nomor|num)?\b)\s*[.:#]*\s*'
                       r'(?P<number>(?=[\w./\-]*\d)[A-Za-z0-9][\w./\-]{2,40})', re.I)
NUMBER = re.compile(r'-?\d[\d.,]*')
AMOUNT = r'(?:rp\.?|idr|usd|us\$|\$|eur|€)?\s*\d[\d.,]*(?:,-)?'
ROW = re.compile(rf'^(?:\d{{1,3}}[.)]?\s+)?(?P<name>.*?[^\W\d].*?)\s+(?P<qty>\d[\d.,]*)\s*(?P<uom>[A-Za-z]{{1,8}}\.?)?\s+(?P<price>{AMOUNT})\s+(?P<amount>{AMOUNT})\s*$', re.I)


def candidates(text):
    """Semua tafsir wajar dari satu angka; tafsir Indonesia lebih dulu."""
    match = NUMBER.search(re.sub(r'(?i)rp\.?|idr|\s', '', str(text or '')))
    if not match:
        return []
    raw, found = match.group().rstrip('.,'), []
    for read in ((float, to_number) if re.fullmatch(r'-?\d+\.(?:0|\d{1,2}|\d{4,})', raw) else (to_number, float)):
        try:
            value = read(raw)
        except ValueError:
            continue
        if value not in found:
            found.append(value)
    return found


def settle(qty, price, amount):
    """(jumlah, harga, jumlah harga, cocok hitungannya). Diskon di PO wajar, jadi yang tidak pas tetap dipakai apa adanya."""
    options = [candidates(v) or [0.0] for v in (qty, price, amount)]
    for q, p, a in product(*options):
        if q and p and a and abs(q * p - a) <= max(1.0, abs(a) * 1e-6):
            return q, p, a, True
    return (*(o[0] for o in options), False)


def _columns(cells):
    found = {}
    for index, cell in enumerate(cells):
        key = re.sub(r'\b(?:rp|idr|usd)\b', '', plain_text(cell)).strip()
        for field, words in HEADERS.items():
            if field not in found and key in words:
                found[field] = index
                break
    if 'name' not in found and 'code' in found:
        found['name'] = found['code']
    return found if 'name' in found and ('qty' in found or 'price' in found) else {}


def _number_in(text):
    match = PO_NUMBER.search(text)
    return match.group('number').rstrip('.-/') if match else ''


def _total_row(cells, totals):
    """Baris total: dicatat, bukan barang. True bila barisnya memang bukan barang."""
    filled = [c for c in cells if c]
    label = plain_text(filled[0]) if filled else ''
    if any(label == w or label.startswith(w + ' ') for w in SKIP):
        return True
    word = next((w for w in TOTALS if label == w or label.startswith(w + ' ')), None)
    if not word or len(filled) > 3:
        return False
    values = candidates(filled[-1]) if len(filled) > 1 else candidates(re.sub(r'^[^\d]*', '', filled[0]))
    if values:
        totals.append(values[0])
    return True


def read_rows(rows):
    """Tabel (Excel, CSV, atau tempelan sel) → {'number', 'total', 'lines'}. Kepala surat di atas tabel boleh ada."""
    header, lines, totals, number = {}, [], [], ''
    for cells in rows:
        text = ' '.join(c for c in cells if c)
        number = number or _number_in(text)
        found = _columns(cells)
        if found and not header:
            header = found
            continue
        if not header or _total_row(cells, totals):
            continue
        pick = lambda field: cells[header[field]].strip() if field in header and header[field] < len(cells) else ''
        name, code = pick('name'), pick('code')
        if not name or not (pick('qty') or pick('price')):
            if lines and name and not any(pick(f) for f in ('qty', 'price', 'amount')):
                lines[-1]['name'] += ' ' + name   # uraian yang turun ke baris berikutnya
            continue
        qty, price, amount, sure = settle(pick('qty'), pick('price'), pick('amount'))
        lines.append({'name': name if not code or compact(code) in compact(name) else f'[{code}] {name}', 'qty': qty, 'uom': pick('uom'),
                      'price': price, 'amount': amount, 'sure': sure or not pick('amount')})
    return {'number': number, 'total': max(totals, default=0.0), 'lines': lines}


def read_text(text):
    """Teks bebas atau isi PDF. Baris berharga hanya diterima bila hitungannya pas; tanpa satu pun, dibaca sebagai daftar barang."""
    text = (text or '').replace('\r', '').replace('\xa0', ' ')
    if '\t' in text:
        table = read_rows([[c.strip() for c in row.split('\t')] for row in text.split('\n') if row.strip()])
        if table['lines']:
            return table
    lines, totals = [], []
    for row in text.split('\n'):
        row = re.sub(r'\s+', ' ', row).strip()
        match = ROW.match(row)
        if match and not _total_row([row], []):
            qty, price, amount, sure = settle(match['qty'], match['price'], match['amount'])
            if sure:
                uom = (match['uom'] or '').rstrip('.')
                lines.append({'name': match['name'].strip(' -–:'), 'qty': qty, 'uom': uom if uom.lower() in UNIT_WORDS else '', 'price': price, 'amount': amount, 'sure': True})
                continue
        _total_row([row], totals)
    if not lines and len(text) < 5000:
        body = '\n'.join(r for r in text.split('\n') if not PO_NUMBER.search(r) and not _total_row([r.strip()], []))
        lines = [{'name': row['name']['value'], 'qty': row['qty']['value'], 'uom': row['uom_text']['value'] if row['uom_text'] else '',
                  'price': row['target_price']['value'] if row['target_price'] else 0.0, 'amount': 0.0, 'sure': row['qty']['confidence'] != 'low'}
                 for row in parse_request_lines(body) if row['qty']['confidence'] != 'low']
    return {'number': _number_in(text), 'total': max(totals, default=0.0), 'lines': lines}


def similarity(text, name, code=''):
    """0..1: seberapa yakin uraian PO ini barang yang dimaksud. Nomor model yang berbeda tidak pernah dianggap sama."""
    if code and len(compact(code)) >= 3 and compact(code) in compact(text):
        return 1.0
    left, right = set(plain_text(text).split()), set(plain_text(name).split())
    if not left or not right:
        return 0.0
    models = [{t for t in side if any(c.isdigit() for c in t) and any(c.isalpha() for c in t)} for side in (left, right)]
    if all(models) and not models[0] & models[1]:
        return 0.0
    return len(left & right) / min(len(left), len(right))
