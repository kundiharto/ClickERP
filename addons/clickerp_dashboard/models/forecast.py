"""Perkiraan bulan-bulan berikutnya dari angka bulanan yang sudah terjadi. Murni hitungan: tanpa basis data, tanpa AI."""
from statistics import median, stdev

MIN_MONTHS = 4      # di bawah ini kecenderungannya belum bisa dibaca
DAMPING = 0.85      # kenaikan makin jauh makin ditahan, supaya garisnya tidak melesat
SPREAD = 1.28       # kira-kira 8 dari 10 kejadian, bila naik-turunnya tetap seperti sekarang


def project(values, months):
    """→ [(perkiraan, batas bawah, batas atas)] untuk `months` bulan sesudah `values`; [] bila datanya kurang.

    Kemiringan = median semua kemiringan antar-bulan (Theil-Sen), sehingga satu bulan yang luar biasa tidak membelokkan garis.
    Rentang = sebaran nyata di sekitar garis itu, melebar menurut jaraknya."""
    n = len(values)
    if n < MIN_MONTHS or not any(values):
        return []
    slope = median((values[j] - values[i]) / (j - i) for i in range(n) for j in range(i + 1, n))
    base = median(v - slope * i for i, v in enumerate(values))
    noise = stdev(v - (base + slope * i) for i, v in enumerate(values))
    level, out = base + slope * (n - 1), []
    for step in range(1, months + 1):
        level += slope * DAMPING ** step
        reach = SPREAD * noise * (1 + (step - 1) / n) ** .5
        out.append((max(level, 0.0), max(level - reach, 0.0), max(level + reach, 0.0)))
    return out
