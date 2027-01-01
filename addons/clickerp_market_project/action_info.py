"""Penjelasan tombol proyek pasar."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe, facts

P = 'clickerp.market.project'
ASKERS = ['crm.lead', 'pi.inquiry']
describe(ASKERS, 'action_market_link', 'medium', 'Menautkan permintaan ini ke proyek pasar yang diduga cocok.',
         effects=['PJ pelanggannya tidak berubah.'], undo='Ubah atau kosongkan isian “Proyek Pasar”.')
describe(ASKERS, 'action_market_other', 'medium', 'Menandai bahwa permintaan ini bukan bagian dari proyek yang diduga.',
         undo='Tidak bisa dibatalkan; proyek masih bisa dipilih sendiri di isian “Proyek Pasar”.')
describe('crm.lead', 'action_make_project', 'medium', 'Membuat proyek pasar dari peluang ini dengan isian yang terbawa.',
         effects=['Bila sudah punya proyek, proyeknya hanya dibuka.'], undo='Proyeknya bisa dibatalkan lewat “Batalkan” di halaman proyek.')
describe('clickerp.market.match', 'action_link', 'critical', 'Menautkan ke proyek ini, atau menggabungkan dua proyek bila keduanya diduga ganda.',
         effects=['Pada dugaan ganda, satu proyek dipertahankan dan yang lain ditutup sebagai digabung.', 'PJ pelanggan tidak berubah.'],
         undo='Penggabungan proyek tidak bisa dibatalkan. Tautan permintaan bisa diubah di isian “Proyek Pasar”.',
         check='Pastikan memang proyek yang sama.', confirm='Ya, Tautkan ke Proyek')
describe('clickerp.market.match', 'action_other', 'medium', 'Menandai dugaan kecocokan ini bukan proyek yang sama.', undo='Tidak bisa dibuka lagi.')

describe(P, 'action_submit', 'medium', 'Mengajukan proyek untuk diperiksa Manajer Penjualan.',
         effects=['Pemeriksa mendapat pengingat.'], undo='Tidak ada tombol untuk menarik pengajuan; pemeriksa yang memutuskan.')
describe(P, 'action_verify', 'high', 'Menyatakan proyek terverifikasi dan layak dikerjakan.',
         effects=['Pendaftar dan pihak terkait diberi tahu.'], undo='Tidak ada tombol menarik verifikasi; proyek yang dibatalkan lalu dibuka lagi diperiksa ulang.',
         check='Bukti dan dugaan proyek ganda sudah diperiksa.', confirm='Ya, Verifikasi Proyek')
describe(P, 'action_need_more', 'medium', 'Mengembalikan proyek untuk dilengkapi buktinya.', effects=['Pendaftar diberi tahu.'],
         undo='Setelah dilengkapi, proyek bisa diajukan lagi.', check='Tulis alasannya di “Catatan Pemeriksaan”.')
describe(P, 'action_reject', 'medium', 'Menolak hasil pemeriksaan proyek.', effects=['Pendaftar diberi tahu.'],
         undo='Proyek bisa diajukan lagi.', check='Tulis alasannya di “Catatan Pemeriksaan”.')
describe(P, 'action_develop', 'medium', 'Memajukan proyek ke tahap Pengembangan.', undo='Tidak ada tombol untuk mundur ke tahap sebelumnya.')
describe(P, 'action_procure', 'medium', 'Memajukan proyek ke tahap Pengadaan.', undo='Tidak ada tombol untuk mundur ke tahap sebelumnya.')
describe(P, 'action_execute', 'medium', 'Memajukan proyek ke tahap Pelaksanaan.', undo='Tidak ada tombol untuk mundur ke tahap sebelumnya.')
describe(P, 'action_close', 'high', 'Menutup proyek untuk seterusnya.', undo='Tidak bisa dibuka lagi.', confirm='Ya, Tutup Proyek')
describe(P, 'action_reopen', 'medium', 'Membuka lagi proyek yang batal atau ditidurkan untuk diperiksa ulang.',
         effects=['Proyek kembali ke tahap Terdaftar dan verifikasinya diulang.', 'Penemunya tidak berubah.'], undo='Klik “Batalkan” lagi.')
describe('clickerp.market.winner', 'action_confirm', 'medium', 'Mencatat pemenang proyek dan memajukannya ke tahap Ada Pemenang.',
         undo='Tidak ada tombol untuk menghapus tahapnya; catatan pemenang bisa diperbaiki di daftar pihaknya.')
describe('clickerp.market.reason', 'action_confirm', 'medium', 'Menjalankan pembatalan, peniduran, atau ganti PJ proyek dengan alasan.',
         effects=['Alasannya dicatat di riwayat proyek.'],
         undo='Proyek yang batal atau tidur bisa dibuka lewat “Buka Lagi”; PJ diganti lagi lewat “Ganti PJ”.')


@facts('clickerp.market.match', 'action_link')
def _(matches):
    env = matches.env
    return [env._('Dugaan ganda: %(a)s dan %(b)s akan digabung.', a=m.project_id.display_name, b=m.twin_id.display_name) for m in matches[:1] if m.kind == 'twin']


@asks_when('clickerp.market.match', 'action_link')
def _(matches):
    return matches.kind == 'twin'


HANDOVER = 'clickerp.market.handover'
describe(HANDOVER, 'action_approve', 'high', 'Menyetujui pergantian PJ proyek dan langsung menerapkannya.',
         effects=['PJ proyeknya menjadi orang di “PJ yang Ditetapkan”.', 'PJ lama tetap menjadi anggota proyek, dan semua pihak dikabari.'],
         undo='Ganti lagi lewat “Ganti PJ” di proyeknya.', confirm='Ya, Ganti PJ Proyek')
describe(HANDOVER, 'action_reject', 'medium', 'Menolak pergantian PJ proyek ini.', effects=['PJ-nya tetap, dan pengajunya dikabari.'], undo='Ajukan lagi lewat “Ganti PJ” di proyeknya.')


@facts(HANDOVER, 'action_approve')
def _(handovers):
    env = handovers.env
    return [env._('%(a)s → %(b)s, yang diusulkan %(c)s.', a=h.old_id.name or '-', b=h._owner().name, c=h.new_id.name) for h in handovers.sudo()[:3]]
