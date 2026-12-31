"""Penjelasan tindakan perbaikan, perawatan alat, dan perubahan massal atribut produk."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

from .stok import flows, journalled, quantities

# ---------------------------------------------------------------------- perbaikan
describe('repair.order', 'action_validate', 'medium', 'Menyatakan perbaikan ini jadi dikerjakan, dan meminta suku cadangnya disiapkan.', effects=['Stok belum berubah sampai perbaikannya diselesaikan.'],
         undo='Klik “Batal”, lalu “Set ke Rancangan”.')
describe('repair.order', 'action_assign', 'medium', 'Menahan stok suku cadang yang tersedia untuk perbaikan ini.', effects=['Suku cadangnya belum berkurang dari stok.'], undo='Batalkan perbaikannya, atau ubah jumlah suku cadangnya.')
describe('repair.order', 'action_repair_end', 'high', 'Menyelesaikan perbaikan dan mencatat suku cadang yang dipakai di stok.',
         effects=['Suku cadang yang jumlahnya nol dibatalkan.', 'Bila jumlahnya berbeda dari rencana, Anda ditanya dulu.', 'Fakturnya belum dibuat.'],
         undo='Tidak bisa dibatalkan. Suku cadang yang keliru dikoreksi lewat hitung stok.', check='Suku cadang yang benar-benar terpakai dan nomor serinya.', confirm='Ya, Selesaikan Perbaikan')


@facts('repair.order', 'action_repair_end')
def _(repairs):
    env = repairs.env
    moves = repairs.move_ids.filtered(lambda move: move.state not in ('done', 'cancel') and move.quantity > 0)
    return [*flows(env, [(move, move.quantity) for move in moves]),
            env._('Tidak ada suku cadang yang dicatat.') if repairs and not moves else None,
            env._('Jurnal persediaannya langsung direkam.') if journalled(moves) else None]


describe('repair.consumption.warning', 'action_confirm', 'high', 'Menyelesaikan perbaikan dengan suku cadang yang tercatat, walau berbeda dari rencana.', undo='Tidak bisa dibatalkan. Koreksi lewat hitung stok.',
         opens='Tombol di jendela yang muncul saat perbaikan diselesaikan.')
describe('repair.consumption.warning', 'action_set_qty', 'high', 'Mengganti jumlah suku cadang dengan jumlah rencananya, lalu menyelesaikan perbaikan.', undo='Tidak bisa dibatalkan. Koreksi lewat hitung stok.',
         opens='Tombol di jendela yang muncul saat perbaikan diselesaikan.')
describe('repair.order', 'action_repair_cancel', 'high', 'Membatalkan perbaikan ini. Suku cadangnya tidak jadi dipakai.',
         effects=['Stok yang ditahan untuknya dilepas.', 'Bila dibuat dari pesanan penjualan, jumlah jasa perbaikannya di sana menjadi nol.', 'Bila penawarannya sudah disetujui, suku cadang di pesanan tetap; Penjualan mendapat tugas menyesuaikannya.'],
         undo='Klik “Set ke Rancangan”. Jumlah jasa perbaikan di pesanannya perlu diisi lagi.', confirm='Ya, Batalkan Perbaikan')


@facts('repair.order', 'action_repair_cancel')
def _(repairs):
    env = repairs.env
    moves, orders = repairs.move_ids.filtered(lambda move: move.state not in ('done', 'cancel')), repairs.sale_order_id
    return [env._('Suku cadang yang tidak jadi dipakai: %s.', quantities(env, [(move.product_id, move.product_uom_qty, move.uom_id) for move in moves])) if moves else None,
            env._('Pesanan yang terkait: %s.', ', '.join(orders[:5].mapped('name'))) if orders else None]


@asks_when('repair.order', 'action_repair_cancel')
def _(repairs):
    """Perbaikan yang masih draf dan tidak terkait pesanan dibatalkan tanpa ditanya."""
    return repairs.filtered(lambda repair: repair.state != 'draft' or repair.sale_order_id)


describe('repair.order', 'action_repair_cancel_draft', 'medium', 'Mengembalikan perbaikan yang batal menjadi draf supaya bisa dikerjakan lagi.', undo='Klik “Batal”.')
describe('repair.order', 'action_create_sale_order', 'medium', 'Membuat penawaran draf untuk pelanggan, berisi jasa dan suku cadang perbaikan ini.', undo='Batalkan penawarannya.')
describe('repair.order', 'action_create_invoice', 'medium', 'Membuat faktur draf berisi jasa dan suku cadang perbaikan ini. Belum masuk pembukuan.', undo='Hapus fakturnya selama masih draf.')
describe('repair.order', 'action_generate_serial', 'medium', 'Membuat nomor seri baru dan memakainya untuk barang yang diperbaiki.', undo='Pilih nomor lain di perbaikannya.',
         check='Bila barangnya sudah bernomor seri, pilih nomor itu dan jangan membuat yang baru.')

# ---------------------------------------------------------------------- perawatan alat
describe('maintenance.request', 'cancel_equipment_request', 'medium', 'Membatalkan permintaan perawatan ini.', effects=['Bila berulang, jadwal berikutnya tidak dibuat lagi.'],
         undo='Klik “Membuka Kembali Permintaan”. Pengulangannya perlu dinyalakan lagi.')
describe('maintenance.request', 'reset_equipment_request', 'medium', 'Membuka lagi permintaan perawatan dan mengembalikannya ke tahap pertama.', undo='Klik “Batal”, atau geser ke tahap semula.')

# ---------------------------------------------------------------------- atribut produk
describe('update.product.attribute.value', 'action_confirm', 'high', 'Menerapkan nilai atribut ini ke semua produk yang memakai atributnya.',
         effects=['Pilihan “tambahkan” membuat varian baru di produk-produk itu, bila variannya dibuat langsung.', 'Pilihan “harga ekstra” menimpa harga ekstra yang pernah diubah per produk.'],
         undo='Tidak ada tombol pembatal. Koreksinya satu per satu di tiap produk.', opens='Jendela konfirmasi yang menyebut jumlah produknya.')
