"""Penjelasan tombol Kesiapan Web, permintaan layanan, rencana tampil, dan kebijakan ClickPublish."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.product.readiness', 'action_recompute', 'low', 'Menghitung ulang kesiapan produk ini untuk website dari datanya sekarang.')
describe('clickerp.product.readiness', 'action_ask', 'medium', 'Meminta orang yang berwenang melengkapi syarat ini lewat tugas di produknya.',
         effects=['Tenggatnya tiga hari.', 'Permintaan yang sama ke orang yang sama tidak dibuat dua kali.'],
         undo='Tugasnya dapat dibatalkan di catatan produk.')

_WITHDRAW = 'Selama belum dikerjakan, pemohon dapat menariknya dengan “Tarik Permintaan”.'
describe('clickerp.service.request', 'action_send', 'medium', 'Mengirim permintaan layanan ini ke tim pelaksana.',
         effects=['Ditolak bila layanan yang sama masih berjalan.'], undo=_WITHDRAW)
describe('clickerp.service.request', 'action_send_anyway', 'medium', 'Mengirim permintaan baru walau yang serupa masih berjalan.',
         undo=_WITHDRAW, check='Permintaan yang sudah berjalan memang belum mencukupi.')
describe('pi.creative.request', 'action_withdraw', 'medium', 'Menarik permintaan Anda sendiri yang belum dikerjakan; permintaannya dibatalkan.',
         effects=['Riwayatnya tetap tersimpan.'], undo='Tim pelaksana dapat membukanya lagi dengan “Buka Kembali”.',
         confirm='Ya, Tarik Permintaan')
describe('clickerp.publish.plan', 'action_apply', 'medium', 'Menetapkan rencana tampil produk yang dipilih di website yang dipilih.',
         effects=['Rencana yang sudah ada diperbarui; yang belum ada dibuat.', 'Alamat halaman dan publikasinya tidak diubah.'],
         undo='Tetapkan lagi dengan pilihan yang benar.')
describe('clickerp.publish.policy', 'action_fill_photos', 'medium', 'Mengisi foto utama produk yang belum berfoto dengan foto yang sudah disetujui.',
         effects=['Foto yang sudah dipasang tidak diubah.', 'Bila masih ada sisa, klik sekali lagi.'],
         undo='Ganti atau hapus foto di halaman produknya satu per satu.', confirm='Ya, Isi Foto Produk')
