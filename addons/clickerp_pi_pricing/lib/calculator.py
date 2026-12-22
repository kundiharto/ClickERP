"""Penghitung harga murni: tanpa Odoo, tanpa basis data, tanpa AI. Semua uang dan persen memakai `Decimal`.

Persen di sini berupa pecahan (0.15 = 15%). Semua harga adalah DPP (sebelum PPN) per satuan.
Rumus MARGIN, bukan markup:  harga = biaya / (1 − (margin + biaya variabel))."""
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from statistics import median

ZERO, ONE, HUNDRED = Decimal(0), Decimal(1), Decimal(100)
GUARD = Decimal('0.85')           # margin + biaya variabel tidak boleh melewati ini
BLEND_FORMULA, BLEND_WON = Decimal('0.7'), Decimal('0.3')
MIN_CUSTOMERS = 3
CONFIDENCE_RANK = {'high': 0, 'medium': 1, 'low': 2}
STACKING = ('stack', 'max_wins_in_group', 'exclusive')


class PricingConfigError(ValueError):
    """Pengaturan harga tidak mungkin menghasilkan harga yang aman."""


def D(value):
    """Angka Odoo (float dari kolom numeric) → Decimal lewat bentuk desimal terpendeknya, bukan bentuk binernya."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value or 0))


def pct(value):
    """Persen seperti di layar (15.0) → pecahan (0.15)."""
    return D(value) / HUNDRED


def round_step(value, step, rounding):
    step = D(step)
    if step <= 0:
        raise PricingConfigError('Langkah pembulatan harus lebih dari nol.')
    return (value / step).to_integral_value(rounding=rounding) * step


def ceil_step(value, step):
    return round_step(value, step, ROUND_CEILING)


def half_up_step(value, step):
    return round_step(value, step, ROUND_HALF_UP)


def worst(*levels):
    return max((lv for lv in levels if lv), key=CONFIDENCE_RANK.__getitem__, default='high')


def price_for(cost, margin, variable):
    denominator = ONE - (margin + variable)
    if denominator < ONE - GUARD:
        raise PricingConfigError('Margin ditambah biaya variabel melebihi 85%.')
    return cost / denominator


def variable_pct(cost_of_money_monthly, top_days, admin_commission):
    return D(cost_of_money_monthly) * D(max(top_days or 0, 0)) / D(30) + D(admin_commission)


def freshness(age_days, fresh_days, stale_days, expired=False, fx_change=ZERO, fx_threshold=ZERO):
    """(keyakinan, [kode alasan]). Hari ke-`fresh_days` masih segar; hari ke-`stale_days` masih sedang."""
    reasons = []
    level = 'high'
    if age_days > stale_days:
        level = 'low'
        reasons.append('stale')
    elif age_days > fresh_days:
        level = 'medium'
        reasons.append('aging')
    if expired:
        level = 'low'
        reasons.append('expired')
    if fx_threshold > 0 and abs(fx_change) >= fx_threshold:
        level = 'low'
        reasons.append('fx_spike')
    return level, reasons


@dataclass(frozen=True)
class Modifier:
    key: int
    name: str
    delta: Decimal = ZERO
    addon: Decimal = ZERO          # biaya tetap per satuan
    group: str = ''
    mode: str = 'stack'
    sequence: int = 10


def resolve_modifiers(modifiers, max_negative, max_positive):
    """Terapkan susunan aturan. Hasil: (jumlah delta setelah batas, dipakai, dilewati, batas tercapai).

    - exclusive: satu aturan (urutan terkecil) menang; delta aturan lain diabaikan.
    - max_wins_in_group: hanya delta terbesar (nilai mutlak) di grupnya.
    - stack: dijumlahkan.
    Biaya tetap TIDAK ikut aturan susunan: biaya nyata tidak boleh hilang karena sebuah diskon menang."""
    order = sorted(modifiers, key=lambda m: (m.sequence, m.key))
    exclusive = [m for m in order if m.mode == 'exclusive']
    if exclusive:
        used = [exclusive[0]]
    else:
        used, groups = [], {}
        for m in order:
            if m.mode == 'max_wins_in_group':
                groups.setdefault(m.group, []).append(m)
            else:
                used.append(m)
        for members in groups.values():
            used.append(max(members, key=lambda m: (abs(m.delta), -m.delta, -m.sequence, -m.key)))
    keys = {m.key for m in used}
    total = sum((m.delta for m in used), ZERO)
    capped = min(max(total, -abs(max_negative)), abs(max_positive))
    return capped, [m for m in order if m.key in keys], [m for m in order if m.key not in keys], capped != total


@dataclass(frozen=True)
class WinLoss:
    won: int = 0
    lost: int = 0
    customers: int = 0             # pelanggan unik yang menang
    prices: tuple = ()             # harga menang per satuan, DPP


@dataclass(frozen=True)
class PricingInput:
    unit_cost: Decimal             # HPP per satuan, sudah termasuk penyangga kurs/keusangan
    floor_margin: Decimal
    target_margin: Decimal
    list_uplift: Decimal
    rounding_step: Decimal
    variable: Decimal = ZERO
    fixed_cost: Decimal = ZERO
    modifiers: tuple = ()
    max_negative: Decimal = ZERO
    max_positive: Decimal = ZERO
    approved_price: Decimal = ZERO  # harga versi penawaran yang disetujui; 0 = tidak ada
    qty: Decimal = ONE
    winloss: WinLoss = field(default_factory=WinLoss)


def outcome(price, direct_cost, variable, qty=ONE):
    """Margin dan laba nyata dari harga SETELAH pembulatan."""
    profit = price - direct_cost - price * variable
    return {'price': price, 'net_profit_unit': profit, 'net_profit': profit * qty,
            'margin': profit / price if price else ZERO}


def compute(data):
    if data.unit_cost <= 0:
        raise PricingConfigError('HPP harus lebih dari nol.')
    if data.floor_margin + data.variable > GUARD:
        raise PricingConfigError('Margin lantai ditambah biaya variabel melebihi 85%, sehingga harga lantai tidak dapat dihitung.')
    step = data.rounding_step
    delta, applied, skipped, cap = resolve_modifiers(data.modifiers, data.max_negative, data.max_positive)
    direct = data.unit_cost + data.fixed_cost + sum((m.addon for m in data.modifiers), ZERO)

    margin = data.target_margin + delta
    floor_clamped = margin < data.floor_margin
    margin = max(margin, data.floor_margin)
    guard = margin + data.variable > GUARD
    margin = min(margin, GUARD - data.variable)

    engine_floor = ceil_step(price_for(direct, data.floor_margin, data.variable), step)
    floor = max(engine_floor, data.approved_price)
    formula_raw = price_for(direct, margin, data.variable)
    formula = max(half_up_step(formula_raw, step), engine_floor)
    list_price = ceil_step(formula * (ONE + data.list_uplift), step)

    # Kalibrasi menang/kalah: hanya bila sampelnya cukup dan mediannya wajar
    stats, raw, blended = data.winloss, formula_raw, False
    won_median = median(stats.prices) if stats.prices else None
    if stats.customers >= MIN_CUSTOMERS and won_median is not None and floor <= won_median <= max(list_price, floor):
        raw = BLEND_FORMULA * formula_raw + BLEND_WON * won_median
        blended = True
    recommended = max(half_up_step(raw, step), engine_floor)
    raised = recommended < floor
    if raised:
        recommended = ceil_step(floor, step)
    list_price = max(list_price, recommended)

    return {
        'direct_cost': direct, 'variable': data.variable, 'effective_margin': margin, 'modifier_total': delta,
        'applied': applied, 'skipped': skipped, 'cap_applied': cap, 'floor_clamped': floor_clamped, 'guard_applied': guard,
        'engine_floor': engine_floor, 'approved_price': data.approved_price, 'floor_from_approved': floor > engine_floor,
        'raised_to_approved': raised, 'won_median': won_median, 'blended': blended,
        'floor': outcome(floor, direct, data.variable, data.qty),
        'recommended': outcome(recommended, direct, data.variable, data.qty),
        'list': outcome(list_price, direct, data.variable, data.qty),
    }


def override_tier(price, floor, net_profit):
    """(selisih, selisih pecahan, tingkat penyetuju). 0–5% di bawah lantai = L1; lebih, atau rugi = L2."""
    gap = floor - price
    gap_pct = gap / floor if floor else ZERO
    return gap, gap_pct, 'l2' if gap_pct > Decimal('0.05') or net_profit < 0 else 'l1'
