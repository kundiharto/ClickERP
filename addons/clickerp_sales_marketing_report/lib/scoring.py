"""Pencapaian target dan skor berbobot.

Aturan:
- Pencapaian = aktual ÷ target. Untuk metrik yang makin kecil makin baik: 100% bila aktual ≤ target, selebihnya target ÷ aktual.
- Pencapaian dibatasi 0 sampai batas kebijakan (bawaan 120%), supaya satu metrik tidak menutupi yang lain.
- Target nol: metrik makin besar makin baik tidak bisa dinilai; metrik makin kecil makin baik bernilai 100% hanya bila aktualnya nol.
- Aktual nol tetap dinilai 0% karena datanya ada. Metrik tanpa data, tidak didukung, atau sampelnya kurang tidak dinilai dan tidak dianggap nol.
- Bobot metrik yang tidak dinilai dibagikan ke yang lain, asalkan bobot yang dinilai mencapai batas minimum (bawaan 60%). Di bawah itu skor ditahan."""
from .numbers import D, ZERO, ratio

UNSCORED = {'zero_target': 'Targetnya nol', 'missing': 'Data tidak tersedia', 'sample': 'Sampel belum cukup'}


def attainment(actual, target, higher=True, cap=D('1.2')):
    """→ rasio 0..cap, atau None bila target nol tidak bisa dinilai."""
    actual, target = D(actual), D(target)
    if higher:
        return None if target <= 0 else min(max(ratio(actual, target), ZERO), cap)
    if actual <= target:
        return D(1)
    return ratio(target, actual) if target > 0 else ZERO


def weighted(lines, min_coverage=D('0.6')):
    """lines: [{'key', 'weight' (persen), 'attainment' | None}] → {'score', 'coverage', 'status'}; skor 1 = 100%."""
    active = [line for line in lines if D(line['weight']) > 0]
    everything = sum((D(line['weight']) for line in active), ZERO)
    valid = [line for line in active if line['attainment'] is not None]
    used = sum((D(line['weight']) for line in valid), ZERO)
    if not everything:
        return {'score': None, 'coverage': None, 'status': 'no_target'}
    coverage = ratio(used, everything)
    if coverage < min_coverage or not used:
        return {'score': None, 'coverage': coverage, 'status': 'withheld'}
    score = ratio(sum((D(line['weight']) * D(line['attainment']) for line in valid), ZERO), used)
    return {'score': score, 'coverage': coverage, 'status': 'ok' if coverage == 1 else 'partial'}
