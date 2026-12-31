"""Daftar langkah persiapan. Satu langkah = satu pemeriksa yang membaca data dan pengaturan yang sudah ada.

    from odoo.addons.clickerp_setup.registry import step

    @step('stock.warehouse', 'stock', 'Nama dan alamat gudang', why='Surat jalan memuat nama dan alamat ini.',
          who='Manajer Gudang', groups=['stock.group_stock_manager'], needs=['stock.warehouse'], open='stock.action_warehouse_form')
    def _(env, company):
        return 'done'

Pemeriksa hanya membaca. Ia berjalan dengan hak sistem, jadi keterangannya tidak boleh memuat data yang rahasia bagi pelakunya.

Hasilnya `DONE`, `MISSING`, `REVIEW`, atau `OFF` (tidak berlaku bagi perusahaan ini), atau (hasil, keterangan).

:param level: `must` bila tanpa ini pekerjaan pertama akan salah atau berhenti; `advice` untuk yang boleh menyusul atau dilewati.
:param needs: model yang harus ada. Langkahnya tidak tampil bila modulnya tidak terpasang.
:param open: ID XML aksi yang dibuka tombolnya. `setting` = (aplikasi, id bagian) bila tujuannya bagian tertentu di Pengaturan.
"""
from typing import NamedTuple

DONE, MISSING, REVIEW, OFF = 'done', 'missing', 'review', 'off'
LEVELS = ('must', 'advice')
SECTIONS = {
    'identity': ('Identitas', 'building-2'), 'people': ('Pengguna dan peran', 'users'), 'finance': ('Keuangan dan pajak', 'landmark'), 'sales': ('Penjualan', 'shopping-bag'),
    'products': ('Produk', 'package'), 'stock': ('Stok dan gudang', 'warehouse'), 'service': ('Layanan', 'headset'), 'staff': ('SDM', 'id-card'), 'connections': ('Sambungan dan keamanan', 'shield-check'),
}
STEPS = {}


class Step(NamedTuple):
    key: str
    section: str
    title: str
    why: str
    who: str
    groups: tuple
    needs: tuple
    level: str
    open: str
    setting: tuple
    check: object


def step(key, section, title, *, why, who, groups, open, needs=(), level='advice', setting=()):
    if section not in SECTIONS:
        raise ValueError(f'{key}: bagian {section!r} tidak dikenal')
    if level not in LEVELS:
        raise ValueError(f'{key}: tingkat {level!r} tidak dikenal')
    if not groups or not why.rstrip().endswith('.'):
        raise ValueError(f'{key}: tulis siapa yang berhak, dan akibatnya sebagai kalimat')

    def deco(fn):
        if key in STEPS:
            raise ValueError(f'{key}: langkah ini sudah didaftarkan')
        STEPS[key] = Step(key, section, title, why, who, tuple(groups), tuple(needs), level, open, tuple(setting), fn)
        return fn
    return deco


def names(records, limit=3):
    """Beberapa nama, sisanya jumlahnya."""
    shown = ', '.join(records[:limit].mapped('display_name'))
    return f'{shown}, dan {len(records) - limit} lainnya' if len(records) > limit else shown
