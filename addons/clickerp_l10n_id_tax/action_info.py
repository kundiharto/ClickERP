"""Penjelasan tombol pajak Indonesia."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

SLIP = 'clickerp.tax.withholding'
PERIOD = 'clickerp.tax.vat.period'
IMPORT = 'clickerp.tax.number.import'

describe(SLIP, 'action_issue', 'medium', 'Memberi nomor pada bukti potong dan menandainya terbit.', undo='Klik “Batalkan” bila keliru.')
describe(SLIP, 'action_cancel', 'high', 'Membatalkan bukti potong ini.',
         effects=['Bila punya jurnal utang pajak, jurnalnya ikut dibatalkan dan pelunasannya ke utang vendor dilepas.'],
         undo='Tidak bisa dibatalkan; buat bukti potong baru bila masih diperlukan.', confirm='Ya, Batalkan Bukti Potong')


@facts(SLIP, 'action_cancel')
def _(slips):
    env = slips.env
    return [env._('%(name)s · %(partner)s · PPh %(amount)s', name=slip.name or '-', partner=slip.partner_id.name,
                  amount=formatLang(env, slip.amount, currency_obj=slip.currency_id)) for slip in slips[:3]]


describe('account.move', 'action_set_collector_code', 'medium', 'Mengganti kode transaksi Faktur Pajak menjadi kode pemungut PPN.',
         effects=['Kode yang sama diingat di pelanggannya, bila Anda berhak mengubah kontak.'],
         undo='Ubah lagi Kode Transaksinya selama Faktur Pajaknya belum dibuat.')
describe('account.move', 'action_fp_done', 'medium', 'Mencatat bahwa Faktur Pajaknya sudah diurus di Coretax dan melepas nomor lamanya.',
         undo='Tidak ada tombol pembatalnya; nomor lamanya tetap tercatat di riwayat.', check='Sudah benar-benar diurus di Coretax.')
describe('clickerp.tax.fp.answer', 'action_confirm', 'high', 'Mengembalikan faktur ke draf sambil mencatat keadaan Faktur Pajaknya di Coretax.',
         effects=['Bila belum diurus, Anda akan diingatkan.'], undo='Konfirmasi fakturnya lagi.',
         opens='Jendela ini menanyakan keadaan Faktur Pajaknya dulu.')

describe('clickerp.tax.number.import.start', 'action_read', 'low', 'Membaca berkas Coretax dan menampilkan hasil pencocokan; belum ada nomor yang diisi.')
describe(IMPORT, 'action_reread', 'low', 'Mencocokkan ulang berkas sesuai pilihan kolom; belum ada nomor yang diisi.')
describe(IMPORT, 'action_apply', 'medium', 'Mengisikan nomor resmi ke dokumen pada baris yang dicentang.',
         effects=['Tanggal faktur pajak yang kosong ikut dilengkapi bila masanya belum ditutup.'],
         undo='Klik “Batalkan Impor” selama masanya belum ditutup.')
describe(IMPORT, 'action_undo', 'medium', 'Mengosongkan lagi nomor yang diisi impor ini.',
         effects=['Nomor yang sudah diubah orang lain dibiarkan.'],
         undo='Unggah berkasnya lagi untuk mengisi ulang.', confirm='Ya, Kosongkan Nomor')

describe('clickerp.tax.config', 'action_autofill_ppn', 'medium', 'Mengisi akun PPN yang masih kosong dari pengaturan pajak PPN.',
         undo='Ubah akunnya langsung di halaman ini.')
describe(PERIOD, 'action_compute', 'low', 'Menyusun ulang rekap masa ini dari dokumen yang sudah dibukukan.')
describe(PERIOD, 'action_close', 'high', 'Menutup Masa PPN dan memposting jurnal penutupnya.',
         effects=['Masa sebelumnya harus sudah ditutup.', 'Rekapnya dihitung ulang lebih dulu.'],
         undo='Administrator Pajak bisa klik “Buka Kembali”.',
         opens='Tampilannya bertanya sendiri, atau membuka jendela alasan bila masih ada faktur bermasalah.')
describe('clickerp.tax.vat.close', 'action_confirm', 'high', 'Tetap menutup Masa PPN walau masih ada faktur bermasalah, lalu memposting jurnal penutupnya.',
         effects=['Alasannya dicatat di riwayat masa itu.'], undo='Administrator Pajak bisa klik “Buka Kembali”.',
         opens='Jendela ini menampilkan masalahnya dan meminta alasan.')
describe(PERIOD, 'action_reopen', 'high', 'Membuka kembali Masa PPN yang sudah ditutup.',
         effects=['Jurnal penutupnya dibatalkan.', 'Masa yang lebih baru harus dibuka lebih dulu.'],
         undo='Klik “Tutup Masa PPN” lagi.', confirm='Ya, Buka Masa PPN')
