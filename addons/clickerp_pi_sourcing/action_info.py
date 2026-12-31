"""Penjelasan tombol kutipan pemasok, analisis biaya, discovery, dan profil pemasok."""
from odoo.addons.clickerp_guide.action_info import describe, facts

_CANCEL_APPROVAL = 'Selama belum diputuskan, klik “Buka Persetujuan” lalu “Batalkan”.'
_DELETE_QUOTE = 'Selama belum diverifikasi, kutipan barunya dapat dihapus.'

describe('pi.cost.analysis', 'action_submit', 'medium', 'Mengajukan analisis biaya ini untuk disetujui Finance.',
         effects=['Permintaan persetujuan dibuat untuk penyetujunya.'], undo=_CANCEL_APPROVAL,
         check='Kurs, komponen biaya, dan tanggal berlakunya.')
describe('pi.cost.analysis', 'action_copy_last_components', 'medium', 'Menyalin komponen biaya dari analisis terakhir ke analisis yang masih kosong ini.',
         effects=['Analisis dari pemasok yang sama didahulukan.'],
         undo='Hapus atau ubah baris komponennya selama masih draf.', check='Nominal dan tarif yang tersalin.')
describe('pi.cost.analysis', 'action_new_analysis', 'medium', 'Membuat salinan draf dari analisis yang terkunci, atau membuka draf yang sudah ada.',
         effects=['Analisis yang lama tidak berubah.'], undo='Selama masih draf, salinannya dapat dihapus.')
describe('pi.cost.to.version', 'action_create', 'medium', 'Membuat versi penawaran draf dari analisis biaya yang disetujui.',
         effects=['Masa berlaku dari kutipan dan analisisnya ikut dibuat.', 'Harga belum berlaku sampai diajukan dan disetujui.'],
         undo='Draf yang belum pernah diajukan dapat dihapus.')

describe('pi.supplier.quotation', 'action_verify', 'medium', 'Menyatakan harga kutipan ini sudah dicek dan boleh dipakai sebagai harga beli.',
         effects=['Harga beli produk diperbarui dari kutipan ini.',
                  'Bila ini revisi, kutipan lamanya digantikan.'],
         undo='Klik “Tarik” setelah mengisi alasan penarikan.', check='Harga, masa berlaku, dan produk tiap baris.')
describe('pi.supplier.quotation', 'action_withdraw', 'high', 'Menarik kutipan pemasok karena harganya tidak berlaku lagi.',
         effects=['Harga beli dari kutipan ini ditutup.',
                  'Versi penawaran yang memakainya diminta diperiksa ulang.'],
         undo='Tidak bisa dibatalkan. Catat harga baru dengan “Duplikat & Ubah”.',
         check='Alasan penarikan harus sudah diisi.', confirm='Ya, Tarik Kutipan')
describe('pi.supplier.quotation', 'action_revise', 'medium', 'Membuat revisi kutipan ini, atau membuka revisi yang sudah ada.',
         effects=['Kutipan lama baru digantikan setelah revisinya diverifikasi.'], undo=_DELETE_QUOTE)
describe('pi.supplier.quotation', 'action_duplicate_modify', 'medium', 'Membuat kutipan baru dari pemasok yang sama dengan baris dan syarat tersalin.',
         effects=['Masa berlakunya digeser mulai hari ini.', 'Kutipan lama tidak berubah.'], undo=_DELETE_QUOTE,
         check='Harga masih harga lama; sesuaikan sebelum verifikasi.')
describe('pi.supplier.quotation', 'action_create_purchase_order', 'medium',
         'Membuat permintaan pembelian dari kutipan ini, atau membuka yang belum dikonfirmasi.',
         undo='Permintaan yang belum dikonfirmasi dapat dibatalkan di dokumennya.')
describe('pi.supplier.quotation.line', 'action_create_analysis', 'medium', 'Membuat analisis biaya draf dari baris ini, atau membuka yang sudah ada.',
         effects=['Lampiran kutipannya ikut disalin.'], undo='Selama masih draf, analisisnya dapat dihapus.')
describe('pi.quotation.extract', 'action_extract', 'medium', 'Meminta AI menyusun baris harga draf dari teks yang ditempel.',
         effects=['Baris yang sudah ada tidak digandakan.'], undo='Ubah atau hapus barisnya selama kutipan belum diverifikasi.',
         check='Semua angka harus dicocokkan dengan dokumen pemasok.')

describe('sale.order', 'action_pi_keep_price', 'medium', 'Memutuskan harga penawaran tetap walau modalnya naik.',
         effects=['Peringatan modal naik dihilangkan dan keputusannya dicatat di riwayat penawaran.'],
         undo='Peringatannya tidak bisa dipanggil lagi; harga baris tetap dapat diubah di penawaran.')

describe('pi.supplier.exception.request', 'action_send', 'medium', 'Meminta izin memesan ke pemasok yang belum memenuhi syarat.',
         effects=['Bila Anda sendiri berhak memutuskan, izinnya langsung disetujui; selain itu menunggu persetujuan.'],
         undo='Permintaan yang masih menunggu dapat dibatalkan dari persetujuannya.')
describe('pi.sourcing.settings', 'action_save', 'medium', 'Menyimpan pengaturan sourcing untuk seluruh pengguna.',
         undo='Ubah nilainya lalu simpan lagi.')

describe(['product.template', 'product.product'], 'action_pi_request_commercial_evaluation', 'medium',
         'Membuka evaluasi komersial yang menunggu; bila belum ada, dibuat yang baru.',
         effects=['Bila hasilnya gagal, produk tidak dapat disetujui.'],
         undo='Evaluasi yang belum diputuskan dapat dihapus oleh Admin Produk.')

describe('pi.discovery.request', 'action_start_search', 'medium', 'Menandai pencarian produk ini sedang dikerjakan.',
         effects=['Bila belum ada penanggung jawab, Anda yang dicatat.'],
         undo='Tidak bisa kembali ke Baru. Pencarian dapat ditutup dengan “Batalkan”.')
describe('pi.discovery.request', 'action_candidates_found', 'medium', 'Menandai kandidat produk sudah ditemukan.',
         undo='Tidak bisa kembali ke tahap pencarian; kandidat tetap dapat ditambah.')
describe('pi.discovery.request', 'action_start_verification', 'medium', 'Meminta verifikasi teknis untuk semua kandidat yang belum ditolak.',
         effects=['Kandidat yang sudah punya verifikasi menunggu tidak dibuatkan lagi.'],
         undo='Tidak bisa kembali ke tahap sebelumnya. Pencarian dapat ditutup dengan “Batalkan”.')
_CLOSED = 'Tidak bisa dibuka lagi. Buat permintaan discovery baru bila perlu.'
describe('pi.discovery.request', 'action_resolve', 'high', 'Menutup pencarian dengan kandidat terpilih sebagai hasilnya.',
         effects=['Tugas terkait ditutup sebagai selesai.',
                  'Inquiry yang menunggu, bila ada, dicocokkan ulang dan penanggung jawabnya dikabari.'],
         undo=_CLOSED, confirm='Ya, Selesaikan Pencarian')
describe('pi.discovery.request', 'action_cannot_fulfill', 'high', 'Menutup pencarian karena kebutuhannya tidak bisa dipenuhi.',
         effects=['Tugas terkait ditutup.', 'Inquiry yang menunggu, bila ada, ditandai tidak bisa dipenuhi.'],
         undo=_CLOSED, check='Alasannya sudah ditulis di Catatan Hasil.', confirm='Ya, Tandai Tidak Terpenuhi')
describe('pi.discovery.request', 'action_cancel', 'high', 'Membatalkan pencarian produk ini.',
         effects=['Tugas terkait ditutup sebagai batal.', 'Penanggung jawab inquiry yang menunggu, bila ada, dikabari.'],
         undo=_CLOSED, check='Alasannya sudah ditulis di Catatan Hasil.', confirm='Ya, Batalkan Pencarian')
describe('pi.discovery.option', 'action_request_technical', 'medium', 'Meminta verifikasi teknis untuk kandidat ini.',
         effects=['Bila sudah ada yang menunggu, tidak dibuat lagi.'],
         undo='Permintaan yang belum diputuskan dapat dihapus oleh Admin Produk.')
describe('pi.discovery.option', 'action_select', 'medium', 'Menandai kandidat ini sebagai yang terpilih.',
         effects=['Kandidat terpilih sebelumnya kembali menjadi dipertimbangkan.'], undo='Klik “Pilih” pada kandidat lain.')

describe('pi.supplier.profile', 'action_start_review', 'medium', 'Memulai tinjauan pemasok dan menyiapkan daftar periksa verifikasinya.',
         effects=['Status menjadi “Ditinjau”.'],
         undo='Tidak ada tombol untuk kembali ke status sebelumnya.')
describe('pi.supplier.profile', 'action_submit_approval', 'medium', 'Mengajukan pemasok yang lulus verifikasi untuk disetujui.',
         effects=['Permintaan persetujuan dibuat untuk penyetujunya.'], undo=_CANCEL_APPROVAL)
describe('pi.supplier.suspend', 'action_suspend', 'medium', 'Menangguhkan pemasok ini dengan alasan yang Anda tulis.',
         effects=['Statusnya menjadi “Ditangguhkan” dan alasannya dicatat.'],
         undo='Klik “Mulai Tinjauan” di profilnya, lalu verifikasi dan ajukan persetujuan lagi.')


@facts('pi.discovery.request', 'action_resolve', 'action_cannot_fulfill', 'action_cancel')
def _(requests):
    count = len(requests.origin_ids)
    return [requests.env._('%s kebutuhan asal menunggu hasil pencarian ini.', count)] if count else []
