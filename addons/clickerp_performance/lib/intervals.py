"""Hitungan rentang waktu [mulai, selesai) dalam UTC. Murni Python; tidak ada perulangan per menit."""


def merge(intervals):
    """Gabungkan rentang yang tumpang tindih atau bersambung. Rentang kosong dibuang."""
    out = []
    for start, end in sorted((s, e) for s, e in intervals if s < e):
        if out and start <= out[-1][1]:
            if end > out[-1][1]:
                out[-1] = (out[-1][0], end)
        else:
            out.append((start, end))
    return out


def intersect(left, right):
    a, b, out, i, j = merge(left), merge(right), [], 0, 0
    while i < len(a) and j < len(b):
        start, end = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if start < end:
            out.append((start, end))
        if a[i][1] <= b[j][1]:
            i += 1
        else:
            j += 1
    return out


def subtract(left, right):
    out, cuts = [], merge(right)
    for start, end in merge(left):
        for cut_start, cut_end in cuts:
            if cut_end <= start:
                continue
            if cut_start >= end:
                break
            if cut_start > start:
                out.append((start, cut_start))
            start = max(start, cut_end)
            if start >= end:
                break
        if start < end:
            out.append((start, end))
    return out


def seconds(intervals):
    return int(round(sum((end - start).total_seconds() for start, end in merge(intervals))))
