"""Angka menjadi kata dalam Bahasa Indonesia."""
from decimal import ROUND_HALF_UP, Decimal

SATUAN = ('', 'satu', 'dua', 'tiga', 'empat', 'lima', 'enam', 'tujuh', 'delapan', 'sembilan', 'sepuluh', 'sebelas')
SKALA = ((10 ** 12, 'triliun'), (10 ** 9, 'miliar'), (10 ** 6, 'juta'), (1000, 'ribu'))


def _kata(n):
    if n < 12:
        return SATUAN[n]
    if n < 20:
        return f'{SATUAN[n - 10]} belas'
    if n < 100:
        return f'{SATUAN[n // 10]} puluh {_kata(n % 10)}'.strip()
    if n < 200:
        return f'seratus {_kata(n - 100)}'.strip()
    if n < 1000:
        return f'{SATUAN[n // 100]} ratus {_kata(n % 100)}'.strip()
    if n < 2000:
        return f'seribu {_kata(n - 1000)}'.strip()
    for nilai, nama in SKALA:
        if n >= nilai:
            return f'{_kata(n // nilai)} {nama} {_kata(n % nilai)}'.strip()


def terbilang(amount, unit='rupiah', subunit='sen'):
    value = Decimal(str(amount)).quantize(Decimal('0.01'), ROUND_HALF_UP)
    sign, value = ('minus ' if value < 0 else ''), abs(value)
    whole = int(value)
    cents = int((value - whole) * 100)
    text = f"{sign}{_kata(whole) or 'nol'} {unit}"
    return f'{text} {_kata(cents)} {subunit}' if cents else text
