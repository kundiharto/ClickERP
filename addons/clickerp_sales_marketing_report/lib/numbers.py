"""Angka laporan. Semua hitungan memakai Decimal; `None` berarti tidak tersedia dan tidak pernah disamakan dengan nol.

Pembulatan: ROUND_HALF_UP, hanya di hasil akhir. Rupiah 2 desimal saat disimpan (0 desimal saat ditampilkan), rasio 6 desimal
(0,1% saat ditampilkan). Pembilang dan penyebut tidak dibulatkan lebih dulu."""
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
CENT = Decimal('0.01')
RATIO = Decimal('0.000001')


def D(value):
    """Teks, bilangan bulat, atau float (lewat teksnya) menjadi Decimal."""
    if value is None:
        return ZERO
    return value if isinstance(value, Decimal) else Decimal(str(value))


def total(values):
    return sum(values, ZERO)


def money(value):
    return None if value is None else D(value).quantize(CENT, ROUND_HALF_UP)


def ratio(part, whole):
    """Pembilang ÷ penyebut. Penyebut nol → tidak tersedia."""
    return None if not whole else (D(part) / D(whole)).quantize(RATIO, ROUND_HALF_UP)


def group(value, digits=0):
    """1234567.8 → 1.234.568 (gaya Indonesia)."""
    value = D(value).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    text = f'{abs(value):,.{digits}f}'.translate(str.maketrans(',.', '.,'))
    return f'-{text}' if value < 0 else text


def rupiah(value, symbol='Rp'):
    text = group(value)
    return f'-{symbol} {text[1:]}' if text.startswith('-') else f'{symbol} {text}'


def short_money(value, symbol='Rp'):
    value = D(value)
    for size, unit in ((10**12, 'T'), (10**9, 'M'), (10**6, 'jt')):
        if abs(value) >= size:
            text = group(value / size, 1).removesuffix(',0')
            return f'-{symbol} {text[1:]} {unit}' if text.startswith('-') else f'{symbol} {text} {unit}'
    return rupiah(value, symbol)


def percent(value, digits=1):
    """0.1234 → 12,3%"""
    return f'{group(D(value) * 100, digits)}%'


def plain(value):
    """Decimal → teks tanpa nol di ujung, untuk disimpan sebagai JSON."""
    if value is None:
        return None
    text = format(D(value), 'f')
    return text.rstrip('0').rstrip('.') if '.' in text else text
