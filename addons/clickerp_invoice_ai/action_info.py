"""Penjelasan tombol digitalisasi tagihan."""
from odoo.addons.clickerp_guide.action_info import describe

describe('account.move', 'action_clickerp_digitize', 'medium', 'Membaca lampiran tagihan dan mengisi bagian tagihan draf yang masih kosong.',
         effects=['Isian yang sudah ada tidak ditimpa.'], undo='Isiannya bisa Anda ubah selama masih draf.')
