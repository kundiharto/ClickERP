"""Penjelasan tombol Garansi: perpanjangan, pengiriman pengganti, dan aturannya."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

describe('clickerp.quality.alert', 'action_send_replacement', 'high', 'Menyiapkan pengiriman unit pengganti tanpa tagihan dan memesankan stoknya.',
         effects=['Transfer keluarnya langsung dikonfirmasi; stoknya dipesankan bila tersedia.', 'Stok baru berkurang setelah Gudang memvalidasinya.',
                  'Bila penggantinya sudah disiapkan, transfer itu yang dibuka.'],
         undo='Batalkan transfer penggantinya di Gudang selama belum divalidasi.', check='Barang, jumlah bermasalah, dan nomor serinya sudah benar.', confirm='Ya, Siapkan Pengganti')
describe('clickerp.warranty.grant', 'action_confirm', 'high', 'Memperpanjang garansi alat ini tanpa biaya, dengan alasan yang dicatat.',
         effects=['Perpanjangannya tercatat atas nama Anda.'], undo='Tidak bisa dibatalkan.', check='Jumlah bulannya sudah benar.',
         opens='Jendela isian yang sudah menampilkan alat dan masa garansinya.')
describe('clickerp.customer.unit', 'action_offer_extension', 'medium', 'Membuat draf penawaran perpanjangan garansi untuk diperiksa sales. Belum dikirim ke pelanggan.',
         effects=['Dari satu alat, alat lain milik pelanggan itu yang garansinya segera habis ikut ditawarkan.', 'Tanda “Tidak Diperpanjang” pada alatnya dihapus.'],
         undo='Batalkan penawarannya bila tidak jadi.')
describe('clickerp.customer.unit', 'action_skip_extension', 'medium', 'Menandai pelanggan tidak berminat, sehingga perpanjangan alat ini tidak diingatkan lagi.',
         undo='Klik “Tawarkan Perpanjangan” bila kemudian berminat; tandanya dihapus.')
describe('clickerp.warranty.policy', 'action_fetch', 'low', 'Membaca pengiriman sekarang dan menambahkan barang bergaransi yang belum ada di daftar.')


@asks_when('clickerp.quality.alert', 'action_send_replacement')
def _ask_replacement(alerts):
    case = alerts.sudo()
    return not case.replacement_id or case.replacement_id.state == 'cancel'


@facts('clickerp.quality.alert', 'action_send_replacement')
def _replacement(alerts):
    return [alerts.env._('%(q)g %(p)s akan disiapkan untuk dikirim.', q=a.claim_qty or 1, p=a.product_id.display_name) for a in alerts if a.product_id][:3]
