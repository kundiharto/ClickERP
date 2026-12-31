"""Penjelasan tombol kiriman langsung dari pemasok ke pelanggan."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('sale.order', 'action_direct_ship', 'medium', 'Menandai barang yang stoknya kurang supaya dikirim pemasok langsung ke pelanggan.',
         undo='Hapus centang kirim langsung di baris pesanan sebelum pesanan dikonfirmasi.')
describe('clickerp.dropship.receive', 'action_shipped', 'medium', 'Mencatat nomor resi kiriman pemasok yang baru berangkat.',
         effects=['Sales diberi kabar di pesanannya.'], undo='Simpan lagi dengan nomor resi yang benar.')
describe('clickerp.dropship.receive', 'action_received', 'high', 'Mencatat barang sudah diterima pelanggan dan menyelesaikan kirimannya.',
         effects=['Jumlah dan nomor seri dicatat sebagai terkirim.', 'Sales diberi kabar di pesanannya.'],
         undo='Tidak bisa dibatalkan. Koreksi lewat retur pengiriman.', check='Jumlah, nomor seri, dan tanggal diterima sudah benar.',
         opens='Jendela isian barang yang diterima.')


# ---------------------------------------------------------------------- akibat tambahan pada tombol bawaan
@facts('sale.order', 'action_confirm')
def _(orders):
    lines = orders.order_line.filtered(lambda line: line.direct_ship and line.product_id)
    return [orders.env._('%s baris dikirim langsung oleh pemasok; PO-nya disiapkan setelah dikonfirmasi.', len(lines))] if lines else []
