"""Penjelasan tombol kendali penjualan: syarat khusus, pengajuan berpasangan, uang muka, dan kode pelanggan."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.sale.exception', 'action_approve', 'high', 'Menyetujui syarat khusus: termin, DP, atau minimum pesanan yang diajukan.',
         effects=['Penawaran atau pesanannya memakai syarat yang disetujui.', 'Pemohon diberi tahu.'],
         undo='Keputusan tidak bisa ditarik. Persetujuan gugur bila isi penawaran berubah menjadi lebih berisiko.',
         check='Angka yang disetujui di formulir sudah sesuai.', confirm='Ya, Setujui Syarat Khusus')
describe('clickerp.sale.exception', 'action_reject', 'medium', 'Menolak syarat khusus yang diajukan.',
         effects=['Pemohon diberi tahu beserta alasannya.'], undo='Sales dapat mengajukan persetujuan baru.',
         check='Alasan penolakan wajib ditulis di “Catatan Keputusan”.')
describe('clickerp.sale.exception', 'action_cancel_request', 'medium', 'Menarik pengajuan syarat khusus yang masih menunggu keputusan.',
         undo='Ajukan lagi dari penawarannya.')
describe('clickerp.sale.exception.wizard', 'action_submit', 'medium', 'Mengirim permintaan persetujuan syarat khusus ke penyetuju.',
         undo='Selama menunggu, buka pengajuannya lalu klik “Tarik Pengajuan”.')
describe('clickerp.sale.exception.wizard', 'action_submit_approve', 'medium', 'Mengajukan syarat khusus sekaligus menyetujuinya sendiri.',
         effects=['Penawaran atau pesanannya langsung memakai syarat ini.', 'Riwayatnya ditandai disetujui sendiri.'],
         undo='Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi terminnya di penawaran atau pesanan.')

PAIRED = ['clickerp.quotation.discount', 'clickerp.sale.exception', 'clickerp.approval.request']
describe(PAIRED, 'action_pair_approve', 'high', 'Menyetujui pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya.',
         effects=['Penawaran atau pesanannya memakai harga atau syarat yang disetujui.'],
         undo='Keputusan tidak bisa ditarik. Harga atau syarat hanya bisa diubah lewat penawaran atau pesanannya.',
         confirm='Ya, Setujui Pengajuan')
describe(PAIRED, 'action_pair_reject', 'medium', 'Menolak pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya.',
         undo='Sales dapat mengajukannya lagi.', check='Alasan penolakan wajib diisi.')

describe('sale.order', 'action_dp_credit_note', 'medium', 'Membuat nota kredit draf untuk faktur terbit dari pesanan yang batal, lalu membukanya.',
         effects=['Nota kredit yang sudah ada hanya dibuka lagi.'], undo='Selama masih draf, nota kreditnya bisa dibatalkan di halaman nota.')
describe('sale.order', 'action_dp_settled', 'high', 'Menyatakan uang muka pesanan yang batal boleh ditahan sesuai perjanjian.',
         effects=['Peringatan uang belum selesai di pesanan ini ditutup.', 'Dicatat di riwayat sebagai sudah diperiksa Keuangan.'],
         undo='Tidak bisa dibatalkan. Keputusan uang muka hanya terhapus bila pesanan dikembalikan ke draf.',
         check='Perjanjiannya sudah diperiksa.', confirm='Ya, Uang Muka Boleh Ditahan')
describe('clickerp.sale.cancel.dp', 'action_confirm', 'medium', 'Membatalkan pesanan yang sudah ditagih dan mencatat nasib uang mukanya.',
         undo='Di pesanan batal, klik “Tetapkan jadi Penawaran” untuk memulai lagi.')
describe('clickerp.purchase.without.dp', 'action_confirm', 'medium', 'Mengonfirmasi pesanan pembelian tanpa menunggu uang muka pelanggan.',
         effects=['Alasan dan nama Anda dicatat di pesanan.'], undo='Klik “Batal” di pesanan pembelian selama syarat pembatalannya masih terpenuhi.')

describe('clickerp.sale.control', 'action_code_missing', 'high', 'Memberi kode berurutan kepada pelanggan lama yang belum punya kode.',
         effects=['Kode yang sudah ada tidak berubah.'],
         undo='Tidak bisa dibatalkan sekaligus; kode hanya bisa diubah satu per satu di kontak.', confirm='Ya, Beri Kode Pelanggan')


@facts('clickerp.sale.exception', 'action_approve')
def _(requests):
    env = requests.env
    return [env._('%(order)s untuk %(partner)s, total %(total)s.', order=request.order_id.name or '-', partner=request.partner_id.name or '-',
                  total=formatLang(env, request.amount_total, currency_obj=request.currency_id)) for request in requests[:3]]


@facts(PAIRED, 'action_pair_approve')
def _(records):
    env, lines = records.env, []
    for record in records[:1]:
        pair = record._pair()
        if not pair:
            continue
        kind = env._('Diskon') if pair._name == 'clickerp.quotation.discount' else env._('Syarat khusus')
        lines.append(env._('Yang disetujui: %(kind)s untuk %(order)s.', kind=kind, order=pair.order_id.name or '-'))
        if record.pair_self_warning:
            lines.append(env._('Harga ini rugi, atau biaya produknya belum diisi. Keputusan Anda tercatat di riwayat.'))
    return lines


@facts('clickerp.sale.control', 'action_code_missing')
def _(controls):
    return [controls.env._('%s pelanggan menunggu diberi kode. Bila sangat banyak, klik lagi untuk sisanya.', len(control._code_waiting()))
            for control in controls[:1]]

describe('clickerp.delivery.without.dp', 'action_confirm', 'medium', 'Melepas penahan pengiriman walau pembayaran pelanggan belum diterima.',
         effects=['Alasannya dicatat di pengiriman dan pesanan.', 'Barang belum keluar; pengirimannya tetap divalidasi sendiri.'],
         undo='Penahannya tidak bisa dipasang lagi dari sini.')


# ---------------------------------------------------------------------- akibat tambahan pada tombol bawaan
@facts('sale.order', 'action_draft')
def _(orders):
    return [orders.env._('Keputusan uang muka saat pesanan ini dibatalkan ikut dihapus.')] if any(orders.mapped('dp_cancel_decision')) else []

describe(['product.template', 'product.product'], 'action_extend_price', 'low', 'Membuka pilihan tanggal untuk memperpanjang masa berlaku harganya.')
describe('clickerp.price.extend', 'action_apply', 'medium', 'Memperpanjang masa berlaku harga semua produk yang dipilih.',
         effects=['Produknya bisa ditawarkan lagi sampai tanggal itu.', 'Harga jualnya tidak berubah.'], undo='Ganti tanggalnya, atau matikan “Penjualan” di produknya.',
         check='Harga jualnya masih sesuai dengan harga pemasok sekarang.', confirm='Ya, Perpanjang')
