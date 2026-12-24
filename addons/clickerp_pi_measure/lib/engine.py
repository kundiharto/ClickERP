"""Mesin satuan teknis: fungsi murni, tanpa ORM dan tanpa eval(). Terpisah dari UoM transaksi.

Setiap satuan mengubah nilainya ke satuan dasar skalanya dengan salah satu strategi dalam daftar tetap di bawah.
Rumus bernama ditulis di sini sebagai kode; data hanya boleh menyebut namanya."""
import math
from collections import namedtuple
from decimal import Context, Decimal

UNIT_STRATEGIES = ('linear_factor', 'affine_offset', 'named_formula')
LINK_STRATEGIES = ('lookup_table', 'non_convertible_basis_locked')
_CTX = Context(prec=34)
_CLEAN = Context(prec=12)   # menghapus derau biner; jauh di bawah ketelitian alat ukur mana pun


class ConversionError(ValueError):
    """code: strategy, domain, no_delta, out_of_range, incompatible, locked, lookup_missing, ambiguous."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class UnitSpec(namedtuple('UnitSpec', 'symbol strategy factor offset formula')):
    __slots__ = ()

    def __new__(cls, symbol, strategy='linear_factor', factor=1.0, offset=0.0, formula=None):
        return super().__new__(cls, symbol, strategy, factor, offset, formula)


Formula = namedtuple('Formula', 'label to_base from_base')


def _positive(value, what):
    if value <= 0:
        raise ConversionError('domain', f'{what} harus lebih besar dari nol.')
    return value


def _api_to_sg(api):
    return 141.5 / _positive(api + 131.5, 'Nilai °API + 131,5')


FORMULAS = {
    'db_power': Formula('dB → perbandingan daya', lambda x: 10 ** (x / 10), lambda r: 10 * math.log10(_positive(r, 'Perbandingan daya'))),
    'dbm': Formula('dBm → watt', lambda x: 10 ** (x / 10) / 1000, lambda w: 10 * math.log10(_positive(w, 'Daya') * 1000)),
    'dbw': Formula('dBW → watt', lambda x: 10 ** (x / 10), lambda w: 10 * math.log10(_positive(w, 'Daya'))),
    'hydrogen_ion': Formula('konsentrasi H⁺ (mol/L) → pH', lambda c: -math.log10(_positive(c, 'Konsentrasi H⁺')), lambda ph: 10 ** -ph),
    'erh_to_aw': Formula('%ERH → aw', lambda x: x / 100, lambda aw: aw * 100),
    'api_to_sg': Formula('°API → SG 60/60 °F', _api_to_sg, lambda sg: 141.5 / _positive(sg, 'SG') - 131.5),
}


def _dec(value):
    return Decimal(repr(float(value)))


def clean(value):
    result = float(_CLEAN.create_decimal(value if isinstance(value, Decimal) else _dec(value)))
    return result or 0.0   # -0.0 → 0.0


def _formula(unit):
    if unit.formula not in FORMULAS:
        raise ConversionError('strategy', f'Rumus satuan {unit.symbol} tidak ada dalam daftar yang diizinkan.')
    return FORMULAS[unit.formula]


def _check(unit):
    if unit.strategy not in UNIT_STRATEGIES:
        raise ConversionError('strategy', f'Cara konversi satuan {unit.symbol} tidak dikenal.')
    if unit.strategy != 'named_formula' and not unit.factor:
        raise ConversionError('strategy', f'Faktor satuan {unit.symbol} belum diisi.')


def _apply(function, value):
    try:
        return _dec(function(float(value)))
    except OverflowError:
        raise ConversionError('domain', 'Nilai terlalu besar untuk dikonversi.') from None


def _to_base(value, unit):
    _check(unit)
    if unit.strategy == 'named_formula':
        return _apply(_formula(unit).to_base, value)
    offset = _dec(unit.offset) if unit.strategy == 'affine_offset' else Decimal(0)
    return _CTX.add(_CTX.multiply(_dec(value), _dec(unit.factor)), offset)


def to_base(value, unit):
    return clean(_to_base(value, unit))


def convert(value, source, target):
    """Konversi di dalam SATU skala. Pemanggil yang memastikan kedua satuan berada di skala yang sama."""
    base = _to_base(value, source)
    _check(target)
    if target.strategy == 'named_formula':
        return clean(_apply(_formula(target).from_base, base))
    offset = _dec(target.offset) if target.strategy == 'affine_offset' else Decimal(0)
    return clean(_CTX.divide(_CTX.subtract(base, offset), _dec(target.factor)))


def delta_to_base(value, unit):
    """Selisih (akurasi, resolusi): hanya faktor yang berlaku, bukan titik nolnya. ±1,8 °F = ±1 °C."""
    _check(unit)
    if unit.strategy == 'named_formula':
        raise ConversionError('no_delta', f'Selisih dalam {unit.symbol} tidak bisa dikonversi karena skalanya tidak lurus.')
    return clean(_CTX.multiply(_dec(value), _dec(unit.factor)))


def convert_delta(value, source, target):
    base = delta_to_base(value, source)
    delta_to_base(1, target)
    return clean(_CTX.divide(_dec(base), _dec(target.factor)))


def range_to_base(low, high, unit):
    """Batas bawah dan atas dalam satuan dasar; diurutkan ulang bila rumusnya menurun (mis. °API → SG)."""
    return tuple(sorted((to_base(low, unit), to_base(high, unit))))


def interpolate(points, value):
    """Interpolasi lurus antar-titik tabel. Di luar tabel selalu ditolak, tidak pernah diperkirakan."""
    points = sorted((float(a), float(b)) for a, b in points)
    if len(points) < 2 or not points[0][0] <= value <= points[-1][0]:
        bounds = f' ({points[0][0]:g} sampai {points[-1][0]:g})' if points else ''
        raise ConversionError('out_of_range', f'Nilai {value:g} di luar batas tabel acuan{bounds}.')
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= value <= x1:
            return clean(y0 + (y1 - y0) * (value - x0) / (x1 - x0))
    raise ConversionError('out_of_range', f'Nilai {value:g} di luar batas tabel acuan.')
