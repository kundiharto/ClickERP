from odoo.addons.clickerp_guide.action_info import describe

AUTO = 'clickerp.studio.automation'

describe('clickerp.studio.field.wizard', 'action_create', 'medium', 'Menambah kolom baru pada jenis data ini untuk semua pengguna.',
         undo='Tidak ada tombol untuk menghapusnya dari layar ini.', check='Nama dan jenis kolomnya.')
describe('clickerp.studio.report.wizard', 'action_create', 'medium', 'Menyimpan laporan buatan Anda lalu membukanya.',
         undo='Hapus laporannya bila tidak dipakai.')
describe(AUTO, 'action_run_now', 'high', 'Menjalankan otomasi ini sekarang tanpa menunggu jadwalnya.',
         effects=['Tindakannya diterapkan ke data yang cocok, paling banyak 100 sekali jalan.', 'Hasilnya dicatat di riwayat otomasi.'],
         undo='Tidak bisa dibatalkan. Perubahan data dan pemberitahuan yang terjadi harus dikoreksi satu per satu.', confirm='Ya, Jalankan Sekarang')
describe(AUTO, 'action_pause', 'medium', 'Menghentikan sementara otomasi ini.', undo='Klik “Aktifkan lagi”.')
describe(AUTO, 'action_resume', 'medium', 'Mengaktifkan lagi otomasi ini sesuai jadwalnya.', undo='Klik “Jeda”.')
describe('clickerp.studio.automation.wizard', 'action_create', 'medium', 'Mengaktifkan otomasi ini sehingga berjalan sendiri sesuai jadwal.',
         effects=['Berjalan dengan hak akses Anda.'], undo='Klik “Jeda” di halaman otomasinya.', check='Syarat datanya, jadwalnya, dan tindakannya.')
