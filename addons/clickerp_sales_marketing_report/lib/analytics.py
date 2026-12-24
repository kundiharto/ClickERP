"""Hitungan murni untuk umur piutang, cohort, siklus beli, dan konsentrasi. Tanpa ORM."""
from datetime import timedelta

from .numbers import D, ZERO, ratio, total

BUCKETS = [('current', 'Belum jatuh tempo'), ('d1_30', '1–30 hari'), ('d31_60', '31–60 hari'), ('d61_90', '61–90 hari'), ('d90_plus', 'Di atas 90 hari')]
COHORT_DAYS = (30, 60, 90)


def bucket(due, cutoff):
    late = (cutoff - due).days
    return 'current' if late <= 0 else 'd1_30' if late <= 30 else 'd31_60' if late <= 60 else 'd61_90' if late <= 90 else 'd90_plus'


def cohort(items, today, days):
    """items: [(tanggal SQ, tanggal SO | None)]. SQ yang belum berumur `days` hari belum matang dan tidak dihitung,
    juga bila sudah menjadi SO; kalau ikut dihitung, konversinya tampak lebih tinggi dari sebenarnya."""
    mature = [(sq, so) for sq, so in items if sq + timedelta(days=days) <= today]
    won = sum(1 for sq, so in mature if so and (so - sq).days <= days)
    return {'won': won, 'mature': len(mature), 'immature': len(items) - len(mature), 'rate': ratio(won, len(mature))}


def median(values):
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    return D(ordered[middle]) if len(ordered) % 2 else (D(ordered[middle - 1]) + D(ordered[middle])) / 2


def cycle(dates, today, factor):
    """Siklus beli dari tanggal pembelian yang berbeda. Perlu minimal 3 tanggal (2 jarak)."""
    days = sorted(set(dates))
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    idle = (today - days[-1]).days if days else None
    if len(gaps) < 2:
        return {'median': None, 'idle': idle, 'risk': None}
    middle = median(gaps)
    level = ratio(idle, middle)
    return {'median': middle, 'idle': idle, 'risk': 'high' if level > factor * 2 else 'watch' if level > factor else 'ok'}


def top_share(amounts, count):
    """Porsi `count` nilai terbesar terhadap jumlahnya. Tidak tersedia bila jumlahnya tidak positif."""
    whole = total(amounts)
    return ratio(total(sorted(amounts, reverse=True)[:count]), whole) if whole > 0 else None


def growth(now, before):
    return ratio(D(now) - D(before), abs(D(before))) if before else None


__all__ = ['BUCKETS', 'COHORT_DAYS', 'ZERO', 'bucket', 'cohort', 'cycle', 'growth', 'median', 'top_share']
