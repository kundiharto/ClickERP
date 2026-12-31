"""Penjelasan tindakan stok: penerimaan, pengiriman, hitung stok, isi ulang, kemasan, dan biaya impor."""
from odoo.tools import format_date

from odoo.addons.clickerp_guide.action_info import describe, facts

from .penjualan import total

OWN = ('internal', 'transit')


def quantities(env, rows, limit=3):
    """[(barang, jumlah, satuan)] → “3 Unit Meja, 5 kg Baut, dan 2 lainnya”. Barang yang sama dijumlahkan."""
    sums = {}
    for product, qty, unit in rows:
        sums[product, unit] = sums.get((product, unit), 0) + qty
    shown = ', '.join(f'{qty:g} {unit.name} {product.display_name}' for (product, unit), qty in list(sums.items())[:limit])
    return env._('%(names)s, dan %(more)s lainnya', names=shown, more=len(sums) - limit) if len(sums) > limit else shown


def journalled(moves):
    """Pergerakan ini langsung menjadi jurnal: nilai persediaan otomatis, dan salah satu lokasinya punya akun."""
    return any(move.product_id.is_storable and move.product_id.with_company(move.company_id).valuation == 'real_time'
               and (move.location_id.valuation_account_id or move.location_dest_id.valuation_account_id) for move in moves.sudo())


def processed(picking):
    """[(pergerakan, jumlahnya)] yang akan diproses: yang dicentang, atau semuanya bila belum ada yang dicentang."""
    moves = picking.move_ids.filtered(lambda move: move.state not in ('done', 'cancel'))
    moves = moves.filtered('picked') or moves
    rows = [(move, move.quantity or (move.product_uom_qty if picking.state == 'draft' else 0)) for move in moves]
    return [(move, qty) for move, qty in rows if qty > 0]


def flows(env, rows):
    """[(pergerakan, jumlah)] → apa yang bertambah, berkurang, atau hanya berpindah."""
    texts = {
        (False, True): env._('Stok bertambah: %s.'), (True, False): env._('Stok berkurang: %s.'),
        (True, True): env._('Hanya berpindah tempat, jumlah stoknya tetap: %s.'), (False, False): env._('Tidak melewati gudang, jadi stok tidak berubah: %s.'),
    }
    sides = lambda move: (move.location_id.usage in OWN, move.location_dest_id.usage in OWN)     # noqa: E731
    chosen = {key: [(move.product_id, qty, move.uom_id) for move, qty in rows if sides(move) == key] for key in texts}
    return [text % quantities(env, chosen[key]) for key, text in texts.items() if chosen[key]]


def moved(pickings):
    env = pickings.env
    pickings = pickings.filtered(lambda picking: picking.state not in ('done', 'cancel'))
    rows = [(move, qty) for picking in pickings for move, qty in processed(picking)]
    if not rows:
        return []
    lines = flows(env, rows)
    if len(pickings) == 1:
        lines.append(env._('Dari %(origin)s ke %(target)s.', origin=pickings.location_id.display_name, target=pickings.location_dest_id.display_name))
    qty_of = dict(rows)
    short = pickings.filtered(lambda picking: any(move.uom_id.compare(qty_of.get(move, 0), move.product_uom_qty) < 0 for move in picking.move_ids if move.state not in ('done', 'cancel')))
    rules = set(short.picking_type_id.mapped('create_backorder'))
    if short:
        lines.append(env._('Jumlahnya kurang dari yang diminta. Setelah ini Anda ditanya apakah sisanya menyusul.') if 'ask' in rules
                     else env._('Jumlahnya kurang dari yang diminta. Sisanya dibuatkan transfer susulan.') if rules == {'always'}
                     else env._('Jumlahnya kurang dari yang diminta. Sisanya dibatalkan.') if rules == {'never'} else None)
    if journalled(env['stock.move'].concat(*qty_of)):
        lines.append(env._('Jurnal persediaannya langsung direkam.'))
    if any(picking.picking_type_id.code == 'outgoing' and picking.company_id.sudo().stock_move_email_validation for picking in pickings):
        lines.append(env._('Email pengiriman dikirim ke pelanggan.'))
    return lines


# ---------------------------------------------------------------------- penerimaan, pengiriman, transfer
describe('stock.picking', 'button_validate', 'high', 'Menyatakan barangnya sudah benar-benar berpindah, lalu mencatatnya di stok.',
         effects=['Yang dicatat adalah jumlah yang diproses, bukan jumlah yang diminta.'],
         undo='Tidak bisa dibatalkan. Untuk mengembalikan barangnya, klik “Retur”.', check='Jumlah dan nomor serinya sama dengan barang yang ada di tangan.', confirm='Ya, Validasi Transfer')


@facts('stock.picking', 'button_validate')
def _(pickings):
    return moved(pickings)


describe('stock.picking', 'action_confirm', 'medium', 'Menandai transfer siap dikerjakan, dan memesankan barangnya dari stok bila tersedia.',
         effects=['Stok belum berkurang atau bertambah sebelum “Validasi”.'], undo='Klik “Batal” selama transfernya belum divalidasi.')
describe('stock.picking', 'action_assign', 'medium', 'Menahan stok yang tersedia untuk transfer ini, supaya tidak dipakai transfer lain.',
         effects=['Barangnya belum berpindah.'], undo='Pilih “Batalkan Reservasi” di menu Tindakan daftar transfer.')
describe('stock.picking', 'do_unreserve', 'medium', 'Melepas stok yang ditahan untuk transfer ini, sehingga bisa dipakai transfer lain.', undo='Klik “Reservasi” selama stoknya masih ada.')
describe('stock.picking', 'action_cancel', 'high', 'Membatalkan transfer ini. Barangnya tidak jadi berpindah.',
         effects=['Stok yang ditahan untuknya dilepas.', 'Transfer lanjutan yang menunggu barang ini bisa ikut batal.', 'Pesanan penjualan atau pembeliannya sendiri tidak dibatalkan.'],
         undo='Transfer yang batal tidak bisa dibuka lagi. Buat transfer baru bila barangnya jadi dipindahkan.', confirm='Ya, Batalkan Transfer')


@facts('stock.picking', 'action_cancel')
def _(pickings):
    env, moves = pickings.env, pickings.move_ids.filtered(lambda move: move.state not in ('done', 'cancel'))
    after = moves.move_dest_ids.filtered(lambda move: move.state not in ('done', 'cancel') and move not in moves).picking_id
    return [
        env._('Yang tidak jadi berpindah: %s.', quantities(env, [(move.product_id, move.product_uom_qty, move.uom_id) for move in moves])) if moves else None,
        env._('Transfer lanjutan yang menunggunya: %s.', ', '.join(after[:5].mapped('name'))) if after else None,
        env._('Asalnya: %s.', ', '.join(sorted({origin for origin in pickings.mapped('origin') if origin})[:5])) if any(pickings.mapped('origin')) else None,
    ]


describe('stock.picking', 'action_return', 'medium', 'Membuat transfer balik untuk mengembalikan barang dari transfer ini.',
         effects=['Transfer baliknya masih draf. Stok baru berubah setelah divalidasi.'], undo='Klik “Batal” di transfer baliknya selama belum divalidasi.')
describe('stock.picking', 'action_return_all', 'medium', 'Mengisi jumlah retur dengan semua barang yang belum dikembalikan.', undo='Klik “Bersihkan”, atau ubah jumlahnya.')
describe('stock.picking', 'action_clear_return', 'medium', 'Mengosongkan semua jumlah retur supaya diisi sendiri.', undo='Klik “Kembalikan Semua”.')
describe('stock.picking', 'action_exchange', 'high', 'Membuat transfer pengganti untuk barang yang diretur, langsung siap dikerjakan.',
         effects=['Stok yang tersedia langsung ditahan untuk penggantinya.', 'Stok baru berkurang setelah transfer penggantinya divalidasi.'],
         undo='Klik “Batal” di transfer penggantinya selama belum divalidasi.', check='Jumlah yang diganti sama dengan yang dikembalikan.', confirm='Ya, Buat Pengganti')
describe('stock.picking', 'action_toggle_is_locked', 'medium', 'Mengunci atau membuka kunci transfer. Selama terbuka, jumlah yang sudah selesai bisa dikoreksi.',
         undo='Klik tombol yang sama sekali lagi.', check='Mengubah jumlah transfer yang sudah selesai juga mengubah stoknya.')
describe(['stock.picking', 'stock.move.line', 'stock.picking.batch', 'stock.put.in.pack'], 'action_put_in_pack', 'medium',
         'Memasukkan barang di daftar ini ke dalam satu kemasan.', undo='Kosongkan kemasan tujuannya di rincian barang selama transfernya belum divalidasi.')
describe('stock.package.destination', 'action_done', 'medium', 'Memakai satu lokasi tujuan untuk semua barangnya, lalu memasukkannya ke kemasan.', undo='Ubah lokasi tujuannya di rincian barang.')
describe('stock.package', 'unpack', 'medium', 'Mengeluarkan isi kemasan. Barangnya tetap di lokasi yang sama.', undo='Masukkan lagi ke kemasan lewat “Relokasi” di daftar stok.')

# ---------------------------------------------------------------------- jendela lanjutan validasi
describe('stock.backorder.confirmation', 'process', 'high', 'Mencatat barang yang ada sekarang, dan membuat transfer susulan untuk sisanya.',
         effects=['Transfer yang tidak dicentang tidak dibuatkan susulan, sisanya dibatalkan.'], undo='Tidak bisa dibatalkan. Barang yang tercatat dikembalikan lewat “Retur”.',
         opens='Tombol di jendela yang muncul setelah Validasi.')
describe('stock.backorder.confirmation', 'process_cancel_backorder', 'high', 'Mencatat barang yang ada sekarang, dan membatalkan sisanya.',
         effects=['Tidak ada transfer susulan. Kekurangannya ditulis di riwayat transfer.'], undo='Tidak bisa dibatalkan. Bila sisanya jadi datang, buat transfer baru.',
         opens='Tombol di jendela yang muncul setelah Validasi.')
describe('stock.zero.demand.confirmation', 'process', 'medium', 'Melanjutkan dengan membiarkan baris yang jumlahnya nol.', undo='Batalkan transfernya selama belum divalidasi.')
describe('stock.zero.demand.confirmation', 'process_without_zero_moves', 'medium', 'Menghapus baris yang jumlahnya nol, lalu melanjutkan.', undo='Tambahkan lagi barisnya selama transfer belum divalidasi.')

# ---------------------------------------------------------------------- batch
describe('stock.picking.batch', 'action_confirm', 'medium', 'Menyiapkan batch untuk dikerjakan. Semua transfer di dalamnya ikut disiapkan.', undo='Klik “Batal” untuk melepas transfernya dari batch.')
describe('stock.picking.batch', 'action_assign', 'medium', 'Menahan stok yang tersedia untuk semua transfer di batch ini.', undo='Batalkan reservasinya di masing-masing transfer.')
describe('stock.picking.batch', 'action_cancel', 'medium', 'Membubarkan batch. Transfer di dalamnya tidak dibatalkan, hanya dilepas.',
         effects=['Untuk packing list, barangnya kembali menunggu di PO masing-masing.'], undo='Buat batch baru, lalu masukkan lagi transfernya.')
describe('stock.picking.batch', 'action_done', 'high', 'Memvalidasi transfer di batch ini sekaligus dan mencatatnya di stok.',
         effects=['Transfer yang belum ada jumlahnya dilepas dari batch, tidak ikut divalidasi.'],
         undo='Tidak bisa dibatalkan. Untuk mengembalikan barangnya, klik “Retur” di transfernya.', check='Jumlah yang diproses di tiap transfer.', confirm='Ya, Validasi Batch')


@facts('stock.picking.batch', 'action_done')
def _(batches):
    env = batches.env
    pickings = batches.picking_ids.filtered(lambda picking: picking.state not in ('done', 'cancel'))
    ready = pickings.filtered(lambda picking: any(move.picked and move.quantity for move in picking.move_ids)) or pickings.filtered(lambda picking: picking.state == 'assigned' and any(picking.move_ids.mapped('quantity')))
    return [env._('%(ready)s dari %(all)s transfer divalidasi.', ready=len(ready), all=len(pickings)), *moved(ready)] if ready else []


describe(['stock.add.to.wave', 'stock.picking.to.batch'], 'attach_pickings', 'medium', 'Memasukkan yang dipilih ke batch, baru atau yang sudah ada.',
         undo='Hapus transfernya dari batch.')
describe('stock.move.line', 'action_open_add_to_wave', 'medium', 'Memasukkan operasi yang dipilih ke batch.', effects=['Transfer yang hanya diambil sebagian dipecah menjadi dua.'],
         undo='Keluarkan transfernya dari batch.')

# ---------------------------------------------------------------------- hitung stok
describe('stock.quant', 'action_apply_inventory', 'high', 'Mengubah jumlah stok menjadi sama dengan hasil hitungan.',
         effects=['Selisihnya dicatat sebagai penyesuaian stok di riwayat barang.', 'Jadwal hitung berikutnya diperbarui.'],
         undo='Tidak bisa dibatalkan. Bila keliru, hitung ulang, isi jumlah yang benar, lalu terapkan lagi.', check='Barang yang sedang dikirim atau diterima tidak ikut terhitung.',
         confirm='Ya, Terapkan Hitungan')


@facts('stock.quant', 'action_apply_inventory')
def _(quants):
    env, quants = quants.env, quants.filtered('inventory_quantity_set')
    more, less = quants.filtered(lambda q: q.inventory_diff_quantity > 0), quants.filtered(lambda q: q.inventory_diff_quantity < 0)
    rows = lambda chosen: quantities(env, [(q.product_id, abs(q.inventory_diff_quantity), q.uom_id) for q in chosen])     # noqa: E731
    dates = {date for date in quants.mapped('accounting_date') if date}
    return [
        env._('Stok bertambah: %s.', rows(more)) if more else None,
        env._('Stok berkurang: %s.', rows(less)) if less else None,
        env._('Hitungannya sama dengan stok, jadi tidak ada selisih.') if quants and not more | less else None,
        env._('Selisihnya dicatat pada tanggal pembukuan %s.', ', '.join(format_date(env, date) for date in sorted(dates))) if dates else None,
    ]


describe('stock.inventory.adjustment.name', 'action_apply', 'high', 'Mengubah stok semua barang yang dipilih menjadi sama dengan hasil hitungannya.',
         effects=['Hanya barang yang hitungannya sudah diisi yang berubah.'], undo='Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi.',
         opens='Jendela isian yang meminta alasan dan tanggal hitungnya.')
describe('stock.inventory.conflict', 'action_keep_counted_quantity', 'high', 'Memakai angka hitungan Anda, walau stoknya sempat berubah sesudah dihitung.',
         undo='Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi.', opens='Jendela pilihan saat stoknya berubah sesudah dihitung.')
describe('stock.inventory.conflict', 'action_keep_difference', 'high', 'Memakai selisih yang Anda temukan, ditambahkan ke stok yang sekarang.',
         undo='Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi.', opens='Jendela pilihan saat stoknya berubah sesudah dihitung.')
describe('stock.quant', 'action_clear_inventory_quantity', 'medium', 'Menghapus hitungan yang belum diterapkan. Stoknya tidak berubah.', undo='Isi lagi hitungannya.')
describe('stock.inventory.warning', 'action_reset', 'medium', 'Menghapus semua hitungan yang belum diterapkan di daftar ini. Stoknya tidak berubah.', undo='Hitung dan isi lagi satu per satu.')
describe('stock.request.count', 'action_request_count', 'medium', 'Menjadwalkan hitung stok untuk barang yang dipilih, dan menugaskan orangnya bila diisi.', undo='Ubah tanggal atau petugasnya di daftar hitung stok.')
describe('stock.quant.relocate', 'action_relocate_quants', 'high', 'Memindahkan stok yang dipilih ke lokasi atau kemasan baru saat ini juga.',
         effects=['Jumlah stoknya tetap, hanya tempatnya yang berubah.', 'Hitungan yang belum diterapkan untuk stok itu dihapus.'],
         undo='Pindahkan lagi ke lokasi semula dengan “Relokasi”.', opens='Jendela isian lokasi tujuan.')

# ---------------------------------------------------------------------- barang dibuang
describe('stock.move', 'action_scrap', 'high', 'Mengeluarkan barang rusak ini dari stok.',
         effects=['Bila stoknya tidak cukup, Anda ditanya sekali lagi.', 'Bila pengisian ulangnya dicentang, barang penggantinya langsung diminta.'],
         undo='Tidak bisa dibatalkan. Bila keliru, kembalikan jumlahnya lewat hitung stok.', check='Barang, jumlah, dan nomor serinya.', confirm='Ya, Buang Barang')


@facts('stock.move', 'action_scrap')
def _(moves):
    env, moves = moves.env, moves.filtered(lambda move: move.quantity > 0)
    if not moves:
        return []
    return [env._('Keluar dari stok: %(goods)s, dari %(place)s.', goods=quantities(env, [(move.product_id, move.quantity, move.uom_id) for move in moves]),
                  place=', '.join(moves.location_id.mapped('display_name'))),
            env._('Jurnal persediaannya langsung direkam.') if journalled(moves) else None]


describe('stock.warn.insufficient.qty.scrap', 'action_done', 'high', 'Tetap membuang barang ini walau stok tercatatnya kurang.',
         effects=['Stoknya bisa menjadi minus.'], undo='Tidak bisa dibatalkan. Bila keliru, perbaiki lewat hitung stok.', opens='Jendela peringatan stok kurang.')
describe('stock.warn.insufficient.qty.scrap', 'action_cancel', 'low', 'Tidak jadi membuang barang. Stoknya tidak berubah.')

# ---------------------------------------------------------------------- isi ulang
REFILL = 'Batalkan dokumen yang dibuatnya, misalnya permintaan harga yang masih draf.'
describe('stock.warehouse.orderpoint', 'action_replenish', 'medium', 'Membuat permintaan sejumlah “Untuk Dipesan”, sesuai rute barangnya.',
         effects=['Menurut rutenya, hasilnya permintaan pembelian, perintah produksi, atau transfer antargudang.'], undo=REFILL)
describe('stock.warehouse.orderpoint', 'action_replenish_auto', 'medium', 'Memesan sekarang, dan seterusnya otomatis setiap stoknya di bawah batas.', undo=f'{REFILL} Ubah pemicunya kembali ke manual di aturan ini.')
describe('stock.warehouse.orderpoint', 'action_remove_manual_qty_to_order', 'medium', 'Menghapus jumlah pesan yang diketik sendiri, lalu memakai hasil hitungan sistem.', undo='Ketik lagi jumlahnya.')
describe('product.replenish', 'launch_replenishment', 'medium', 'Meminta barang ini ditambah sejumlah yang diisi, sesuai rute yang dipilih.',
         effects=['Menurut rutenya, hasilnya permintaan pembelian, perintah produksi, atau transfer antargudang.'], undo=REFILL)
describe('stock.replenishment.option', 'select_route', 'medium', 'Memakai rute ini untuk mengisi ulang barangnya.', effects=['Bila stok di gudang asal kurang, Anda ditanya dulu.', 'Belum ada yang dipesan.'],
         undo='Pilih rute lain.')
describe('stock.replenishment.option', 'order_avbl', 'medium', 'Memakai rute ini, dengan jumlah pesan sebanyak stok yang tersedia di sana.', effects=['Belum ada yang dipesan sampai Anda klik “Order” di daftarnya.'],
         undo='Pilih rute lain atau ubah jumlahnya.')
describe('stock.replenishment.option', 'order_all', 'medium', 'Memakai rute ini dengan jumlah pesan semula, walau stok di sana kurang.', effects=['Belum ada yang dipesan sampai Anda klik “Order” di daftarnya.'],
         undo='Pilih rute lain atau ubah jumlahnya.')
describe('stock.orderpoint.snooze', 'action_snooze', 'medium', 'Menyembunyikan barang ini dari daftar isi ulang sampai tanggal yang dipilih.', undo='Kosongkan atau ubah tanggal tundanya.')
describe('stock.orderpoint.suggest', 'action_apply', 'medium', 'Menghitung ulang batas minimum dan maksimum dari pemakaian harian yang dipilih.', effects=['Angka minimum dan maksimum yang lama ditimpa.'],
         undo='Isi lagi angka minimum dan maksimumnya.')

# ---------------------------------------------------------------------- biaya impor
describe('stock.landed.cost', 'button_validate', 'high', 'Menambahkan biaya ini ke nilai stok barangnya, sesuai Pratinjau.',
         effects=['Pembagiannya dihitung ulang dulu dari isian terakhir.', 'Jurnalnya langsung direkam untuk barang yang nilai persediaannya otomatis.', 'Jumlah stoknya tidak berubah.'],
         undo='Klik “Batalkan Pembagian”. Nilai stok dan jurnalnya dikembalikan lewat pembagian lawan.', check='Barang yang dibebani dan cara pembagiannya di Pratinjau.', confirm='Ya, Bukukan ke Stok')


@facts('stock.landed.cost', 'button_validate')
def _(costs):
    env = costs.env
    return [env._('Biaya %(total)s dibagi ke barang dari %(pickings)s, tanggal %(date)s.', total=total(cost), pickings=', '.join(cost.picking_ids[:5].mapped('name')) or env._('transfer yang dipilih'),
                  date=format_date(env, cost.date)) for cost in costs[:3]]


describe('stock.landed.cost', 'button_cancel', 'medium', 'Membatalkan biaya yang masih draf. Nilai stok tidak berubah.', undo='Tidak bisa dibuka lagi. Buat biaya impor baru bila masih diperlukan.')
describe('account.move', 'button_create_landed_costs', 'medium', 'Membuat draf biaya impor dari baris biaya di tagihan ini, untuk dibagi ke nilai stok.',
         effects=['Nilai stok baru berubah setelah biaya impornya dibukukan.', 'Barangnya diambil dari penerimaan PO tagihan ini.'], undo='Klik “Batalkan Draf” di biaya impornya.')
