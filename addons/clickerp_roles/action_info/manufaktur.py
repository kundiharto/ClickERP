"""Penjelasan tindakan manufaktur: perintah produksi, operasi kerja, resep barang, dan bongkar ulang."""
from odoo.addons.clickerp_guide.action_info import describe, facts

from .stok import journalled, quantities

WINDOW = 'Tombol di jendela yang muncul saat produksi diselesaikan.'

# ---------------------------------------------------------------------- perintah produksi
describe('mrp.production', 'action_confirm', 'medium', 'Menyatakan produksi ini jadi dikerjakan, dan meminta komponennya disiapkan.',
         effects=['Komponen yang diatur dibuat atau dibeli sesuai pesanan ikut diminta.', 'Stok belum berubah sampai produksinya diselesaikan.'],
         undo='Klik “Batal”, lalu “Reset ke Draft” (Manajer Manufaktur).', check='Jumlah, resep, dan komponennya.')
describe('mrp.production', 'action_assign', 'medium', 'Menahan stok komponen yang tersedia untuk produksi ini.', effects=['Komponennya belum berkurang dari stok.'], undo='Batalkan reservasinya di menu Tindakan produksi ini.')
describe('mrp.production', 'action_start', 'medium', 'Menandai produksi mulai dikerjakan. Stok belum berubah.', undo='Klik “Batal”, lalu “Reset ke Draft” (Manajer Manufaktur).')
describe('mrp.production', 'button_mark_done', 'high', 'Menyelesaikan produksi: barang jadinya masuk stok, komponennya keluar dari stok.',
         effects=['Operasi kerja yang belum selesai ikut diselesaikan.', 'Bila jumlah atau komponennya berbeda dari rencana, Anda bisa ditanya dulu.', 'Nomor lot atau seri yang belum diisi dibuatkan otomatis, kecuali diwajibkan diisi sendiri.'],
         undo='Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur). Stok dan jurnalnya dikembalikan.', check='Jumlah jadi, komponen yang terpakai, dan nomor serinya.', confirm='Ya, Selesaikan Produksi')


@facts('mrp.production', 'button_mark_done')
def _(orders):
    env, orders = orders.env, orders.filtered(lambda order: order.state not in ('done', 'cancel'))
    made, used, short = [], [], orders.browse()
    for order in orders:
        left = order.product_qty - order.qty_produced
        qty = (order.qty_producing - order.qty_produced) if order.qty_producing else left
        made.append((order.product_id, qty, order.uom_id))
        if order.uom_id.compare(qty, left) < 0:
            short |= order
        for move in order.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')):
            used.append((move.product_id, move.quantity if order.qty_producing else move.product_uom_qty, move.uom_id))
    made, used = [row for row in made if row[1] > 0], [row for row in used if row[1] > 0]
    rules = set(short.picking_type_id.mapped('create_backorder'))
    return [
        env._('Masuk ke stok: %s.', quantities(env, made)) if made else None,
        env._('Komponen yang dipakai: %s.', quantities(env, used)) if used else env._('Tidak ada komponen yang dipakai, jadi hanya barang jadinya yang dicatat.') if made else None,
        env._('Jumlahnya kurang dari rencana. Sisanya dibuatkan produksi susulan.') if rules == {'always'}
        else env._('Jumlahnya kurang dari rencana. Setelah ini Anda ditanya apakah sisanya dilanjutkan.') if 'ask' in rules
        else env._('Jumlahnya kurang dari rencana. Sisanya tidak dilanjutkan.') if rules == {'never'} else None,
        env._('Jurnal persediaannya langsung direkam.') if journalled((orders.move_raw_ids | orders.move_finished_ids).filtered(lambda move: move.state not in ('done', 'cancel'))) else None,
    ]


describe('mrp.production', 'action_cancel', 'high', 'Membatalkan produksi ini. Barangnya tidak jadi dibuat.',
         effects=['Komponen yang ditahan untuknya dilepas.', 'Operasi kerja dan transfer komponennya yang belum selesai ikut dibatalkan.', 'Komponen yang sudah telanjur dipakai tidak kembali sendiri ke stok.'],
         undo='Klik “Reset ke Draft” (Manajer Manufaktur), lalu konfirmasi lagi. Catatan waktu kerjanya terhapus.', confirm='Ya, Batalkan Produksi')


@facts('mrp.production', 'action_cancel')
def _(orders):
    env, orders = orders.env, orders.filtered(lambda order: order.state not in ('done', 'cancel'))
    used = orders.move_raw_ids.filtered(lambda move: move.state == 'done')
    pickings = orders.picking_ids.filtered(lambda picking: picking.state not in ('done', 'cancel'))
    return [
        env._('Yang tidak jadi dibuat: %s.', quantities(env, [(order.product_id, order.product_qty, order.uom_id) for order in orders])) if orders else None,
        env._('Komponen yang sudah telanjur dipakai: %s.', quantities(env, [(move.product_id, move.quantity, move.uom_id) for move in used])) if used else None,
        env._('Transfer yang terkait: %s.', ', '.join(pickings[:5].mapped('name'))) if pickings else None,
    ]


describe('mrp.production', 'action_reset_to_draft', 'medium', 'Mengembalikan produksi yang batal menjadi draf supaya bisa dikerjakan lagi.', effects=['Catatan waktu kerja di operasinya dihapus.'],
         undo='Klik “Konfirmasi” atau “Batal”.')
describe('mrp.production', 'action_reset_to_progress', 'high', 'Membuka lagi produksi yang sudah selesai supaya bisa dikoreksi.',
         effects=['Barang jadinya keluar lagi dari stok, dan komponennya kembali.', 'Jurnal persediaan dari produksi ini dihapus.'], undo='Klik “Selesaikan Produksi” lagi setelah dikoreksi.',
         check='Barang jadinya belum dikirim atau dipakai. Bila sudah, stoknya bisa menjadi minus.', confirm='Ya, Buka Lagi Produksi')


@facts('mrp.production', 'action_reset_to_progress')
def _(orders):
    env, moves = orders.env, orders.move_finished_ids.filtered(lambda move: move.state == 'done' and move.quantity > 0)
    back = orders.move_raw_ids.filtered(lambda move: move.state == 'done' and move.quantity > 0)
    rows = lambda chosen: quantities(env, [(move.product_id, move.quantity, move.uom_id) for move in chosen])     # noqa: E731
    return [env._('Keluar lagi dari stok: %s.', rows(moves)) if moves else None, env._('Kembali ke stok: %s.', rows(back)) if back else None]


describe('mrp.production', 'button_plan', 'medium', 'Menjadwalkan operasi kerjanya ke pusat kerja, mulai dari sekarang.', effects=['Produksi tanpa operasi kerja dilewati.'], undo='Klik “Batalkan rencana”.')
describe('mrp.production', 'button_unplan', 'medium', 'Menghapus jadwal operasi kerja produksi ini.', undo='Klik “Rencana”.')
describe('mrp.production', 'action_update_bom', 'medium', 'Menyesuaikan komponen dan operasi produksi ini dengan resep yang terbaru.', effects=['Komponen yang diubah sendiri di produksi ini bisa tertimpa.'],
         undo='Ubah lagi komponennya di produksi ini.')
describe('mrp.production', 'action_generate_serial', 'medium', 'Membuat nomor lot atau seri untuk barang jadinya.', effects=['Bila nomor serinya lebih dari satu, jendela isiannya dibuka dulu.'], undo='Klik “Bersihkan”.')
describe('mrp.production', 'action_clear_lot_producing_ids', 'medium', 'Mengosongkan nomor lot atau seri, dan jumlah yang dibuat kembali nol.', undo='Buat atau isi lagi nomornya.')
describe('mrp.production.serials', 'action_generate_serial_numbers', 'medium', 'Mengisi daftar nomor seri berurutan dari nomor awalnya. Belum disimpan ke produksi.', undo='Ubah nomor awalnya lalu klik lagi.')
describe('mrp.production.serials', 'action_apply', 'medium', 'Memakai nomor seri di daftar ini untuk produksinya.', effects=['Jumlah yang dibuat mengikuti banyaknya nomor.'], undo='Klik “Bersihkan” di produksinya.')
describe('mrp.production.serials', 'action_split_and_assign_serials', 'medium', 'Memecah produksi ini menjadi satu produksi per nomor seri.',
         undo='Batalkan produksi yang tidak perlu, atau pilih semuanya lalu gabungkan lagi di menu Tindakan.')
describe('mrp.production.split', 'action_split', 'medium', 'Memecah produksi ini menjadi beberapa, sesuai jumlah, petugas, dan tanggal di daftar.',
         undo='Pilih semuanya di daftar produksi, lalu gabungkan lagi di menu Tindakan.')
describe('mrp.production.split', 'action_return_to_list', 'low', 'Mengosongkan pembagian ini dan kembali ke daftar. Produksinya tidak dipecah.')
describe('change.production.qty', 'change_prod_qty', 'medium', 'Mengubah jumlah yang akan dibuat. Kebutuhan komponennya ikut disesuaikan.', effects=['Jadwal operasinya dihitung ulang bila sudah direncanakan.'],
         undo='Ubah lagi jumlahnya lewat jendela yang sama.')
describe('mrp.consumption.warning', 'action_confirm', 'high', 'Menyelesaikan produksi dengan komponen yang tercatat, walau berbeda dari resep.', undo='Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur).', opens=WINDOW)
describe('mrp.consumption.warning', 'action_set_qty', 'high', 'Mengganti jumlah komponen dengan jumlah menurut resep, lalu menyelesaikan produksi.', undo='Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur).', opens=WINDOW)
describe('mrp.production.backorder', 'action_backorder', 'high', 'Menyelesaikan jumlah yang sudah jadi, dan membuat produksi susulan untuk sisanya.',
         undo='Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur), lalu batalkan produksi susulannya.', opens=WINDOW)
describe('mrp.production.backorder', 'action_close_mo', 'high', 'Menyelesaikan jumlah yang sudah jadi. Sisanya tidak dilanjutkan.', undo='Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur).', opens=WINDOW)

# ---------------------------------------------------------------------- operasi kerja dan pusat kerja
describe('mrp.workorder', 'button_start', 'medium', 'Memulai operasi ini dan menghitung waktu kerjanya.', effects=['Produksinya ikut ditandai sedang berlangsung.'], undo='Klik “Jeda” untuk menghentikan waktunya.')
describe('mrp.workorder', 'button_pending', 'medium', 'Menghentikan sementara hitungan waktu kerja Anda di operasi ini.', undo='Klik “Mulai”.')
describe('mrp.workorder', 'button_finish', 'medium', 'Menyelesaikan operasi ini dan menghentikan hitungan waktunya.', effects=['Komponen untuk operasi ini ditandai terpakai, tetapi stoknya baru berkurang saat produksi selesai.'],
         undo='Tidak ada tombol pembatal. Koreksi jumlahnya di produksinya sebelum diselesaikan.')
describe('mrp.workcenter', 'unblock', 'medium', 'Membuka lagi pusat kerja yang diblokir supaya bisa dipakai.', undo='Blokir lagi dari pusat kerjanya.')
describe('mrp.workcenter.productivity', 'button_block', 'medium', 'Memblokir pusat kerja ini dengan alasan yang dipilih.', effects=['Hitungan waktu semua operasi yang berjalan di sana dihentikan.'],
         undo='Klik tanda blokir di pusat kerjanya untuk membukanya.')

# ---------------------------------------------------------------------- resep barang
describe('mrp.bom', 'action_set_bom_on_orderpoint', 'medium', 'Memakai resep ini untuk mengisi ulang stok barang tersebut lewat produksi.', effects=['Jumlah pesannya dinaikkan bila di bawah jumlah sekali buat.'],
         undo='Pilih resep atau rute lain di aturan isi ulangnya.')
describe('mrp.routing.workcenter', 'copy_to_bom', 'medium', 'Menyalin operasi yang dipilih ke resep yang sedang dibuka.', undo='Hapus operasi hasil salinannya dari resep.')
describe(['product.template', 'product.product'], 'button_bom_cost', 'medium', 'Mengganti biaya barang dengan hasil hitungan dari resepnya.',
         effects=['Nilai stok yang ada ikut menyesuaikan, kecuali barang yang dinilai menurut urutan masuknya.'], undo='Ketik lagi biaya yang lama.')

# ---------------------------------------------------------------------- bongkar ulang dan jurnal barang dalam proses
describe('mrp.unbuild', 'action_validate', 'high', 'Membongkar barang jadi: barangnya keluar dari stok, komponennya masuk lagi.',
         effects=['Bila stok barang jadinya tidak cukup, Anda ditanya sekali lagi.'], undo='Tidak bisa dibatalkan. Bila keliru, buat produksi baru.', check='Jumlah, lokasi, dan nomor serinya.', confirm='Ya, Bongkar Barang')


@facts('mrp.unbuild', 'action_validate')
def _(unbuilds):
    env = unbuilds.env
    return [env._('%(goods)s dibongkar dari %(place)s, komponennya masuk ke %(target)s.', goods=quantities(env, [(row.product_id, row.product_qty, row.uom_id)]),
                  place=row.location_id.display_name, target=row.location_dest_id.display_name) for row in unbuilds[:3] if row.product_id]


describe('mrp.unbuild', 'action_clear_lots', 'medium', 'Mengosongkan nomor lot atau seri yang akan dibongkar.', undo='Pilih lagi nomornya.')
describe('mrp.account.wip.accounting', 'confirm', 'high', 'Merekam jurnal nilai barang yang masih dalam proses, beserta jurnal baliknya.',
         effects=['Jurnal pertamanya langsung direkam.', 'Jurnal baliknya direkam pada tanggal balik yang dipilih.'], undo='Klik “Reset ke Draft” pada kedua jurnalnya, lalu batalkan.',
         opens='Jendela isian yang menampilkan baris jurnalnya.')
