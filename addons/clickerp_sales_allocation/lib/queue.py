"""Antrean berjatah: tiap giliran semua calon mendapat jatah sebesar bagiannya, dan yang jatahnya paling banyak dipilih lalu membayar satu.

Tanpa acakan, jadi hasilnya bisa diulang. Dalam jumlah kecil pun pembagiannya mengikuti bagian masing-masing."""
import hashlib


def shares(weights, least=0.0, most=1.0):
    """{orang: bobot} → {orang: bagian}, jumlahnya 1. Setiap yang berhak mendapat paling sedikit `least` dan paling banyak `most`."""
    weights = {who: weight for who, weight in weights.items() if weight > 0}
    total = sum(weights.values())
    if not total:
        return {}
    count = len(weights)
    least, most = min(least, 1 / count), max(most, 1 / count)
    out, fixed = {}, {}
    free = dict(weights)
    while free:
        room, whole = 1 - sum(fixed.values()), sum(free.values())
        out = {who: room * weight / whole for who, weight in free.items()}
        low, high = {w for w, s in out.items() if s < least - 1e-12}, {w for w, s in out.items() if s > most + 1e-12}
        if not low and not high:
            break
        # Kekurangan didahulukan bila lebih besar daripada kelebihannya, supaya jumlahnya tetap 1
        lack, over = sum(least - out[w] for w in low), sum(out[w] - most for w in high)
        for who in (low if lack >= over else high):
            fixed[who] = least if lack >= over else most
            del free[who]
    return {**fixed, **({who: out[who] for who in free} if free else {})}


def choose(credits, portion, last, seed, cost=1.0):
    """→ (terpilih, jatah baru). credits: {orang: jatah}, portion: {orang: bagian}, last: {orang: giliran terakhirnya}.

    Jatah yang sama besar dimenangkan yang paling lama tidak terpilih, lalu urutan tetap dari `seed`; bukan urutan nomor di database."""
    after = {who: credits.get(who, 0.0) + cost * share for who, share in portion.items()}
    if not after:
        return None, {}

    def rank(who):
        return (-round(after[who], 9), last.get(who) or '', hashlib.sha256(f'{seed}:{who}'.encode()).hexdigest())
    winner = min(after, key=rank)
    after[winner] -= cost
    return winner, after


def push(score, average, power):
    """Seberapa jauh indeks di atas atau di bawah rata-rata menggeser bagiannya: paling kecil separuh, paling besar satu setengah kali."""
    if score is None or not average:
        return 1.0
    return max(0.5, min(1.5, (score / average) ** power))


def trusted(score, average, confidence):
    """Indeks yang belum meyakinkan ditarik ke rata-rata tim, ke atas maupun ke bawah."""
    if score is None or not average:
        return average or None
    pull = {'high': 0.0, 'medium': 0.25}.get(confidence, 0.5)
    return score + (average - score) * pull
