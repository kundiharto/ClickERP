from math import asin, cos, radians, sin, sqrt


def distance(lat_a, lon_a, lat_b, lon_b):
    """Jarak dua titik dalam meter."""
    a, b, c, d = map(radians, (lat_a, lon_a, lat_b, lon_b))
    return 2 * 6371000 * asin(sqrt(sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2))
