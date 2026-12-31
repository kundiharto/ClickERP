"""Penjelasan tombol pembayaran batch."""
from odoo.addons.clickerp_guide.action_info import describe

describe('account.batch.payment', 'action_reset_draft', 'medium', 'Mengembalikan batch ke draf supaya isinya bisa diperbaiki; berkas banknya dibuang.',
         effects=['Batch keluar menanyakan alasannya dulu dan hanya bisa oleh Administrator Akuntansi.'],
         undo='Klik “Validasi” lagi.')
describe('account.batch.payment.reset', 'action_confirm', 'high', 'Mengembalikan batch keluar ke draf dan menyatakan berkasnya belum diproses bank.',
         effects=['Berkas bank yang lama dihapus dari batch.', 'Alasannya dicatat di riwayat batch.'],
         undo='Klik “Validasi” lagi; berkas baru dibuat.', check='Di internet banking, berkas lama memang belum diproses.',
         opens='Jendela ini meminta alasan dan pernyataan bahwa bank belum memproses berkasnya.')
