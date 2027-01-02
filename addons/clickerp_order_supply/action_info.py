"""Penjelasan tombol pemenuhan pesanan: kebutuhan, stok, dan packing list."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.supply.need', 'action_create_rfq', 'medium', 'Membuat draf permintaan pembelian per pemasok untuk barang yang kurang.',
         effects=['Barang yang sama digabung dalam satu baris.', 'Barang tanpa pemasok ditanyakan dulu sebelum ada yang dibuat.'],
         undo='Klik “Batal” di draf pembeliannya; barangnya kembali ke Kebutuhan Pesanan.')
describe('clickerp.supply.vendor', 'action_apply', 'medium', 'Membuat draf permintaan pembelian ke pemasok yang Anda pilih.',
         effects=['Data produk tidak diubah.'], undo='Klik “Batal” di draf pembeliannya.')
describe('clickerp.supply.release', 'action_take_from_stock', 'medium', 'Memakai stok yang ada sekarang untuk pesanan ini, sehingga tidak perlu menunggu PO.',
         effects=['Kaitan ke PO dilepas; barang dari PO nanti menjadi stok biasa.'],
         undo='Reservasinya bisa dilepas dari dokumen pengiriman, tetapi kaitan ke PO tidak dipasang kembali otomatis.')
describe('clickerp.supply.backfill', 'action_apply', 'medium', 'Mengaitkan PO yang sedang berjalan ke pesanan pelanggan yang dicentang.',
         effects=['Perkiraan siap pesanannya dihitung ulang.'], undo='Tidak ada tombol untuk melepas kaitan; kaitan lepas bila PO-nya dibatalkan.',
         check='Hanya baris yang benar yang dicentang.')
describe('clickerp.packing.build', 'action_apply', 'medium', 'Menyimpan packing list berisi barang dan jumlah yang dikirim pemasok.',
         effects=['Perubahan jumlah dicatat di riwayatnya.'], undo='Ubah lewat “Ubah Isi” atau batalkan lewat “Batalkan” selama belum diterima.')
describe('stock.picking.batch', 'action_packing_cancel', 'medium', 'Membatalkan packing list; barangnya kembali menunggu di PO masing-masing.',
         effects=['Jadwalnya kembali mengikuti PO.'], undo='Tidak bisa dibuka lagi. Buat packing list baru dengan “Buat Packing List”.',
         confirm='Ya, Batalkan Packing List')

describe('clickerp.price.check', 'action_same', 'medium', 'Menjawab bahwa harganya tetap dan memperpanjang masa berlakunya.',
         effects=['Produknya bisa ditawarkan lagi.', 'Semua yang bertanya dikabari.'], undo='Ganti tanggal “Harga Berlaku Sampai” di produknya.', check='“Berlaku Sampai” sudah sesuai jawaban pemasok.')
describe('clickerp.price.check', 'action_changed', 'medium', 'Mencatat harga beli baru dari pemasok.',
         effects=['Harga lama tetap tersimpan sebagai riwayat.', 'Harga jualnya menunggu ditetapkan.'], undo='Ubah barisnya di tab Pembelian produk.', check='Harga, mata uang, dan pemasoknya sudah benar.')
describe('clickerp.price.check', 'action_set_price', 'high', 'Menetapkan harga jual baru untuk produk ini.',
         effects=['Harga di produk berganti dan produknya bisa ditawarkan.', 'Draf penawaran yang bertanya ikut memakai harga baru bila harganya belum diubah orang.', 'Semua yang bertanya dikabari.'],
         undo='Ganti harganya lagi di produk.', check='Harga Jual Baru dan Harga Terendah sudah benar.', confirm='Ya, Tetapkan Harga')
describe('clickerp.price.check', 'action_wait', 'low', 'Mengisi sampai kapan jawaban pemasok ditunggu.')
describe('clickerp.price.check', 'action_refuse', 'low', 'Mengisi alasan barang ini tidak bisa ditawarkan.')
describe('clickerp.price.check', 'action_withdraw', 'medium', 'Menarik pertanyaan Anda; pertanyaan orang lain tetap berjalan.', undo='Tanyakan lagi lewat “Cek Harga”.')
describe('clickerp.price.check.answer', 'action_apply', 'medium', 'Menyimpan jawabannya dan mengabari semua yang bertanya.', undo='Yang menunggu pemasok bisa dijawab kapan saja. Yang tidak bisa harus ditanyakan ulang.')
describe(['product.template', 'product.product', 'pi.inquiry', 'sale.order'], 'action_price_check', 'medium', 'Menanyakan harga terbaru barang yang harganya lewat masa berlaku ke Pembelian.',
         effects=['Barang yang sudah ditanyakan orang lain digabung, tidak ditanyakan dua kali.', 'Anda dikabari begitu dijawab.'], undo='Buka Cek Harga, lalu klik “Tarik Pertanyaan”.')


# ---------------------------------------------------------------------- akibat tambahan pada tombol bawaan
@facts('purchase.order', 'button_cancel')
def _(orders):
    lines = orders.sudo().filtered(lambda order: order.state == 'purchase').order_line
    waiting = lines.move_ids.filtered(lambda move: move.state != 'done').move_dest_ids.filtered(lambda move: move.sale_line_id and move.state not in ('done', 'cancel'))
    sales = waiting.sale_line_id.order_id
    return [orders.env._('Barangnya ditunggu pesanan %s, dan akan kembali ke Kebutuhan Pesanan.', ', '.join(sales[:5].mapped('name')))] if sales else []
