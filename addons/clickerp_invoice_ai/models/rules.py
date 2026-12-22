"""Pembaca kepala tagihan dari teks PDF, tanpa AI. Hanya mengembalikan yang benar-benar tertulis; baris barang tidak ditebak."""
import re
from datetime import date

from odoo.addons.clickerp_smartfill.lib.identifiers import digits

MONTHS = {m: i for i, names in enumerate((
    ('jan', 'januari', 'january'), ('feb', 'februari', 'february'), ('mar', 'maret', 'march'), ('apr', 'april'), ('mei', 'may'),
    ('jun', 'juni', 'june'), ('jul', 'juli', 'july'), ('agu', 'agt', 'agustus', 'aug', 'august'), ('sep', 'sept', 'september'),
    ('okt', 'oktober', 'oct', 'october'), ('nov', 'november'), ('des', 'desember', 'dec', 'december')), 1) for m in names}
DATE = r'(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})'
AMOUNT = r'(?:rp\.?|idr|usd|\$)?\s*(\d[\d.,]*)\s*$'
TOTALS = (r'(?:grand\s+total|total\s+(?:tagihan|bayar|pembayaran|akhir|invoice|faktur)|jumlah\s+(?:tagihan|yang\s+harus\s+dibayar)|amount\s+due)', r'total')
COMPANY = re.compile(r'^(?:PT|CV|UD|PD|Firma|Koperasi|Yayasan)\b\.?\s+\S.*', re.I)
RECIPIENT = re.compile(r'^\s*(?:kepada|bill\s+to|ditagihkan|pembeli|customer|pelanggan)\b', re.I)


def parse_amount(text):
    """'1.110.000,00' → 1110000.0 ; '1,110,000.00' → 1110000.0 ; '110.000' → 110000.0."""
    s = text.strip('.,')
    m = re.fullmatch(r'(.*)[.,](\d{1,2})', s)
    whole, cents = (m.group(1), m.group(2)) if m else (s, '0')
    return float('%s.%s' % (digits(whole) or '0', cents))


def parse_date(text):
    """Tanggal Indonesia (hari dahulu) → 'YYYY-MM-DD', atau None bila tidak sah."""
    try:
        if re.fullmatch(r'\d{4}-\d{1,2}-\d{1,2}', text):
            y, m, d = map(int, text.split('-'))
        elif re.search(r'[A-Za-z]', text):
            d, name, y = text.split()
            d, m, y = int(d), MONTHS[name.lower()], int(y)
        else:
            d, m, y = map(int, re.split(r'[/.-]', text))
        return date(y, m, d).isoformat()
    except (ValueError, KeyError):
        return None


def _first(pattern, text):
    m = re.search(pattern, text, re.I | re.M)
    return m.group(1) if m else None


def parse_bill_text(text, own_tax_id=None, own_name=None):
    """Kunci hasil sama dengan alat AI `extract_bill` (tanpa `lines`)."""
    text = text or ''
    out = {}
    own = digits(own_tax_id)
    for m in re.finditer(r'NPWP[^\d\n]*(\d[\d. -]{13,28})', text, re.I):
        number = digits(m.group(1))
        if len(number) in (15, 16, 22) and number != own:
            out['vendor_tax_id'] = number
            break
    number = _first(r'^\s*(?:no(?:mor)?\.?\s*(?:invoice|faktur|tagihan|inv)?|(?:invoice|faktur|tagihan)\s*(?:no(?:mor)?\.?|number|#))(?!\s*pajak)\s*[:#]\s*(\S*\d\S*)', text)
    if number:
        out['invoice_number'] = number
    due = _first(r'(?:jatuh\s+tempo|due\s+date)[^\d\n]*' + DATE, text)
    issued = _first(r'^(?!.*(?:jatuh\s+tempo|due))\s*(?:tanggal|tgl\.?|date|invoice\s+date)[^\d\n]*' + DATE, text)
    for key, raw in (('invoice_date', issued), ('due_date', due)):
        value = raw and parse_date(raw)
        if value:
            out[key] = value
    for label in TOTALS:
        amounts = re.findall(r'^\s*' + label + r'\b[^\d\n]*?' + AMOUNT, text, re.I | re.M)
        if amounts:
            out['total'] = parse_amount(amounts[-1])
            break
    if out and re.search(r'\bRp\b|\bIDR\b', text, re.I):
        out['currency'] = 'IDR'
    elif out and re.search(r'\bUSD\b', text):
        out['currency'] = 'USD'
    for line in text.splitlines():
        if RECIPIENT.match(line):
            break
        if COMPANY.match(line.strip()) and line.strip().lower() != (own_name or '').strip().lower():
            out['vendor_name'] = line.strip()[:200]
            break
    return out
