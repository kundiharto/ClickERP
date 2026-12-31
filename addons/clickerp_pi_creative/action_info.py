"""Penjelasan tombol permintaan kreatif, brief, aset, dan katalog."""
from odoo.addons.clickerp_guide.action_info import describe

_CANCEL_APPROVAL = 'Selama belum diputuskan, batalkan permintaan persetujuannya di Persetujuan.'
_CANCEL_REQUEST = 'Klik “Batalkan” selama hasilnya belum diserahkan.'

describe('pi.creative.request', 'action_start', 'medium', 'Memulai produksi materi ini.',
         effects=['Bila belum ada pelaksananya, Anda yang dicatat.',
                  'Untuk materi berharga, versi penawaran aktif disematkan pada permintaan.'],
         undo=_CANCEL_REQUEST, confirm='Ya, Mulai Produksi')
describe('pi.creative.request', 'action_submit_review', 'medium', 'Mengirim hasil ke Manajer Kreatif untuk diputuskan.',
         effects=['Aset berstatus Draf atau Ditolak ikut dikirim dan terkunci selama ditinjau.'],
         undo=_CANCEL_APPROVAL, confirm='Ya, Kirim ke Review')
describe('pi.creative.request', 'action_deliver', 'high', 'Menyerahkan hasil yang sudah disetujui sebagai selesai.',
         effects=['Untuk materi berharga, versi penawarannya diperiksa lagi; bila tidak aktif, penyerahan ditolak.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Serahkan Hasil')
describe('pi.creative.request', 'action_allow_more_revisions', 'medium', 'Mengizinkan putaran revisi tambahan untuk permintaan ini.',
         effects=['Hitungan putaran dimulai dari nol dan hasilnya dapat dikirim ke review lagi.'],
         undo='Tidak bisa dibatalkan.', confirm='Ya, Izinkan Revisi Tambahan')
describe('pi.creative.request', 'action_cancel', 'medium', 'Membatalkan permintaan kreatif ini; riwayatnya tetap tersimpan.',
         effects=['Persetujuan yang masih menunggu ikut dibatalkan.'],
         undo='Klik “Buka Kembali”.', confirm='Ya, Batalkan Permintaan')
describe('pi.creative.request', 'action_reopen', 'medium', 'Membuka kembali permintaan yang dibatalkan.', undo='Klik “Batalkan” lagi.')
describe('pi.creative.request', 'action_new_brief', 'medium', 'Membuka brief draf, atau membuat revisi baru dari brief terakhir.',
         effects=['Brief yang lama tetap berlaku sampai revisinya ditandai siap.'],
         undo='Selama revisinya belum ditandai siap, brief lama tidak berubah.')
describe('pi.creative.request', 'action_duplicate', 'medium', 'Membuat permintaan baru dengan isi brief yang sama.',
         effects=['Status, aset hasil, dan persetujuan tidak ikut disalin.'], undo='Klik “Batalkan” pada salinannya.')
describe('pi.creative.paste.wizard', 'action_create', 'medium', 'Membuat permintaan kreatif dan brief dari teks yang dibaca.',
         undo='Permintaannya dapat ditutup dengan “Batalkan”.', check='Judul, jenis materi, dan produk hasil bacaan.')

describe('pi.creative.brief', 'action_mark_ready', 'medium', 'Menandai brief siap dikerjakan dan menguncinya.',
         effects=['Brief siap yang lama digantikan.', 'Perubahan berikutnya dibuat sebagai revisi brief.'],
         undo='Tidak bisa dibuka lagi. Buat revisi lewat “Buka Brief” di permintaannya.', confirm='Ya, Tandai Brief Siap')
describe('pi.creative.brief', 'action_derive_from_products', 'medium', 'Mengisi kolom brief yang masih kosong dari data produk.',
         undo='Ubah isinya selama brief masih draf.')
describe('pi.creative.ai.wizard', 'action_apply', 'medium', 'Menyalin saran AI yang Anda pilih ke brief.',
         effects=['Isi kolom yang dipilih diganti dan dicatat berasal dari AI.'],
         undo='Ubah isinya selama brief masih draf.', check='Baca sarannya; AI bisa keliru.')
describe('pi.creative.claim', 'action_verify', 'medium', 'Menyatakan klaim ini sudah terbukti benar, atas nama Anda.',
         undo='Klik “Batalkan” pada klaimnya.')
describe('pi.creative.claim', 'action_unverify', 'medium', 'Mencabut tanda terverifikasi pada klaim ini.', undo='Klik “Verifikasi” lagi.')
describe('pi.asset.comment', 'action_resolve', 'medium', 'Menandai komentar ini sudah ditangani.', undo='Tidak ada tombol untuk membukanya lagi.')
describe('pi.asset.review', 'action_add_comment', 'medium', 'Menyimpan komentar pada versi aset yang dipilih.',
         undo='Komentar yang sudah ditangani dapat ditandai “Selesai”.')

describe('clickerp.documents.document', 'action_pi_embed_active_versions', 'medium',
         'Menautkan harga yang sedang berlaku dari produk pada aset ini.',
         effects=['Aset dianggap memuat harga; bila harganya diganti atau ditarik, asetnya dipensiunkan.'],
         undo='Kosongkan versi penawaran pada aset selama belum ditinjau.')
describe('clickerp.documents.document', 'action_pi_submit_asset', 'medium', 'Mengirim aset ke Manajer Kreatif untuk disetujui.',
         effects=['Selama ditinjau, berkas, tautan, produk, dan versi penawarannya terkunci.'],
         undo=_CANCEL_APPROVAL, confirm='Ya, Ajukan Aset')
describe('clickerp.documents.document', 'action_pi_spec_reviewed', 'medium',
         'Menyatakan isi aset sudah dicocokkan dengan spesifikasi terbaru produk.',
         undo='Tidak ada tombol untuk mengembalikan tanda perlu diperiksa.', confirm='Ya, Sudah Saya Periksa')
describe('clickerp.documents.document', 'action_pi_make_main_photo', 'medium', 'Memakai foto ini sebagai foto utama produk yang ditampilkannya.',
         effects=['Foto utama yang sudah ada, termasuk yang dipasang langsung, diganti.'],
         undo='Pilih foto lain, atau pasang kembali foto lama di halaman produknya.', confirm='Ya, Ganti Foto Utama')
describe('clickerp.documents.document', 'action_pi_retire', 'medium', 'Menyatakan aset ini tidak boleh dipakai lagi.',
         effects=['Tugas tindak lanjut dibuat bila templat tugasnya aktif.'],
         undo='Klik “Buka Kembali sebagai Draf”, lalu ajukan persetujuan lagi.', confirm='Ya, Pensiunkan Aset')
describe('clickerp.documents.document', 'action_pi_reopen', 'medium', 'Membuka aset yang dipensiunkan sebagai draf untuk diperbarui.',
         effects=['Persetujuan lamanya dihapus; aset harus disetujui ulang.'], undo='Klik “Pensiunkan” lagi.')
describe(['product.template', 'product.product'], 'action_pi_quick_brochure', 'medium',
         'Menyusun brosur produk ini sebagai PDF dan menyimpannya sebagai aset draf.',
         effects=['Klik lagi hanya memperbarui brosur draf buatan tombol ini; berkas lain tidak disentuh.'],
         undo='Aset drafnya dapat dihapus bila tidak dipakai.')

describe('pi.catalog', 'action_compile', 'medium', 'Menyusun isi katalog dari produk yang dipilih setelah diperiksa kelayakannya.',
         effects=['Produk yang diblokir atau belum siap dikecualikan.', 'Susunan sebelumnya diganti.',
                  'Bila katalog memuat harga, versi penawaran aktif disematkan.'],
         undo='Ubah pilihan produk lalu klik “Susun” lagi.', confirm='Ya, Susun Katalog')
describe('pi.catalog', 'action_pdf_to_asset', 'medium', 'Membuat PDF dari katalog dan menyimpannya sebagai aset draf.',
         effects=['Mengulang menambah versi berkas pada aset yang sama.'], undo='Aset drafnya dapat dihapus bila tidak dipakai.',
         confirm='Ya, Buat PDF Aset')
describe('pi.catalog', 'action_release', 'high', 'Merilis katalog untuk dipakai dan mengunci isinya.',
         effects=['Bila versi penawaran yang disematkan berakhir atau diganti, katalog dipensiunkan otomatis.'],
         undo='Isinya tidak bisa diubah. Klik “Pensiunkan”, lalu “Buka Kembali sebagai Draf”.', confirm='Ya, Rilis Katalog')
describe('pi.catalog', 'action_retire', 'medium', 'Menyatakan katalog ini tidak boleh dipakai lagi.',
         undo='Klik “Buka Kembali sebagai Draf”, lalu susun dan rilis ulang.', confirm='Ya, Pensiunkan Katalog')
describe('pi.catalog', 'action_reopen', 'medium', 'Membuka katalog yang dipensiunkan sebagai draf.',
         undo='Belum bisa dipensiunkan lagi sebelum disusun.', check='Susun ulang agar memakai harga terbaru.')
describe('pi.creative.brief', 'action_new_revision', 'medium', 'Membuat revisi draf dari brief ini, atau membuka draf yang sudah ada.',
         effects=['Brief yang sekarang tetap berlaku sampai revisinya ditandai siap.'],
         undo='Selama revisinya belum ditandai siap, brief lama tidak berubah.')
