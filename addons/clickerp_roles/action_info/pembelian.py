"""Penjelasan tindakan pembelian: permintaan harga, PO, dan mencocokkan tagihan."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

from .penjualan import names, total


def ordered(orders):
    """Barang dan layanan apa, berapa nilainya, dan apakah gudang ikut menunggu."""
    env, lines = orders.env, orders.order_line.filtered(lambda line: not line.display_type and line.product_id)
    if not lines:
        return []
    goods = lines.filtered(lambda line: line.product_id.type == 'consu').product_id
    return [
        env._('%(count)s baris dari %(vendor)s, nilainya %(total)s.', count=len(lines), vendor=names(orders.partner_id), total=total(orders)),
        env._('Penerimaan barang disiapkan di gudang untuk %s.', names(goods)) if goods else env._('Tidak ada barang, jadi tidak ada penerimaan di gudang.'),
    ]


describe('purchase.order', 'button_confirm', 'high', 'Menjadikan permintaan harga ini PO resmi.',
         effects=['Bila nilainya perlu persetujuan manajer, PO menunggu disetujui dan penerimaannya belum dibuat.', 'Tagihan pemasoknya belum dibuat.',
                  'PO tidak terkirim sendiri ke pemasok; untuk itu ada tombol “Kirim PO”.'],
         undo='Klik “Batal”, lalu “Set ke Rancangan”, selama tagihannya belum direkam.', check='Harga, jumlah, tanggal tiba, dan pemasoknya.', confirm='Ya, Konfirmasi PO')


@facts('purchase.order', 'button_confirm')
def _(orders):
    orders = orders.filtered(lambda order: order.state in ('draft', 'sent'))
    waiting = orders.filtered(lambda order: not order._approval_allowed())
    env, ready = orders.env, orders - waiting
    return [*ordered(ready), env._('Menunggu persetujuan manajer dulu: %(names)s, nilainya %(total)s.', names=', '.join(waiting[:5].mapped('name')), total=total(waiting)) if waiting else None]


describe('purchase.order', 'button_approve', 'high', 'Menyetujui PO sehingga pembeliannya resmi berjalan.',
         effects=['Tanggal persetujuannya dicatat.', 'Barangnya mulai ditunggu di gudang; layanan tidak.', 'Bila PO diatur terkunci sesudah disetujui, isinya tidak bisa diubah lagi.'],
         undo='Klik “Batal” selama tagihannya belum direkam. PO yang terkunci dibuka dulu dengan “Buka”.', check='Nilai, pemasok, dan kebutuhannya.', confirm='Ya, Setujui PO')


@facts('purchase.order', 'button_approve')
def _(orders):
    return ordered(orders.filtered(lambda order: order._approval_allowed()))


describe('purchase.order', 'button_cancel', 'high', 'Membatalkan permintaan harga atau PO ini.',
         effects=['Penerimaan yang belum selesai ikut dibatalkan.', 'Barang yang sudah diterima tetap di stok.', 'PO yang tagihannya sudah direkam tidak bisa dibatalkan.',
                  'Pemasok tidak diberi tahu otomatis.'],
         undo='Klik “Set ke Rancangan”, lalu konfirmasi lagi. PO dari barang titipan pemasok harus dibuat baru.', confirm='Ya, Batalkan PO')


@facts('purchase.order', 'button_cancel')
def _(orders):
    env, pickings = orders.env, orders.picking_ids
    waiting, done = pickings.filtered(lambda p: p.state not in ('done', 'cancel')), pickings.filtered(lambda p: p.state == 'done')
    return [
        env._('Penerimaan yang ikut dibatalkan: %s.', ', '.join(waiting[:5].mapped('name'))) if waiting else None,
        env._('Sudah diterima dan tetap di stok: %s.', ', '.join(done[:5].mapped('name'))) if done else None,
    ]


@asks_when('purchase.order', 'button_cancel')
def _(orders):
    """Permintaan harga yang belum jadi PO dibatalkan tanpa ditanya; membukanya lagi cukup satu klik."""
    return orders.filtered(lambda order: order.state not in ('draft', 'sent'))


describe('purchase.order', 'button_draft', 'medium', 'Mengembalikan PO yang batal menjadi draf supaya bisa diubah dan dipesan lagi.', undo='Klik “Konfirmasi Order” atau “Batal”.')
describe('purchase.order', 'button_lock', 'medium', 'Mengunci PO supaya isinya tidak berubah dan tidak bisa dibatalkan.', undo='Klik “Buka” (Manajer Pembelian).')
describe('purchase.order', 'button_unlock', 'medium', 'Membuka kunci PO supaya bisa diubah atau dibatalkan lagi.', undo='Klik “Kunci” bila tombolnya tersedia.')
describe('purchase.order', 'action_acknowledge', 'medium', 'Menandai bahwa pemasok sudah menerima dan menyanggupi PO ini.', undo='Tidak bisa dibatalkan, tetapi tanda ini hanya keterangan dan tidak mengubah pesanannya.')
describe('purchase.order', 'action_receive', 'medium', 'Mencatat semua baris PO sudah diterima penuh, sesuai jumlah yang dipesan.',
         effects=['Hanya untuk PO yang jumlah terimanya dicatat dengan tangan, misalnya layanan. Stok tidak berubah.'], undo='Ubah angka diterimanya di baris PO.')
describe('purchase.order', 'action_create_invoice', 'medium', 'Membuat tagihan pemasok berstatus draf dari PO ini. Belum masuk pembukuan.',
         effects=['Beberapa PO dari pemasok dan mata uang yang sama digabung menjadi satu tagihan.'], undo='Hapus tagihannya selama masih draf.')
describe('purchase.order', 'button_reset_date_order', 'medium', 'Mengganti tanggal pesan menjadi hari ini, lalu menghitung ulang perkiraan tiba tiap baris.', undo='Isi lagi tanggal yang benar di PO.')
describe('bill.to.po.wizard', 'action_add_to_po', 'medium', 'Menambahkan baris tagihan yang dipilih ke PO, atau ke PO baru bila belum dipilih.',
         effects=['PO itu langsung dikonfirmasi.', 'Baris tagihannya ditautkan ke baris PO tersebut.'], undo='Batalkan PO-nya, atau hapus barisnya dan tautannya.')
describe('bill.to.po.wizard', 'action_add_downpayment', 'medium', 'Mencatat baris tagihan yang dipilih sebagai uang muka di PO, atau di PO baru bila belum dipilih.',
         undo='Hapus baris uang mukanya dari PO.')
describe('product.supplierinfo', 'action_set_supplier', 'medium', 'Memakai pemasok ini untuk pengisian ulang stok barang tersebut.',
         effects=['Jumlah pesannya dinaikkan bila di bawah pesanan minimum pemasok.'], undo='Pilih pemasok lain dengan tombol yang sama.')
