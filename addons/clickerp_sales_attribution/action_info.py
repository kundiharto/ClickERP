"""Penjelasan tombol pembagian komisi menurut kontribusi."""
from odoo.addons.clickerp_guide.action_info import describe, facts

A = 'clickerp.attribution'
describe(A, 'action_approve', 'high', 'Menyetujui pembagian komisi pesanan sesuai persentase yang tertera.',
         effects=['Diterapkan ke faktur yang sudah terbit, kecuali yang komisinya sudah diperiksa.', 'Penerima bagian dan penjualnya diberi tahu.'],
         undo='Manajer Penjualan bisa meminta keputusan baru lewat “Tinjau Ulang”; sampai itu, pembagian ini berlaku.',
         confirm='Ya, Setujui Pembagian')
describe(A, 'action_reject', 'medium', 'Menolak usulan pembagian; yang pernah disetujui tetap berlaku.',
         undo='Manajer bisa mengajukan lagi lewat “Ajukan Pembagian”.', check='Alasan wajib ditulis di “Catatan Keputusan”.')
describe(A, 'action_propose', 'medium', 'Mengajukan pembagian komisi ke penyetuju.', undo='Selama menunggu, penyetuju dapat menolaknya.')
describe(A, 'action_refresh', 'medium', 'Membaca ulang dokumen pesanan untuk menyusun lagi usulan pembagian.', undo='Ubah hasilnya lewat pencatatan kontribusi.')
describe(A, 'action_review_again', 'medium', 'Membuka lagi pembagian yang sudah disetujui untuk ditinjau ulang.',
         effects=['Pembagian lama tetap berlaku sampai ada keputusan baru.'], undo='Ajukan lagi lewat “Ajukan Pembagian”.', confirm='Ya, Tinjau Ulang')
describe('clickerp.contribution', 'action_accept', 'medium', 'Mengakui kontribusi ini sehingga ikut diperhitungkan dalam pembagian.', undo='Tidak ada tombol untuk menariknya.')
describe('clickerp.contribution', 'action_refuse', 'medium', 'Menolak klaim kontribusi ini.', undo='Kontribusinya bisa dicatat lagi.')


@facts(A, 'action_approve')
def _(records):
    env = records.env
    return [env._('%(order)s: %(shares)s.', order=r.order_id.name, shares=', '.join(f'{s.user_id.name} {s.percent}%' for s in r.share_ids)) for r in records[:2]]
