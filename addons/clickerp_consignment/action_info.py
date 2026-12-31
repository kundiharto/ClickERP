"""Penjelasan tombol barang titipan."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.consign.note', 'action_prepare', 'medium', 'Menyiapkan transfer barang titipan untuk dikerjakan Gudang.',
         effects=['Barangnya baru tercatat berpindah setelah Gudang memvalidasi.'], undo='Klik “Batalkan” selama transfernya belum divalidasi.')
describe('clickerp.consign.note', 'action_sell', 'high', 'Membuat pesanan untuk barang titipan yang laku lalu mencoba mengonfirmasinya.',
         effects=['Catatan hitungan ditutup.', 'Bila ada yang menahan, pesanannya tetap draf.',
                  'Sesuai pengaturan, barang bisa langsung dikeluarkan dari lokasi titipan.'],
         undo='Pesanan draf atau terkonfirmasi dibatalkan lewat “Batal”; barang yang sudah dikeluarkan dikoreksi lewat retur.',
         check='Jumlah yang laku dan tanggal hitungannya sudah benar.', confirm='Ya, Buat Pesanan Laku')
describe('clickerp.consign.note', 'action_cancel', 'medium', 'Membatalkan catatan titipan beserta transfer yang belum selesai.',
         effects=['Transfer yang sudah divalidasi tetap berlaku.'], undo='Tidak bisa dibuka lagi. Buat catatan baru.', confirm='Ya, Batalkan Catatan')
describe('clickerp.consign.vendor', 'action_settle', 'medium', 'Menjadikan semua barang titipan yang laku satu dokumen penagihan draf.',
         effects=['Barang yang sama tidak bisa ditagihkan dua kali.'], undo='Klik “Batalkan” di penagihannya selama dokumennya belum dikonfirmasi.')
describe('clickerp.consign.settlement', 'action_cancel', 'medium', 'Membatalkan penagihan titipan sehingga barangnya bisa ditagihkan lagi.',
         effects=['Tagihan draf atau pesanan pembelian yang belum dikonfirmasi ikut dibatalkan.'], undo='Klik “Tagihkan yang Laku” lagi.',
         confirm='Ya, Batalkan Penagihan')


@facts('clickerp.consign.note', 'action_sell')
def _(notes):
    env, lines = notes.env, []
    for note in notes[:1]:
        sold = note.line_ids.filtered(lambda line: line.qty > 0)
        lines.append(env._('%(n)s barang laku di %(p)s.', n=len(sold), p=note.point_id.partner_id.display_name))
        if sold and note.company_id.consign_out_auto:
            lines.append(env._('Pengeluaran barangnya akan langsung divalidasi.'))
    return lines


# ---------------------------------------------------------------------- akibat tambahan pada tombol bawaan
@facts('account.move', 'button_cancel')
def _(moves):
    return [moves.env._('Barang titipan pada tagihan ini bisa ditagihkan lagi.')] if moves._consign_own() else []
