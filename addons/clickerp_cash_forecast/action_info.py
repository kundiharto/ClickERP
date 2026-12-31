"""Penjelasan tombol arus kas."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.cash.routine', 'action_prepare_now', 'medium', 'Menyiapkan draf tagihan untuk tanggal terdekat, lalu membukanya.',
         effects=['Bila drafnya sudah ada, hanya dibuka.'], undo='Hapus draf tagihannya bila belum diperlukan.')
