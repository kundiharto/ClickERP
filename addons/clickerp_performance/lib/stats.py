"""Statistik deterministik."""


def percentile(values, p):
    """R-7 (interpolasi linear), sama dengan PERCENTILE_CONT. None bila kosong."""
    if not 0 <= p <= 1:
        raise ValueError('p harus 0..1')
    data = sorted(v for v in values if v is not None)
    if not data:
        return None
    position = (len(data) - 1) * p
    low = int(position)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (position - low)


def summary(values, minimum=5):
    """Median dan P90; None bila sampelnya di bawah batas."""
    data = [v for v in values if v is not None]
    if not data or len(data) < minimum:
        return {'count': len(data), 'median': None, 'p90': None, 'sufficient': False}
    return {'count': len(data), 'median': int(round(percentile(data, .5))), 'p90': int(round(percentile(data, .9))), 'sufficient': True}
