"""Hitungan jam yang tidak menyentuh basis data, supaya mudah diperiksa sendiri.

Tarif lembur pemerintah di sini mengikuti PP 35/2021 pasal 31 menurut ulasan yang beredar luas. Minta konsultan memeriksanya sebelum dipakai
menggaji sungguhan."""
from datetime import timedelta

INF = float('inf')
# (mulai jam ke-, sampai jam ke-, pengali)
GOVERNMENT_WORKDAY = ((0, 1, 1.5), (1, INF, 2.0))
GOVERNMENT_REST_5 = ((0, 8, 2.0), (8, 9, 3.0), (9, INF, 4.0))
GOVERNMENT_REST_6 = ((0, 7, 2.0), (7, 8, 3.0), (8, INF, 4.0))
GOVERNMENT_REST_6_SHORT = ((0, 5, 2.0), (5, 6, 3.0), (6, INF, 4.0))


def government_tiers(kind, days_per_week=5, shortest_day=False):
    if kind == 'workday':
        return GOVERNMENT_WORKDAY
    if days_per_week < 6:
        return GOVERNMENT_REST_5
    return GOVERNMENT_REST_6_SHORT if kind == 'holiday' and shortest_day else GOVERNMENT_REST_6


def tiers_from_starts(starts):
    """[(mulai, pengali)] menjadi [(mulai, sampai, pengali)]; jam sebelum tingkat pertama tidak dibayar."""
    starts = sorted(starts)
    return tuple((start, starts[i + 1][0] if i + 1 < len(starts) else INF, rate) for i, (start, rate) in enumerate(starts))


def weighted_hours(hours, tiers, offset=0.0):
    """Jam lembur setelah dikali tarif bertingkatnya. `offset`: jam lembur hari itu yang sudah dihitung lebih dulu."""
    return sum(max(min(offset + hours, stop) - max(offset, start), 0.0) * rate for start, stop, rate in tiers)


def round_down(hours, minutes):
    if not minutes:
        return round(hours, 4)
    return int((hours * 60 + 1e-6) // minutes) * minutes / 60.0


def union(intervals):
    """Gabungkan rentang waktu yang bersambung. Absensi satu hari bisa tercatat dalam beberapa potong."""
    merged = []
    for start, stop in sorted(intervals):
        if merged and start <= merged[-1][1] + timedelta(seconds=1):
            merged[-1][1] = max(merged[-1][1], stop)
        else:
            merged.append([start, stop])
    return [tuple(i) for i in merged]


def overlap_hours(intervals, start, stop):
    return sum(max((min(b, stop) - max(a, start)).total_seconds(), 0.0) for a, b in intervals) / 3600.0


def clock(value):
    """8.5 → '08.30'"""
    total = round((value or 0.0) * 60)
    return '%02d.%02d' % (total // 60 % 24, total % 60)
