"""Bentuk tampilan angka. Dipakai layar, PDF, XLSX, dan CSV supaya semuanya sama."""
from datetime import date

from .metrics import M
from .numbers import D, group, percent, rupiah, short_money
from .periods import show_date

STATE_TEXT = {'na': 'Data tidak tersedia', 'unsupported': 'Belum didukung', 'restricted': 'Perlu hak lihat biaya', 'estimate': 'Estimasi'}
EMPTY = '–'


def show(key, value, short=False):
    """Nilai metrik (teks desimal, Decimal, atau None) → teks tampilan."""
    if value is None:
        return EMPTY
    unit, value = M[key].unit, D(value)
    if unit == 'money':
        return short_money(value) if short else rupiah(value)
    if unit == 'percent':
        return percent(value)
    return group(value) if unit == 'count' else group(value, 2)


def show_metric(key, metric, short=False):
    if not metric:
        return STATE_TEXT['na']
    if metric['state'] in ('na', 'unsupported', 'restricted'):
        return STATE_TEXT[metric['state']]
    return show(key, metric['value'], short)


def day(value):
    return show_date(date.fromisoformat(value)) if value else EMPTY


def change(key, now, before):
    """→ (arah -1/0/1, teks) atau None. Persentase dibandingkan dalam poin."""
    if now is None or before is None:
        return None
    now, before = D(now), D(before)
    step = now - before
    direction = (step > 0) - (step < 0)
    if M[key].unit == 'percent':
        return direction, f'{group(abs(step) * 100, 1)} poin'
    if not before:
        return None
    return direction, percent(abs(step) / abs(before))
