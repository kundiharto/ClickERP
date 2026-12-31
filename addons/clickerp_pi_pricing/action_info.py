"""Penjelasan tombol keputusan harga khusus dan hitung ulang harga inquiry."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('pi.price.override', 'action_approve', 'high', 'Menyetujui harga khusus yang diajukan untuk baris inquiry ini.',
         effects=['Harga di baris inquiry dihitung ulang dengan keputusan ini.', 'Keputusan Anda dicatat dan pemohon diberi tahu.'],
         undo='Tidak bisa dibatalkan. Bila keliru, ubah harga di baris inquiry lalu ajukan ulang.', confirm='Ya, Setujui Harga Khusus')
describe('pi.price.override', 'action_reject', 'medium', 'Menolak harga khusus yang diajukan.',
         effects=['Pemohon diberi tahu beserta alasan Anda.'], undo='Keputusannya tetap; pemohon dapat mengajukan ulang.',
         check='Alasan penolakan sudah ditulis di Catatan Keputusan.')
describe('pi.inquiry', 'action_pricing_recalculate', 'low', 'Menghitung ulang harga semua baris inquiry dari aturan dan data sekarang.')


@facts('pi.price.override', 'action_approve')
def _(overrides):
    if any(overrides.mapped('self_warning')):
        return [overrides.env._('Harga ini rugi, atau biaya produknya belum diisi.')]
    return []
