"""Rumus skor dan klasifikasi. None selalu berarti "tidak tersedia", tidak pernah nol."""

CLASSES = ('insufficient_sample', 'overload_risk', 'process_wait', 'coaching_needed', 'healthy')


def ratio(part, whole):
    return part / whole if whole else None


def speed(items):
    """items: [(memenuhi_target, porsi)] → 0..100"""
    total = sum(share for _met, share in items)
    return 100.0 * sum(share for met, share in items if met) / total if total > 0 else None


def throughput(output_seconds, capacity_seconds, target_rate):
    """→ (skor 0..100, angka mentah). Kapasitas atau target nol → tidak tersedia."""
    goal = (capacity_seconds or 0) * (target_rate or 0)
    if goal <= 0:
        return None, None
    raw = 100.0 * output_seconds / goal
    return min(raw, 100.0), raw


def quality_line(rate, direction, limit):
    """Arah 'lower': 0 → 100 dan `limit` ke atas → 0. Arah 'higher': `limit` ke atas → 100."""
    if rate is None or limit <= 0:
        return None
    if direction == 'lower':
        return 100.0 * (1 - min(rate / limit, 1.0))
    return 100.0 * min(rate / limit, 1.0)


def quality(lines):
    """lines: [{code, score, weight}] → (skor, kode yang datanya tidak ada)"""
    valid = [line for line in lines if line['score'] is not None and line['weight'] > 0]
    missing = [line['code'] for line in lines if line['score'] is None]
    total = sum(line['weight'] for line in valid)
    return (sum(line['score'] * line['weight'] for line in valid) / total if total else None), missing


def composite(components, weights, rule='withhold'):
    """→ (skor, bobot yang dipakai, komponen yang tidak tersedia). Bobot hanya dibagi ulang bila aturannya `renormalize`."""
    if round(sum(weights.values()), 4) != 100:
        raise ValueError('Jumlah bobot harus 100')
    missing = [name for name, weight in weights.items() if weight and components.get(name) is None]
    if missing and rule != 'renormalize':
        return None, dict(weights), missing
    used = {name: weight for name, weight in weights.items() if weight and components.get(name) is not None}
    total = sum(used.values())
    if not total:
        return None, dict(weights), missing
    used = {name: 100.0 * weight / total for name, weight in used.items()}
    return sum(components[name] * weight / 100.0 for name, weight in used.items()), used, missing


def pressure(load_seconds, capacity_seconds):
    """Indeks beban → (nilai, status). Kapasitas nol punya status sendiri."""
    if not capacity_seconds:
        return None, 'no_capacity' if load_seconds else 'idle'
    return load_seconds / capacity_seconds, 'ok'


def classify(metrics, limits, order=CLASSES):
    """metrics: sample, wpi, wpi_status, speed, waiting_ratio. limits: min_sample, wpi, speed, waiting.
    → (utama, [sinyal lain], alasan). Urutan menentukan yang utama; semua yang terpenuhi tetap disimpan."""
    sample, wpi, score, waiting = (metrics.get(k) for k in ('sample', 'wpi', 'speed', 'waiting_ratio'))
    found = {}
    if (sample or 0) < limits['min_sample']:
        found['insufficient_sample'] = f'Baru {sample or 0} pekerjaan, minimal {limits["min_sample"]}.'
    if metrics.get('wpi_status') == 'no_capacity':
        found['overload_risk'] = 'Ada pekerjaan aktif, tetapi kapasitasnya nol.'
    elif wpi is not None and wpi > limits['wpi']:
        found['overload_risk'] = f'Beban {wpi:.2f} kali kapasitas, batasnya {limits["wpi"]:.2f}.'
    if waiting is not None and waiting > limits['waiting']:
        found['process_wait'] = f'{waiting:.0%} waktu habis untuk menunggu, batasnya {limits["waiting"]:.0%}.'
    if score is not None and score < limits['speed']:
        found['coaching_needed'] = f'{score:.0f}% pekerjaan tepat waktu, targetnya {limits["speed"]:.0f}%.'
    order = [c for c in order if c in CLASSES] + [c for c in CLASSES if c not in order]
    for code in order:
        if code in found:
            return code, [c for c in order if c in found and c != code], found[code]
    return 'healthy', [], 'Tidak ada tanda hambatan pada periode ini.'
