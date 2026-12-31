"""Penjelasan tombol sewa alat."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

R = 'clickerp.rental'
describe(R, 'action_bill_late', 'medium', 'Menambahkan baris biaya hari tambahan ke pesanan pelanggan.',
         undo='Keputusan ini tidak bisa dibuka lagi; jumlah barisnya bisa diubah di pesanan selama belum difakturkan.')
describe(R, 'action_return_deposit', 'medium', 'Menyiapkan pengembalian deposit: pembayaran draf untuk kas, pengajuan untuk bank.',
         undo='Selama belum diposting atau disetujui, pengembaliannya bisa dibatalkan.')
describe(R, 'action_cancel_rental', 'high', 'Membatalkan sewa satu alat; tanggalnya kosong lagi.',
         effects=['Baris sewanya di pesanan menjadi nol.', 'Pesanan lainnya tetap jalan.'],
         undo='Tidak bisa dibatalkan. Tambahkan sewa baru bila jadi disewa.', confirm='Ya, Batalkan Sewa')
describe('clickerp.rental.step', 'action_confirm', 'medium', 'Mencatat penyerahan, penerimaan kembali, atau keputusan tidak menagih hari tambahan.',
         effects=['Penerimaan kembali yang terlambat mengusulkan biaya tambahan.'], undo='Catatan yang sudah disimpan tidak bisa ditarik.')
describe('clickerp.rental.extend', 'action_confirm', 'medium', 'Memperpanjang tanggal kembali sewa.',
         effects=['Bila ada biaya, ditambahkan sebagai baris di pesanan.'], undo='Tidak ada tombol untuk memendekkan lagi.')
describe('clickerp.rental.plan', 'action_confirm', 'medium', 'Memasukkan sewa alat dan tanggalnya ke penawaran.',
         undo='Ubah atau hapus baris sewanya selama penawaran masih bisa diubah.')
describe('clickerp.rental.deposit', 'action_confirm', 'high', 'Mencatat deposit diterima dan langsung memposting penerimaannya.',
         effects=['Uangnya masuk ke akun titipan.'], undo='Tidak ada tombol batal di sewa ini; koreksi lewat dokumen pembayarannya.',
         check='Jumlah, rekening, dan tanggalnya sudah benar.', confirm='Ya, Catat Deposit')


@facts(R, 'action_cancel_rental')
def _(rentals):
    return [rentals.env._('%(tool)s untuk %(partner)s.', tool=rental.equipment_id.name, partner=rental.partner_id.display_name) for rental in rentals[:3]]


@facts('clickerp.rental.deposit', 'action_confirm')
def _(wizards):
    env = wizards.env
    return [env._('%(amount)s masuk ke %(journal)s.', amount=formatLang(env, w.amount, currency_obj=w.currency_id), journal=w.journal_id.name or '-') for w in wizards[:1]]
