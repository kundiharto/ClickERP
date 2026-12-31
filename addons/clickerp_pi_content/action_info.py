"""Penjelasan tombol konten dan publikasi website."""
from odoo.addons.clickerp_guide.action_info import describe

_CANCEL_REVIEW = 'Selama belum diputuskan, batalkan permintaannya di Persetujuan; versinya kembali menjadi draf.'
describe(['pi.content', 'pi.content.version'], 'action_submit', 'medium', 'Mengirim versi ini ke Manajer Konten untuk ditinjau.',
         effects=['Selama ditinjau isinya terkunci.'], undo=_CANCEL_REVIEW, confirm='Ya, Ajukan Konten')
describe('pi.content', 'action_plan', 'medium', 'Memindahkan ide ini menjadi konten yang direncanakan terbit.',
         undo='Tidak ada tombol untuk kembali menjadi ide; tanggal rencananya tetap dapat diubah.')
describe('pi.content', 'action_start', 'medium', 'Memulai penulisan konten ini.',
         effects=['Bila belum ada versi, versi pertama dibuat berisi kerangka dari data produk.',
                  'Bila belum ada pemiliknya dan Anda tim Konten & Web, Anda yang dicatat.'],
         undo='Tidak ada tombol untuk kembali ke tahap sebelumnya.')
describe('pi.content', 'action_schedule', 'medium', 'Membuat jadwal terbit versi yang disetujui untuk tiap website tujuan.',
         effects=['Halaman di website belum berubah sampai Anda menempel isinya sendiri.'],
         undo='Jadwal yang belum pernah tayang dapat dihapus di Publikasi.')
describe('pi.content', 'action_new_version', 'medium', 'Membuat versi baru yang disalin dari versi yang disetujui, lalu kembali ke penulisan.',
         effects=['Halaman yang sudah tayang tidak berubah sampai versi baru diterbitkan.'],
         undo='Versi baru yang belum pernah diajukan dapat dihapus.', confirm='Ya, Buat Versi Baru')
describe('pi.content', 'action_archive_content', 'medium', 'Mengarsipkan konten yang tidak sedang tayang.',
         effects=['Jadwal terbit yang belum tayang dihapus.'],
         undo='Klik “Pulihkan”. Jadwal yang dihapus perlu dibuat lagi.', confirm='Ya, Arsipkan Konten')
describe('pi.content', 'action_restore', 'medium', 'Mengeluarkan konten dari arsip ke status sesuai versi dan publikasinya.',
         undo='Arsipkan lagi.')

describe('pi.publication', 'action_publish', 'medium', 'Mencatat bahwa halaman ini sudah tayang di website.',
         effects=['Tombol ini tidak menayangkan apa pun; pastikan halamannya sudah dipasang.',
                  'Publikasi versi lama di website yang sama dicatat sudah ditarik.',
                  'Ditolak bila sumber isinya berubah sejak disetujui.'],
         undo='Bila halamannya perlu diturunkan, klik “Minta Ditarik”.', check='Alamat halamannya.')
describe('pi.publication.confirm', 'action_confirm', 'medium', 'Mencatat halaman sebagai terbit walau pemeriksaannya memberi peringatan.',
         effects=['Peringatannya dicatat di riwayat publikasi.'], undo='Bila halamannya perlu diturunkan, klik “Minta Ditarik”.')
describe('pi.publication', 'action_publish_latest', 'medium', 'Menyiapkan jadwal terbit versi terbaru yang disetujui untuk alamat yang sama.',
         effects=['Halaman yang tayang tidak berubah sampai versi barunya dicatat terbit.'],
         undo='Jadwal yang belum pernah tayang dapat dihapus.')
describe('pi.publication', 'action_request_unpublish', 'medium', 'Mencatat bahwa halaman ini harus diturunkan dari website.',
         effects=['Tugas untuk penanggung jawab website dibuat bila templat tugasnya aktif.', 'Halamannya belum turun sendiri.'],
         undo='Tidak ada tombol untuk membatalkan permintaan ini.', confirm='Ya, Minta Ditarik')
describe('pi.publication', 'action_confirm_unpublished', 'medium', 'Mencatat bahwa halaman sudah dihapus atau disembunyikan dari website.',
         undo='Tidak bisa dibatalkan. Untuk menayangkan lagi, jadwalkan ulang dari kontennya.',
         check='Halamannya benar-benar sudah tidak tampil.', confirm='Ya, Catat Sudah Ditarik')

describe('pi.content.idea.wizard', 'action_create', 'medium', 'Membuat konten dari ide yang Anda centang.',
         undo='Selama masih ide atau rencana, konten dapat dihapus.')
describe('pi.content.url.wizard', 'action_apply', 'medium', 'Menyimpan alamat halaman produk dari baris yang dicentang.',
         effects=['Alamat yang sudah tercatat tidak ditimpa.'], undo='Ubah atau hapus alamatnya di daftar halaman produk.')
describe('pi.url.change.wizard', 'action_apply', 'medium', 'Mengganti alamat halaman dengan yang baru.',
         effects=['Alamat lama dari halaman yang sudah tayang disimpan di riwayat.'],
         undo='Klik “Ganti Alamat” lagi.', check='Alamat baru persis sama dengan yang di website.')
