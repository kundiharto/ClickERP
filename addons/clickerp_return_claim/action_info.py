"""Penjelasan tombol Retur dan Klaim."""
from odoo.addons.clickerp_guide.action_info import describe

EXISTS = 'Bila dokumennya sudah ada, dokumen itu yang dibuka.'
describe('clickerp.helpdesk.ticket', 'action_return_case', 'medium', 'Membuka kasus retur untuk tiket ini; dibuat satu kali bila belum ada.',
         effects=['Kasusnya diisi dari barang, pengiriman, dan uraian tiket.'], undo='Kasusnya tidak bisa dibuang dari tiket ini; isinya masih bisa diubah.')
describe('clickerp.quality.alert', 'action_customer_return', 'medium', 'Menyiapkan transfer retur dari pelanggan sebanyak jumlah bermasalah.',
         effects=['Transfernya langsung dikonfirmasi; stok baru bergeser setelah divalidasi Gudang.', EXISTS], undo='Batalkan transfernya selama belum divalidasi.')
describe('clickerp.quality.alert', 'action_vendor_return', 'medium', 'Menyiapkan transfer retur ke pemasok sebanyak jumlah bermasalah.',
         effects=['Transfernya dikonfirmasi dan stoknya dipesankan, termasuk yang di karantina.', 'Stok baru berkurang setelah divalidasi Gudang.', EXISTS],
         undo='Batalkan transfernya selama belum divalidasi.')
describe('clickerp.quality.alert', 'action_customer_refund', 'medium', 'Membuat draf nota kredit pelanggan untuk barang bermasalah. Belum diposting.',
         effects=['Harga, diskon, dan pajaknya mengikuti faktur asal.', EXISTS], undo='Drafnya bisa dibatalkan atau dihapus sebelum diposting.')
describe('clickerp.quality.alert', 'action_vendor_refund', 'medium', 'Membuat draf nota kredit pemasok untuk barang bermasalah. Belum diposting.',
         effects=['Harga, diskon, dan pajaknya mengikuti tagihan asal.', EXISTS], undo='Drafnya bisa dibatalkan atau dihapus sebelum diposting.')
describe('clickerp.quality.alert', 'action_claim_sent', 'medium', 'Mencatat bahwa klaim sudah diajukan ke pemasok hari ini. Tidak mengirim email.',
         undo='Lanjutkan dengan “Disetujui Pemasok” atau “Ditolak Pemasok”; tidak ada tombol untuk kembali ke belum diajukan.')
describe('clickerp.quality.alert', 'action_claim_accepted', 'medium', 'Mencatat bahwa pemasok menyetujui klaim ini.', undo='Tidak ada tombol untuk mengubahnya kembali.')
describe('clickerp.quality.alert', 'action_claim_rejected', 'medium', 'Mencatat bahwa pemasok menolak klaim ini.',
         check='Isi alasannya di “Catatan Klaim”.', undo='Klik “Sudah Diajukan” bila klaimnya diajukan lagi.')
describe('clickerp.quality.alert', 'action_claim_skip', 'medium', 'Mencatat bahwa barang ini tidak diklaim ke pemasok.',
         check='Isi alasannya di “Catatan Klaim”.', undo='Klik “Sudah Diajukan” bila kemudian diklaim.')
