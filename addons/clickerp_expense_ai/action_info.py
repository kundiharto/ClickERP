"""Penjelasan tombol baca struk."""
from odoo.addons.clickerp_guide.action_info import describe

describe('hr.expense', 'action_clickerp_read_receipt', 'medium', 'Membaca struk terlampir dan mengisikan hasilnya ke pengeluaran draf.',
         effects=['Beberapa struk sekaligus dibaca di latar belakang.'], undo='Isiannya bisa Anda ubah selama masih draf.')
