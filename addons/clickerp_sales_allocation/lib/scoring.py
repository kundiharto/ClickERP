"""Hitungan murni: perataan sampel kecil, nilai gabungan, keyakinan, dan kurva kapasitas. Tanpa database, jadi mudah diuji dan dijelaskan."""


def smooth(good, count, prior, strength):
    """(berhasil + k × pembanding) ÷ (jumlah + k). Tujuh dari sepuluh tidak langsung dianggap lebih baik daripada 90 dari 200."""
    whole = count + strength
    return (good + strength * prior) / whole if whole else None


def relative(rate, expected, par):
    """Sama dengan pembandingnya bernilai `par`; di atasnya naik sebanding, paling tinggi 100."""
    if rate is None or not expected:
        return None
    return max(0.0, min(100.0, par * rate / expected))


def blend(short, long, share, enough):
    """Gabungan 30 dan 90 hari. Bila 30 harinya belum punya cukup data, 90 hari yang dipakai seluruhnya."""
    if short is None or not enough:
        return long if long is not None else short
    if long is None:
        return short
    return share * short + (1 - share) * long


def total(parts, minimum):
    """parts: [(bobot, nilai | None)] → (nilai | None, cakupan 0..1). Bagian tanpa data tidak dianggap nol; bobotnya dibagikan ke yang lain."""
    everything = sum(weight for weight, _points in parts if weight > 0)
    used = [(weight, points) for weight, points in parts if weight > 0 and points is not None]
    weight = sum(w for w, _p in used)
    coverage = weight / everything if everything else 0.0
    if not weight or coverage < minimum:
        return None, coverage
    return sum(w * p for w, p in used) / weight, coverage


def confidence(coverage, sample, minimum):
    if coverage >= 0.8 and sample >= 3 * minimum:
        return 'high'
    return 'medium' if coverage >= 0.6 and sample >= minimum else 'low'


def on_curve(points, value):
    """Garis lurus di antara titik-titik kurva. points: [(pemakaian, faktor)]."""
    points = sorted(points)
    if not points:
        return 1.0
    if value <= points[0][0]:
        return points[0][1]
    for (left, high), (right, low) in zip(points, points[1:]):
        if value <= right:
            return high + (low - high) * (value - left) / (right - left) if right > left else low
    return points[-1][1]


def middle(values):
    values = sorted(values)
    if not values:
        return 0.0
    half = len(values) // 2
    return values[half] if len(values) % 2 else (values[half - 1] + values[half]) / 2
