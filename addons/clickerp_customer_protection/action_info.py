"""Penjelasan tombol perlindungan pelanggan dan pergantian PJ."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('res.partner', 'action_clear_refused', 'medium', 'Mencabut tanda bahwa pelanggan tidak ingin dilayani orang tertentu.',
         undo='Tidak bisa dipasang lagi dari kontak; tanda baru muncul lewat pengajuan ganti PJ.')
describe('res.partner', 'action_keep_owner', 'medium', 'Menetapkan PJ sementara menjadi PJ tetap pelanggan.',
         undo='Ganti lagi lewat “Ganti PJ”.')
describe('clickerp.customer.delegate', 'action_end', 'medium', 'Mengakhiri pendampingan pelanggan mulai hari ini.',
         undo='Tanggal akhirnya bisa diubah lagi oleh PJ pelanggan atau penyetuju.')
describe('clickerp.customer.transfer', 'action_approve', 'high', 'Menyetujui pergantian PJ pelanggan dan langsung menerapkannya.',
         effects=['PJ pelanggan berganti.', 'Bila dipilih pada pengajuan, peluang, Inquiry, dan penawaran terbuka ikut pindah.', 'PJ lama, PJ baru, dan pemohon diberi tahu.'],
         undo='Keputusan tidak bisa ditarik. Ajukan lagi lewat “Ganti PJ” untuk mengembalikannya.', confirm='Ya, Setujui Ganti PJ')
describe('clickerp.customer.transfer', 'action_reject', 'medium', 'Menolak pergantian PJ; PJ pelanggan tidak berubah.',
         effects=['Pemohon diberi tahu beserta alasannya.'], undo='Pemohon dapat mengajukan lagi.', check='Alasan wajib ditulis di “Catatan Keputusan”.')
describe('clickerp.customer.transfer', 'action_cancel_request', 'medium', 'Menarik pengajuan ganti PJ milik Anda.', undo='Ajukan lagi lewat “Ganti PJ”.')
describe('clickerp.customer.owner.wizard', 'action_confirm', 'medium', 'Mengganti PJ pelanggan, atau mengajukannya bila perlu disetujui.',
         effects=['Jendela ini memberi tahu apakah PJ langsung berganti atau menunggu persetujuan.'],
         undo='Pengajuan yang menunggu bisa ditarik; PJ yang sudah berganti diubah lewat “Ganti PJ” lagi.')


@facts('clickerp.customer.transfer', 'action_approve')
def _(transfers):
    env = transfers.env
    return [env._('%(partner)s: %(old)s diganti %(new)s.', partner=t.partner_id.name, old=t.old_owner_id.name or '-', new=t.ok_owner_id.name or '-') for t in transfers[:3]]
