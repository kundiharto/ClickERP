"""Alat kecil bersama: sentinel penulisan internal dan zona waktu perusahaan.

`INTERNAL` adalah objek unik di memori; konteks yang berasal dari RPC/AI berupa JSON sehingga tidak dapat memalsukannya.
Field yang dilindungi (status versi, validitas, keputusan) hanya dapat diubah oleh kode yang memegang objek ini."""
from datetime import datetime, time, timedelta

import pytz

from odoo.addons.clickerp_smartfill.lib.identifiers import compact, strip_accents  # noqa: F401  (diekspor ulang untuk modul PI)

INTERNAL = object()
DEFAULT_TZ = 'Asia/Jakarta'


def brand_key(text):
    """Kunci pembanding merek: huruf dan angka saja, tanpa aksen ('Hi-Tec' = 'HITEC'). Huruf non-Latin tetap dipertahankan."""
    return ''.join(c for c in strip_accents(str(text or '')).casefold() if c.isalnum())


def internal(records):
    return records.with_context(pi_internal=INTERNAL)


def is_internal(env):
    return env.context.get('pi_internal') is INTERNAL


def sealed(model, vals_list, names):
    """Untuk `create` yang bukan dari sistem: isian `names` selalu bernilai awalnya. Membuangnya dari `vals` saja tidak cukup, karena
    `default_...` di konteks layar dan nilai bawaan pengguna mengisinya lagi. Mengembalikan (model berkonteks bersih, vals_list baru)."""
    context = {k: v for k, v in model.env.context.items() if not (k.startswith('default_') and k[8:] in names)}
    model = model.with_context(context)
    initial = {}
    for name in names:
        field = model._fields.get(name)
        if field and not field.compute and not field.related and model.has_field_access(field, 'write'):
            initial[name] = [] if field.type in ('one2many', 'many2many') else field.default(model.browse()) if field.default else False
    return model, [{**{k: v for k, v in vals.items() if k not in names}, **initial} for vals in vals_list]


def pi_timezone(env, company=None):
    """Zona perusahaan untuk semua perhitungan masa berlaku (DK-21).
    `res.company.tz` otomatis terisi 'UTC' oleh Odoo; 'UTC' dianggap belum diisi sehingga dipakai parameter
    `clickerp_pi.timezone` (bawaan Asia/Jakarta). Konfigurasi perusahaan tidak diubah."""
    company = company or env.company
    tz = 'tz' in company._fields and company.tz
    if not tz or tz == 'UTC':
        tz = env['ir.config_parameter'].sudo().get_str('clickerp_pi.timezone') or DEFAULT_TZ
    try:
        return pytz.timezone(tz)
    except pytz.UnknownTimeZoneError:
        return pytz.timezone(DEFAULT_TZ)


def local_start_of_day(day, tz):
    """Tanggal (zona perusahaan) pukul 00:00 → datetime UTC naif."""
    return tz.localize(datetime.combine(day, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)


def local_end_of_day_inclusive(day, tz):
    """'Berlaku sampai `day`' (inklusif) → batas eksklusif: 00:00 hari berikutnya zona perusahaan, dalam UTC."""
    return local_start_of_day(day + timedelta(days=1), tz)


def utc_to_local(value, tz):
    return pytz.UTC.localize(value).astimezone(tz)
