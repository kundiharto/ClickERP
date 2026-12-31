"""Penjelasan tombol jaminan tender."""
from odoo.addons.clickerp_guide.action_info import describe

M = 'clickerp.tender.bond'
UNDO = 'Manajer Penjualan atau Keuangan bisa mengklik “Kembalikan Status”.'
describe(M, 'action_activate', 'medium', 'Menyatakan jaminan berlaku dan mulai mengingatkan masa berlakunya.',
         undo='Tidak ada tombol untuk kembali ke draf.', check='Nilai, tanggal, penerbit, dan nomornya sudah benar.')
describe(M, 'action_release', 'medium', 'Menandai jaminan boleh ditarik dan mengingatkan untuk memintanya kembali.', undo=UNDO)
describe(M, 'action_returned', 'medium', 'Mencatat jaminan asli sudah diterima kembali.', effects=['Pengingatnya dihentikan.'], undo=UNDO,
         confirm='Ya, Jaminan Sudah Kembali')
describe(M, 'action_claimed', 'medium', 'Mencatat bahwa pemilik pekerjaan mencairkan jaminan ini.', effects=['Orang yang menangani dan Keuangan diberi tahu.'],
         undo=UNDO, confirm='Ya, Jaminan Dicairkan')
describe(M, 'action_undo', 'medium', 'Mengembalikan status jaminan ke sebelumnya bila salah klik.',
         undo='Tandai lagi dengan tombol yang sesuai.', check='Jurnal pengembalian yang sudah disiapkan harus dibatalkan lebih dulu.')
describe(M, 'action_book_out', 'medium', 'Menyiapkan draf jurnal biaya dan setoran jaminan untuk diperiksa Keuangan.',
         effects=['Draf yang sudah ada hanya dibuka lagi.'], undo='Selama draf, jurnalnya bisa dibatalkan atau dihapus.')
describe(M, 'action_book_back', 'medium', 'Menyiapkan draf jurnal uang jaminan yang kembali.',
         effects=['Draf yang sudah ada hanya dibuka lagi.'], undo='Selama draf, jurnalnya bisa dibatalkan atau dihapus.')
describe(M, 'action_book_claim', 'medium', 'Menyiapkan draf jurnal kerugian atas jaminan yang dicairkan.',
         effects=['Draf yang sudah ada hanya dibuka lagi.'], undo='Selama draf, jurnalnya bisa dibatalkan atau dihapus.')
describe(M, 'action_money_back', 'medium', 'Menandai uang jaminan sudah kembali tanpa membuat jurnal.',
         effects=['Draf jurnal setoran yang belum diposting dibatalkan.'],
         undo='Penandaan hanya terhapus bila status “Sudah Dikembalikan” dibatalkan lewat “Kembalikan Status”.', confirm='Ya, Uang Sudah Kembali')
describe('clickerp.tender.bond.extend', 'action_confirm', 'medium', 'Memperpanjang masa berlaku jaminan sampai tanggal baru.',
         effects=['Tanggal lama tetap tersimpan di riwayat.'], undo='Tidak bisa dibatalkan; lewat “Perpanjang” tanggalnya hanya bisa dimajukan lagi.')
