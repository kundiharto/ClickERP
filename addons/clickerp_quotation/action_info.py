"""Penjelasan tombol penawaran: revisi dan pengajuan diskon."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('sale.order', 'action_quote_revise', 'medium', 'Membuka lagi penawaran terkirim sebagai draf dengan nomor revisi berikutnya.',
         effects=['Pelanggan tidak bisa menyetujui versi lama sampai revisinya dikirim.'],
         undo='Klik “Batalkan Revisi” selama isinya belum diubah.')
describe('sale.order', 'action_quote_cancel_revision', 'medium', 'Membatalkan revisi yang belum mengubah isi, sehingga versi terkirim berlaku lagi.',
         effects=['Penawarannya kembali berstatus terkirim.'], undo='Klik “Buat Revisi” lagi.',
         check='Tidak ada pengajuan diskon yang masih menunggu.')
describe('sale.order', 'action_use_approved_price', 'medium', 'Memakai harga yang sudah disetujui dan menyesuaikan jumlah barang dengan syaratnya.',
         effects=['Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru.', 'Pesanan yang sudah dikonfirmasi langsung memakai harga itu.'],
         undo='Harga dan jumlah bisa diubah lagi di baris pesanan; harga di bawah batas perlu diajukan ulang.')

describe('clickerp.quotation.discount', 'action_approve', 'high', 'Menyetujui diskon yang diajukan dengan angka yang tertulis di kolom disetujui.',
         effects=['Harganya masuk ke penawaran bila jumlahnya memenuhi syarat.', 'Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru.',
                  'Pesanan yang sudah dikonfirmasi langsung memakai harga baru.'],
         undo='Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi harganya di penawaran atau pesanan.',
         confirm='Ya, Setujui Diskon')
describe('clickerp.quotation.discount', 'action_reject', 'medium', 'Menolak diskon yang diajukan; harga penawaran tidak berubah.',
         effects=['Pemohon diberi tahu beserta alasannya.'], undo='Sales dapat mengajukan diskon baru.',
         check='Alasan penolakan wajib ditulis di “Catatan Keputusan”.')
describe('clickerp.quotation.discount', 'action_cancel_request', 'medium', 'Menarik pengajuan diskon yang masih menunggu keputusan.',
         undo='Ajukan lagi lewat “Ajukan Diskon” di penawaran.')

describe('clickerp.quotation.discount.wizard', 'action_submit', 'medium', 'Mengajukan harga baru; yang masih di atas batas langsung dipakai tanpa persetujuan.',
         effects=['Harga di bawah batas belum berubah sampai penyetuju memutuskan.'],
         undo='Pengajuan yang masih menunggu bisa ditarik dengan “Tarik Pengajuan”. Harga yang sudah dipakai diubah di penawaran.')
describe('clickerp.quotation.discount.wizard', 'action_submit_approve', 'medium', 'Mengajukan diskon sekaligus menyetujuinya sendiri.',
         effects=['Riwayatnya ditandai disetujui sendiri.', 'Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru.'],
         undo='Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi harganya di penawaran atau pesanan.')


@facts('clickerp.quotation.discount', 'action_approve')
def _(requests):
    env, lines = requests.env, []
    for request in requests[:2]:
        lines.append(env._('%(order)s untuk %(partner)s: total potongan %(cut)s.', order=request.order_id.name or '-', partner=request.partner_id.name or '-',
                           cut=formatLang(env, request.amount_cut, currency_obj=request.currency_id)))
        if request.self_warning:
            lines.append(env._('Harga ini rugi, atau biaya produknya belum diisi. Keputusan Anda tercatat di riwayat.'))
    return lines
