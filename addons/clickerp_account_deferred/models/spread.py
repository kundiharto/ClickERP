"""Penyebaran jumlah per bulan untuk penangguhan. Murni (tanpa ORM) agar mudah dites."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta


def month_end(d):
    nxt = d.replace(day=28) + timedelta(days=4)
    return nxt - timedelta(days=nxt.day)


def month_weights(start, end, method):
    """[(akhir_bulan, bobot)] untuk setiap bulan yang disentuh periode [start, end].
    day: bobot = jumlah hari; month: bobot = fraksi bulan yang tercakup (bulan penuh = 1); full_months: setiap bulan = 1."""
    out, cur = [], start.replace(day=1)
    while cur <= end:
        last = month_end(cur)
        first_in, last_in = max(start, cur), min(end, last)
        days, dim = (last_in - first_in).days + 1, (last - cur).days + 1
        out.append((last, days if method == 'day' else (1.0 if method == 'full_months' else days / dim)))
        cur += relativedelta(months=1)
    return out


def spread(total, start, end, method='month', rounding=2):
    """[(akhir_bulan, jumlah)] yang jumlahnya persis `total`."""
    if end < start:
        raise ValueError('Tanggal akhir sebelum tanggal mulai.')
    w = month_weights(start, end, method)
    s = sum(x for _d, x in w)
    amounts = [round(total * x / s, rounding) for _d, x in w]
    amounts[-1] = round(total - sum(amounts[:-1]), rounding)
    return [(d, a) for (d, _x), a in zip(w, amounts)]


def remaining_after(total, start, end, method, cutoff, rounding=2):
    """Bagian `total` yang jatuh SETELAH tanggal `cutoff` (akhir bulan)."""
    return round(sum(a for d, a in spread(total, start, end, method, rounding) if d > cutoff), rounding)
