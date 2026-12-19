"""Perhitungan papan penyusutan (murni, tanpa ORM) agar mudah dites.
Metode: linear, degressive, degressive_then_linear. Prorata: none | constant_periods | daily_computation."""
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta


def month_end(d):
    nxt = d.replace(day=28) + timedelta(days=4)
    return nxt - timedelta(days=nxt.day)


def period_ends(first_day, count, months):
    """Tanggal akhir periode ke-1..count; periode pertama mulai di `first_day` (awal bulan), tiap periode `months` bulan."""
    start = first_day.replace(day=1)
    return [month_end(start + relativedelta(months=months * i - 1)) for i in range(1, count + 1)]


def compute_board(total, method, number, months, first_date, prorata='none', factor=0.3, rounding=2, prorata_date=None):
    """Kembalikan [(tanggal, jumlah)] yang jumlahnya persis `total`.

    total      : nilai yang dapat disusutkan (nilai aset − nilai sisa)
    number     : jumlah periode (durasi dalam satuan `months`)
    months     : bulan per periode (1 = bulanan, 12 = tahunan)
    first_date : tanggal perolehan/mulai (periode pertama dimulai di awal bulannya)
    """
    if total <= 0 or number <= 0 or method == 'no':
        return []
    r = lambda v: round(v, rounding)  # noqa: E731
    start = first_date.replace(day=1)
    n = number
    weights = [1.0] * n
    pdate = prorata_date or first_date
    if prorata == 'daily_computation':
        # periode pertama hanya dihitung dari tanggal prorata; sisa hari ditambahkan sebagai periode terakhir
        first_end = month_end(start + relativedelta(months=months - 1))
        first_len = (first_end - start).days + 1
        first_used = (first_end - pdate).days + 1
        frac = max(0.0, min(1.0, first_used / first_len))
        if frac < 1.0:
            weights = [frac] + [1.0] * (n - 1) + [1.0 - frac]
            n += 1
    ends = period_ends(first_date, n, months)
    amounts = []
    if method == 'linear':
        unit = total / sum(weights)
        amounts = [unit * w for w in weights]
    else:
        residual = total
        years = months / 12.0
        for i, w in enumerate(weights):
            remaining_periods = sum(weights[i:])
            linear = residual * w / remaining_periods if remaining_periods else residual
            degressive = residual * (1 - (1 - factor) ** (years * w))
            if i == len(weights) - 1:
                amt = residual
            elif method == 'degressive_then_linear':
                amt = max(degressive, linear)
            else:
                amt = degressive
            amt = min(amt, residual)
            amounts.append(amt)
            residual -= amt
    rounded = [r(a) for a in amounts]
    rounded[-1] = r(total - sum(rounded[:-1]))  # selisih pembulatan ke periode terakhir
    return [(d, a) for d, a in zip(ends, rounded) if abs(a) >= 10 ** -rounding / 2]
