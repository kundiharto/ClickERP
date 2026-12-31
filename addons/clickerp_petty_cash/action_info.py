"""Penjelasan tombol kas kecil."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

COUNT = 'clickerp.petty.count'
FIX = 'Tidak ada tombol pembatalnya di layar Kas Kecil; koreksi lewat transaksi jurnal kasnya.'
SEEN = 'Jendela isiannya sudah menampilkan jumlah dan sisa uang di laci.'

describe('clickerp.petty.expense', 'action_save', 'high', 'Membukukan pengeluaran kas kecil dan mengurangi saldo laci.',
         effects=['Transaksinya langsung dibukukan.'], undo=FIX, opens=SEEN)
describe('clickerp.petty.expense', 'action_save_new', 'high', 'Membukukan pengeluaran ini, lalu membuka isian kosong untuk yang berikutnya.',
         effects=['Transaksinya langsung dibukukan.'], undo=FIX, opens=SEEN)
describe('clickerp.petty.refill', 'action_save', 'high', 'Membukukan uang yang dimasukkan ke laci.',
         effects=['Lawannya akun transfer internal, yang tertutup saat penarikannya muncul di mutasi bank.'], undo=FIX, opens=SEEN)
describe(COUNT, 'action_submit', 'high', 'Menyimpan hasil hitung laci dan membandingkannya dengan pembukuan.',
         effects=['Selisih dalam batas langsung dibukukan.', 'Selisih di atas batas menunggu persetujuan Manajer Keuangan.'],
         undo='Yang masih menunggu bisa dibatalkan lewat “Hitung Ulang”; selisih yang sudah dibukukan tidak.',
         opens='Jendela hitungnya sudah menampilkan selisihnya.')
describe(COUNT, 'action_approve', 'high', 'Menyetujui selisih kas dan membukukannya sebagai kerugian atau pendapatan selisih.',
         undo=FIX, check='Penyebab selisihnya masuk akal.', confirm='Ya, Bukukan Selisih')
describe(COUNT, 'action_recount', 'medium', 'Membatalkan hitungan yang menunggu supaya laci bisa dihitung lagi.',
         effects=['Selisihnya tidak dibukukan.'], undo='Tidak bisa dipakai lagi; hitung laci dari awal.')


@facts(COUNT, 'action_approve')
def _(count):
    env = count.env
    return [env._('%(journal)s: selisih %(amount)s. %(reason)s', journal=count.journal_id.name,
                  amount=formatLang(env, count.difference, currency_obj=count.currency_id), reason=count.reason or '')]
