"""Alat kecil bersama: sentinel penulisan internal dan zona waktu perusahaan.

`INTERNAL` adalah objek unik di memori; konteks yang berasal dari RPC/AI berupa JSON sehingga tidak dapat memalsukannya.
Field yang dilindungi (status versi, validitas, keputusan) hanya dapat diubah oleh kode yang memegang objek ini."""
import re
from datetime import datetime, time, timedelta

import pytz

INTERNAL = object()
DEFAULT_TZ = 'Asia/Jakarta'


def compact(text):
    """Untuk nomor part dan model: tanpa spasi dan tanda baca."""
    return re.sub(r'[^a-z0-9]', '', (text or '').lower())


def internal(records):
    return records.with_context(pi_internal=INTERNAL)


def is_internal(env):
    return env.context.get('pi_internal') is INTERNAL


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
