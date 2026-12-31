"""Penjelasan tombol kurs otomatis."""
from odoo.addons.clickerp_guide.action_info import describe

FEED = 'clickerp.currency.feed'

describe(FEED, 'action_fetch', 'medium', 'Mengambil kurs terbaru dari sumbernya dan menyimpannya.',
         effects=['Kurs yang melonjak jauh ditahan untuk diperiksa.'], undo='Kurs yang keliru bisa diubah di Mata Uang.')
describe(FEED, 'action_accept_held', 'high', 'Menerima kurs yang ditahan karena berbeda jauh dari kurs terakhir.',
         effects=['Kurs langsung dipakai untuk dokumen dan harga baru.'], undo='Kurs yang keliru bisa diubah di Mata Uang.',
         check='Angkanya cocok dengan sumber lain.', confirm='Ya, Terima Kurs')
