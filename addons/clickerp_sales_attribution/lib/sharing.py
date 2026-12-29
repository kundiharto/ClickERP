"""Hitungan murni: dari kontribusi menjadi persen per orang."""
from collections import defaultdict


def held(changes, start, end, current):
    """{orang: bagian waktu ia memegangnya}. changes: [(waktu, sebelumnya, sesudahnya)], menurut waktu."""
    if not changes or end <= start:
        return {current: 1.0} if current else {}
    out, owner, since = defaultdict(float), changes[0][1] or changes[0][2], start
    for at, _before, after in changes:
        at = min(max(at, start), end)
        out[owner] += (at - since).total_seconds()
        owner, since = after, at
    out[owner] += (end - since).total_seconds()
    whole = sum(seconds for who, seconds in out.items() if who)
    return {who: seconds / whole for who, seconds in out.items() if who and seconds} if whole else ({current: 1.0} if current else {})


def percents(rows, closer, spread=False, least=0):
    """rows: [(orang, bobot, bagian 0..1)] → {orang: persen bulat}, jumlahnya selalu 100.

    Bobot yang tidak ada buktinya menjadi milik penutup, atau disebar sebanding bila `spread`. Bagian yang terlalu kecil ikut ke penutup."""
    out = defaultdict(float)
    for who, weight, part in rows:
        out[who] += weight * part
    out = {who: value for who, value in out.items() if value > 0}
    rest = 100 - sum(out.values())
    if rest < -1e-6:
        out, rest = {who: value * 100 / (100 - rest) for who, value in out.items()}, 0
    if rest > 0:
        if spread and out:
            whole = sum(out.values())
            out = {who: value * 100 / whole for who, value in out.items()}
        else:
            out[closer] = out.get(closer, 0) + rest
    small = {who for who, value in out.items() if who != closer and round(value) < max(least, 1)}
    kept = {who: round(value) for who, value in out.items() if who not in small and who != closer}
    left = 100 - sum(kept.values())
    if left > 0:
        kept[closer] = left
    elif left < 0:
        kept[max(kept, key=lambda who: (kept[who], who))] += left
    return kept


def blend(parts):
    """Satu faktur dari beberapa pesanan. parts: [(nilai, {orang: persen})] → {orang: persen dua desimal}, jumlahnya 100."""
    whole = sum(abs(value) for value, _shares in parts)
    out = defaultdict(float)
    for value, shares in parts:
        for who, percent in shares.items():
            out[who] += percent * (abs(value) / whole if whole else 1 / len(parts))
    out = {who: round(value, 2) for who, value in out.items() if round(value, 2) > 0}
    if out:
        top = max(out, key=lambda who: (out[who], who))
        out[top] = round(out[top] + 100 - sum(out.values()), 2)
    return out
