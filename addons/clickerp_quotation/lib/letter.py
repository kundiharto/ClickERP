"""Label di surat penawaran, dalam dua bahasa."""
import re
from decimal import ROUND_HALF_UP, Decimal

from babel.dates import format_date

from .terbilang import terbilang

try:
    from num2words import num2words
except ImportError:
    num2words = None

WORDS = {
    'id': {'quote': 'Penawaran Harga', 'order': 'Pesanan Penjualan', 'proforma': 'Faktur Proforma', 'address': 'Alamat penagihan:', 'quote_date': 'Tanggal Penawaran',
           'order_date': 'Tanggal Pesanan', 'quote_number': 'No. Penawaran', 'order_number': 'No. Pesanan', 'valid_until': 'Berlaku Sampai', 'reference': 'Referensi Anda',
           'salesperson': 'Sales', 'phone': 'Telepon', 'code': 'Kode', 'description': 'Uraian', 'stock': 'Status Stok', 'qty': 'Jumlah', 'warranty': 'Garansi',
           'price': 'Harga Satuan', 'discount': 'Diskon %', 'taxes': 'Pajak', 'amount': 'Jumlah Harga', 'words': 'Terbilang:', 'note': 'Keterangan',
           'untaxed': 'Total Sebelum Pajak', 'total': 'Total', 'remarks': 'Catatan', 'payment': 'Pembayaran', 'down_payment': 'Uang Muka', 'bank': 'Informasi Rekening',
           'conditions': 'Syarat dan Ketentuan', 'signature': 'Tanda Tangan', 'page': 'Halaman'},
    'en': {'quote': 'Sales Quotation', 'order': 'Sales Order', 'proforma': 'Pro Forma Invoice', 'address': 'Invoice address:', 'quote_date': 'Quote Date',
           'order_date': 'Order Date', 'quote_number': 'Quote No.', 'order_number': 'Order No.', 'valid_until': 'Valid Until', 'reference': 'Your Reference',
           'salesperson': 'Salesperson', 'phone': 'Phone', 'code': 'Item', 'description': 'Description', 'stock': 'Stock Status', 'qty': 'Qty', 'warranty': 'WTY',
           'price': 'Unit Price', 'discount': 'Disc.%', 'taxes': 'Taxes', 'amount': 'Amount', 'words': 'In Words:', 'note': 'Description',
           'untaxed': 'Total Without Taxes', 'total': 'Total', 'remarks': 'Remarks', 'payment': 'Payment', 'down_payment': 'Down Payment', 'bank': 'Bank Information',
           'conditions': 'General Conditions', 'signature': 'Signature', 'page': 'Page'},
}
LOCALE = {'id': 'id_ID', 'en': 'en_US'}


# Bahasanya ditentukan di sini, bukan lewat bahasa yang aktif di server: surat berbahasa Inggris tetap boleh dicetak saat bahasa Inggris belum diaktifkan.
def letter_date(value, lang):
    return format_date(value, 'dd MMM y', locale=LOCALE[lang]) if value else ''


def amount_in_words(amount, lang, unit):
    """“dua juta rupiah” atau “two million rupiah”. Kosong bila pustakanya tidak ada; kotaknya lalu tidak dicetak."""
    if lang == 'id':
        return terbilang(amount, unit)
    if num2words is None:
        return ''
    value = Decimal(str(amount)).quantize(Decimal('0.01'), ROUND_HALF_UP)
    whole = int(value)
    cents = abs(int((value - whole) * 100))
    return f'{num2words(whole, lang="en")} {unit}' + (f' and {cents:02d}/100' if cents else '')


UNITS = {'hari kerja': 'working day', 'hari': 'day', 'minggu': 'week', 'bulan': 'month', 'bln': 'month', 'tahun': 'year', 'thn': 'year'}
_DURATION = re.compile(r'(\d+)\s*(%s)\b' % '|'.join(UNITS), re.I)
# Hanya bentuk yang ditulis sistem, atau diketik sales dengan pola yang sama. Kalimat lain dibiarkan apa adanya.
_KNOWN = re.compile(r'(?:Ready(?: [\d.,]*\d)?)?(?:, sisanya )?(?:Indent ?)?(?:\d+ ?(?:-|–) ?)?(?:%s)?' % _DURATION.pattern, re.I)


def in_english(text):
    """“Ready 2, sisanya Indent 45 hari” dan “12 bln” menjadi bahasa Inggris, untuk dicetak saja."""
    text = (text or '').strip()
    if not _KNOWN.fullmatch(text):
        return text
    return _DURATION.sub(lambda m: f'{m[1]} {UNITS[m[2].lower()]}{"" if m[1] == "1" else "s"}', text).replace(', sisanya ', ', balance ')
