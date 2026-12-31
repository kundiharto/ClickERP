"""Penjelasan tombol pinjaman unit demo."""
from odoo.addons.clickerp_guide.action_info import describe

M = 'clickerp.demo.loan'
describe(M, 'action_prepare', 'medium', 'Menyiapkan transfer keluar unit demo dan menyisihkan unitnya untuk Gudang.',
         effects=['Unit baru tercatat dipinjam setelah Gudang memvalidasi.'], undo='Klik “Batalkan” selama transfernya belum divalidasi.')
describe(M, 'action_return', 'medium', 'Menyiapkan transfer balik untuk semua unit yang masih di pelanggan.',
         effects=['Gudang yang memeriksa dan memvalidasinya.'], undo='Gudang bisa membatalkan transfer baliknya sebelum divalidasi.')
describe(M, 'action_quote', 'medium', 'Membuat penawaran untuk unit yang dipinjam karena pelanggan jadi membeli.',
         effects=['Penawaran yang sudah ada hanya dibuka lagi.'], undo='Batalkan penawarannya bila tidak jadi.')
describe(M, 'action_cancel', 'medium', 'Membatalkan pinjaman yang unitnya belum keluar.', effects=['Transfer yang belum selesai ikut dibatalkan.'],
         undo='Tidak bisa dibuka lagi. Buat pinjaman baru.', confirm='Ya, Batalkan Pinjaman')
