"""Statistik murni Python (tanpa numpy/ORM) agar mudah diuji. Semua fungsi deterministik."""
import math
from statistics import median


def mad(values):
    """Median absolute deviation."""
    if not values:
        return 0.0
    m = median(values)
    return median(abs(v - m) for v in values)


def robust_z(value, history):
    """Skor-z kokoh (berbasis median/MAD). None bila riwayat terlalu sedikit atau tanpa variasi bermakna."""
    if len(history) < 5:
        return None
    m = median(history)
    d = mad(history)
    if d == 0:
        # tanpa variasi: gunakan selisih relatif agar nilai yang sama persis tidak dianggap anomali
        if m == 0:
            return None
        return 0.0 if value == m else (value - m) / abs(m) * 10.0
    return 0.6745 * (value - m) / d


def linear_fit(ys):
    """Regresi linear terkecil kuadrat terhadap indeks 0..n-1 → (kemiringan, intersep)."""
    n = len(ys)
    if n == 0:
        return 0.0, 0.0
    if n == 1:
        return 0.0, float(ys[0])
    xs = range(n)
    mx, my = (n - 1) / 2.0, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx else 0.0
    return slope, my - slope * mx


def seasonal_indices(ys, period):
    """Indeks musiman multiplikatif per posisi dalam siklus; None bila data < 2 siklus."""
    n = len(ys)
    if period < 2 or n < 2 * period:
        return None
    slope, intercept = linear_fit(ys)
    ratios = {i: [] for i in range(period)}
    for i, y in enumerate(ys):
        trend = intercept + slope * i
        if trend > 0:
            ratios[i % period].append(y / trend)
    idx = [(sum(r) / len(r)) if r else 1.0 for r in (ratios[i] for i in range(period))]
    mean = sum(idx) / period or 1.0
    return [x / mean for x in idx]


def forecast(ys, periods, season=None):
    """Prakiraan tren linear (+ musiman bila data cukup). Mengembalikan daftar nilai (tidak negatif) dan metadata."""
    ys = [float(y) for y in ys]
    n = len(ys)
    if n == 0:
        return [0.0] * periods, {'method': 'kosong', 'n': 0, 'seasonal': False, 'error': None}
    if n < 3:
        return [ys[-1]] * periods, {'method': 'nilai_terakhir', 'n': n, 'seasonal': False, 'error': None}
    slope, intercept = linear_fit(ys)
    idx = seasonal_indices(ys, season) if season else None
    out = []
    for h in range(periods):
        i = n + h
        v = intercept + slope * i
        if idx:
            v *= idx[i % season]
        out.append(max(v, 0.0))
    # galat dalam-sampel (MAPE sederhana) sebagai indikator keyakinan
    fit = []
    for i, y in enumerate(ys):
        v = intercept + slope * i
        if idx:
            v *= idx[i % season]
        fit.append(v)
    errs = [abs(f - y) / abs(y) for f, y in zip(fit, ys) if y]
    return out, {'method': 'tren+musiman' if idx else 'tren_linear', 'n': n, 'seasonal': bool(idx),
                 'error': round(sum(errs) / len(errs), 3) if errs else None, 'slope': round(slope, 4)}


def ewma(ys, alpha=0.3):
    """Rata-rata bergerak eksponensial; berguna untuk laju harian yang berfluktuasi."""
    if not ys:
        return 0.0
    s = float(ys[0])
    for y in ys[1:]:
        s = alpha * y + (1 - alpha) * s
    return s


def days_of_cover(on_hand, daily_rate):
    if daily_rate <= 0:
        return math.inf
    return max(on_hand, 0.0) / daily_rate
