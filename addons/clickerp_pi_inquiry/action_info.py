"""Penjelasan tombol inquiry, baris kebutuhan, dan penawaran cepat."""
from odoo.addons.clickerp_guide.action_info import describe

_DRAFT_QUOTE = 'Penawaran drafnya dapat dibatalkan di dokumennya.'
describe('pi.inquiry', 'action_analyze', 'low', 'Mencari produk yang cocok untuk semua kebutuhan yang belum masuk penawaran.')
describe('pi.inquiry', 'action_quick_quote', 'medium', 'Membuat penawaran draf dari kebutuhan yang produknya layak ditawarkan.',
         effects=['Penawarannya belum dikirim ke pelanggan.'], undo=_DRAFT_QUOTE)
describe('pi.quick.quote', 'action_create', 'medium', 'Membuat penawaran draf dari produk di daftar ini.',
         effects=['Penawarannya belum dikirim ke pelanggan.'], undo=_DRAFT_QUOTE)
describe('pi.inquiry', 'action_share_result', 'medium', 'Mengirim ringkasan hasil inquiry kepada pemohon internalnya.',
         effects=['Ringkasannya juga tercatat di riwayat inquiry.'], undo='Pesan yang sudah terkirim tidak bisa ditarik.')
describe('pi.inquiry', 'action_cancel', 'medium', 'Membatalkan inquiry ini.', undo='Klik “Buka Kembali”.', confirm='Ya, Batalkan Inquiry')
describe('pi.inquiry', 'action_reopen', 'medium', 'Membuka kembali inquiry yang dibatalkan atau gagal.',
         effects=['Alasan gagal dikosongkan dan dicatat di riwayat.'], undo='Klik “Batalkan” atau tutup lagi.')

describe('pi.inquiry.line', 'action_match', 'low', 'Mencari ulang produk yang cocok untuk kebutuhan ini.')
describe('pi.inquiry.line', 'action_ai_suggest', 'low', 'Meminta AI mengusulkan produk untuk kebutuhan ini; Anda tetap yang memilih.')
describe('pi.inquiry.line', 'action_refresh', 'low', 'Menilai ulang status baris ini dari data produk sekarang.')
describe('pi.inquiry.line', 'action_request_discovery', 'medium', 'Meminta Purchasing mencarikan produk untuk kebutuhan ini.',
         effects=['Tugas pencarian dibuat; bila masih ada yang terbuka, tidak dibuat lagi.'],
         undo='Tim Purchasing dapat menutup pencariannya dengan “Batalkan”.')
describe('pi.inquiry.line', 'action_request_revalidation', 'medium', 'Membuat tugas untuk memeriksa ulang data komersial produk baris ini.',
         effects=['Bila sudah ada tugas yang terbuka, tidak dibuat lagi.'], undo='Batalkan tugasnya di proyek Revalidasi Komersial.')
describe('pi.inquiry.match', 'action_choose', 'medium', 'Memakai produk ini untuk baris kebutuhan.', undo='Klik “Pilih” pada produk lain.')
describe('pi.inquiry.match', 'action_reject', 'medium', 'Menolak produk ini sebagai kecocokan, dengan alasan yang Anda tulis.',
         effects=['Bila produk ini sedang dipakai di baris, pilihannya dikosongkan.'], undo='Klik “Pilih” untuk memakainya lagi.')

describe('crm.forecast.suggest', 'action_apply', 'medium', 'Mengisi nilai dan tanggal peluang dari penawaran yang ditampilkan.',
         effects=['Peluang yang baru saja diubah orang lain dilewati.'],
         undo='Ubah lagi di peluangnya; nilai lama terlihat di riwayatnya.')

describe('crm.lead.lost', 'action_lost_reason_apply', 'high', 'Menutup dokumen yang dicentang beserta alasannya.',
         effects=['Penawarannya dibatalkan, inquiry-nya ditandai gagal atau batal, dan peluangnya ditutup.'], undo='Inquiry dibuka lagi dengan “Buka Kembali”; peluang dan penawarannya dipulihkan di halaman masing-masing.',
         opens='Jendela ini menampilkan daftar dokumen yang akan ditutup.')
