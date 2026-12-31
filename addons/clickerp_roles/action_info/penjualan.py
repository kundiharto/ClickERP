"""Penjelasan tindakan penjualan: penawaran, pesanan, uang muka, kupon, dan hadiah."""
from odoo.tools import format_amount

from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

PROJECT_SERVICES = ('task_global_project', 'task_in_project', 'project_only')


def names(products, limit=3):
    """Nama beberapa barang, sisanya cukup jumlahnya."""
    shown = ', '.join(products[:limit].mapped('display_name'))
    return products.env._('%(names)s, dan %(more)s lainnya', names=shown, more=len(products) - limit) if len(products) > limit else shown


def total(records, field='amount_total'):
    """Jumlah nilai per mata uang, supaya rupiah dan valuta asing tidak dijumlahkan."""
    env = records.env
    return ' + '.join(format_amount(env, sum(rows.mapped(field)), currency) for currency, rows in records.grouped('currency_id').items() if currency)


# ---------------------------------------------------------------------- pesanan
describe('sale.order', 'action_confirm', 'high', 'Mengubah penawaran menjadi pesanan jualan yang siap dikerjakan dan ditagih.',
         effects=['Tanggal pesanannya menjadi hari ini, saat tombol ini diklik.', 'Barang yang perlu dikirim diteruskan ke gudang; layanan tidak.',
                  'Fakturnya belum dibuat. Itu langkah tersendiri.'],
         undo='Klik “Batal”, lalu “Tetapkan jadi Penawaran”, selama barangnya belum dikirim.',
         check='Harga, jumlah, termin, dan alamat kirimnya sudah disepakati pelanggan.', confirm='Ya, Konfirmasi Pesanan')


@facts('sale.order', 'action_confirm')
def _(orders):
    env, orders = orders.env, orders.filtered(lambda order: order.state in ('draft', 'sent'))
    lines = orders.order_line.filtered(lambda line: not line.display_type and line.product_id)
    if not lines:
        return []
    goods = lines.filtered(lambda line: line.product_id.type == 'consu' and line.product_uom_qty > 0)
    mails = orders.sale_order_template_id.mail_template_id
    return [
        env._('%(count)s baris barang dan layanan, nilainya %(total)s.', count=len(lines), total=total(orders)),
        env._('Kebutuhan kirimnya diteruskan ke gudang: %s.', names(goods.product_id)) if goods else env._('Tidak ada barang yang perlu dikirim, jadi gudang tidak mendapat tugas kirim.'),
        env._('Proyek atau tugas disiapkan untuk layanannya.') if any(line.product_id.service_tracking in PROJECT_SERVICES for line in lines) else None,
        env._('Email dari templat penawarannya dikirim ke pelanggan.') if mails else None,
        env._('Pesanannya langsung dikunci.') if env['res.groups']._is_feature_enabled('sale.group_auto_done_setting') else None,
    ]


describe('sale.order', 'action_cancel', 'high', 'Membatalkan penawaran atau pesanan ini.',
         effects=['Pengiriman yang belum selesai ikut dibatalkan.', 'Faktur yang masih draf ikut dibatalkan; yang sudah direkam tidak berubah.',
                  'Barang yang sudah dikirim tidak kembali sendiri ke stok.'],
         undo='Klik “Tetapkan jadi Penawaran”, lalu konfirmasi lagi. Pengirimannya dibuat ulang.',
         check='Barang yang sudah terkirim perlu diretur, dan faktur yang sudah direkam perlu nota kredit.', confirm='Ya, Batalkan Pesanan')


@facts('sale.order', 'action_cancel')
def _(orders):
    env = orders.env
    pickings, moves = orders.picking_ids, orders.invoice_ids
    waiting, done = pickings.filtered(lambda p: p.state not in ('done', 'cancel')), pickings.filtered(lambda p: p.state == 'done')
    drafts, posted = moves.filtered(lambda m: m.state == 'draft'), moves.filtered(lambda m: m.state == 'posted')
    return [
        env._('Pengiriman yang ikut dibatalkan: %s.', ', '.join(waiting[:5].mapped('name'))) if waiting else None,
        env._('%s faktur draf ikut dibatalkan.', len(drafts)) if drafts else None,
        env._('Sudah selesai dan tidak ikut dibatalkan: %s.', ', '.join(done[:5].mapped('name'))) if done else None,
        env._('Faktur yang sudah direkam dan tetap berlaku: %s.', ', '.join(posted[:5].mapped('name'))) if posted else None,
    ]


describe('sale.mass.cancel.orders', 'action_mass_cancel', 'high', 'Membatalkan semua pesanan yang tadi dipilih.',
         effects=['Pengiriman yang belum selesai dan faktur yang masih draf ikut dibatalkan.', 'Bila ada satu saja yang terkunci, tidak ada yang dibatalkan.'],
         undo='Buka pesanannya satu per satu, lalu klik “Tetapkan jadi Penawaran”.', opens='Dijalankan dari jendela konfirmasi pembatalan massal.')
describe('sale.order', 'action_draft', 'medium', 'Mengembalikan pesanan yang batal menjadi penawaran supaya bisa diubah.',
         effects=['Tanda tangan pelanggan di penawaran ini dihapus.', 'Bila pernah dikirim ke pelanggan, ia menjadi revisi baru.'],
         undo='Klik “Konfirmasi” untuk menjadikannya pesanan lagi, atau “Batal”.', confirm='Ya, Jadikan Penawaran')


@asks_when('sale.order', 'action_draft')
def _(orders):
    """Hanya bila ada keputusan uang muka yang ikut terhapus."""
    return any(orders.mapped('dp_cancel_decision'))


describe('sale.order', 'action_lock', 'medium', 'Mengunci pesanan supaya isinya tidak berubah. Mengirim dan menagih tetap bisa.',
         effects=['Pesanan yang terkunci juga tidak bisa dibatalkan.'], undo='Klik “Buka” (Manajer Penjualan).')
describe('sale.order', 'action_unlock', 'medium', 'Membuka kunci pesanan supaya bisa diubah atau dibatalkan lagi.', undo='Klik “Kunci” bila tombolnya tersedia.')
describe('sale.order', 'action_reopen_order', 'medium', 'Membuka lagi penagihan pesanan yang tadinya ditutup, sehingga sisanya bisa difakturkan.',
         effects=['Pembukaan ini dicatat di riwayat pesanan.'], undo='Tutup lagi penagihannya dari pesanan yang sama.')
describe('sale.order.discount', 'action_apply_discount', 'medium', 'Memasang diskon yang dipilih ke pesanan ini.',
         effects=['Diskon per baris menimpa persen diskon yang sudah ada di tiap baris.', 'Jenis diskon lainnya menambah baris potongan sendiri.'],
         undo='Ubah persen diskon di barisnya, atau hapus baris potongannya.')
describe('sale.advance.payment.inv', 'create_invoices', 'medium', 'Membuat faktur draf untuk pesanan ini. Belum masuk pembukuan.',
         effects=['Untuk uang muka, baris uang mukanya juga ditambahkan ke pesanan.'], undo='Hapus fakturnya selama masih draf.',
         check='Pilihannya sudah benar: faktur biasa, atau uang muka beserta besarnya.')

# ---------------------------------------------------------------------- kartu yang baru ditahan
describe(['sale.order', 'account.move'], 'payment_action_capture', 'high', 'Menarik uang pelanggan yang baru ditahan oleh penyedia pembayaran.',
         effects=['Permintaannya langsung dikirim ke penyedia pembayaran.'], undo='Tidak bisa dibatalkan dari sini. Uangnya hanya bisa dikembalikan lewat “Pengembalian Dana” di pembayarannya.',
         confirm='Ya, Tarik Pembayaran')
describe(['sale.order', 'account.move'], 'payment_action_void', 'critical', 'Melepas uang pelanggan yang baru ditahan, tanpa menariknya.',
         effects=['Permintaannya langsung dikirim ke penyedia pembayaran.'], undo='Tidak bisa dibatalkan. Pelanggan harus membayar ulang.', confirm='Ya, Batalkan Penahanan Dana')


@facts('sale.order', 'payment_action_capture', 'payment_action_void')
def _(orders):
    held = orders.sudo().authorized_transaction_ids
    return [orders.env._('Uang yang ditahan: %s.', total(held, 'amount'))] if held else []


@facts('account.move', 'payment_action_capture', 'payment_action_void')
def _(moves):
    held = moves.sudo().authorized_transaction_ids
    return [moves.env._('Uang yang ditahan: %s.', total(held, 'amount'))] if held else []


# ---------------------------------------------------------------------- kupon dan hadiah
describe('sale.loyalty.coupon.wizard', 'action_apply', 'medium', 'Memasang kode kupon ke pesanan, lalu menampilkan hadiah yang bisa dipilih.', undo='Hapus baris hadiahnya dari pesanan.')
describe('sale.loyalty.reward.wizard', 'action_apply', 'medium', 'Menambahkan hadiah yang dipilih sebagai baris di pesanan.', undo='Hapus baris hadiahnya dari pesanan.')
describe('sale.loyalty.reward.wizard', 'action_cancel', 'low', 'Menutup jendela tanpa memakai hadiah. Kupon untuk pesanan ini yang tidak terpakai dihapus.')
describe('sale.order', 'action_open_reward_wizard', 'medium', 'Menghitung ulang promo pesanan. Bila hadiahnya hanya satu, langsung dipasang; bila lebih, Anda memilihnya.',
         undo='Hapus baris hadiahnya dari pesanan.')
describe('loyalty.card.update.balance', 'action_update_card_point', 'medium', 'Mengubah saldo kartu menjadi saldo baru. Selisihnya dicatat di riwayat kartu.',
         undo='Buka jendela ini lagi, lalu isi saldo yang benar.')
describe('loyalty.generate.wizard', 'generate_coupons', 'medium', 'Membuat kupon atau kartu sebanyak yang ditulis.',
         effects=['Bila programnya punya email saat kupon dibuat, email itu dikirim ke setiap pelanggan yang dipilih.'],
         undo='Arsipkan kupon yang belum dipakai. Email yang sudah terkirim tidak bisa ditarik.', check='Jumlah dan daftar pelanggannya.')

# ---------------------------------------------------------------------- dari peluang dan pengeluaran
describe('crm.quotation.partner', 'action_apply', 'medium', 'Memasangkan pelanggan ke peluang ini, lalu membuka penawaran baru.',
         effects=['Bila memilih membuat baru, pelanggannya ditambahkan ke daftar kontak.'], undo='Ganti pelanggannya di peluang.')
describe('expense.attachment.selection.wizard', 'action_import_attachments', 'medium', 'Menyalin struk yang dipilih dari pengeluaran ke catatan pesanan ini.',
         undo='Hapus lampirannya dari pesanan. Struk aslinya tetap ada di pengeluaran.')
