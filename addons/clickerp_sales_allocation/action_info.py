"""Penjelasan tombol pembagian prospek."""
from odoo.addons.clickerp_guide.action_info import describe

OWNER = 'Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry.'
MOVES = ['Inquiry beserta peluangnya berpindah, dan penerima baru diberi tugas.', 'PJ kontak pelanggannya tidak berubah.']
describe('clickerp.allocation.decision', 'action_accept', 'medium', 'Menyerahkan prospek ke sales yang diusulkan.', effects=MOVES, undo=OWNER)
describe('pi.inquiry', 'action_allocation_accept', 'medium', 'Menyerahkan prospek ke sales yang diusulkan.', effects=MOVES, undo=OWNER)
describe('clickerp.allocation.candidate', 'action_choose', 'medium', 'Menyerahkan prospek ke calon ini, bukan sekadar melihatnya.', effects=MOVES, undo=OWNER)
describe('clickerp.allocation.decision', 'action_keep', 'medium', 'Membiarkan prospek tetap pada sales yang menanganinya sekarang.', undo=OWNER)
describe('pi.inquiry', 'action_allocation_keep', 'medium', 'Membiarkan prospek tetap pada sales yang menanganinya sekarang.', undo=OWNER)
describe('clickerp.allocation.policy', 'action_recompute', 'low', 'Menghitung ulang indeks sales untuk pembagian prospek.')
describe('clickerp.allocation.simulation', 'action_apply', 'medium', 'Mengganti Aturan Pembagian Prospek dengan pengaturan simulasi ini.',
         undo='Aturannya bisa diubah lagi di layar Aturan Pembagian Prospek.', confirm='Ya, Terapkan Aturan Ini')
