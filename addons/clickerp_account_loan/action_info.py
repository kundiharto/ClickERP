"""Penjelasan tombol pinjaman."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

LOAN = 'account.loan'
LINE = 'account.loan.line'
MUTATION = 'account.bank.statement.line'
UNDO_LOAN = 'Klik “Setel Ulang ke Draf” selama belum ada angsuran yang diposting.'

describe(LOAN, 'action_compute', 'medium', 'Menyusun ulang jadwal angsuran dari jumlah, bunga, tenor, dan metodenya.',
         effects=['Jadwal yang ada diganti seluruhnya.'], undo='Jadwal lama tidak disimpan; ubah isiannya lalu klik “Hitung” lagi.')
describe(LOAN, 'action_confirm', 'high', 'Menjalankan pinjaman: menyiapkan entri angsuran dan mencatat pencairannya.',
         effects=['Entri angsuran dibuat sebagai draf; yang jatuh tempo diposting atau menunggu mutasi bank.',
                  'Pencairan langsung dibukukan kecuali menunggu mutasi bank atau sudah tercatat.'],
         undo=UNDO_LOAN, check='Jumlah, bunga, tanggal, dan akunnya.', confirm='Ya, Validasi Pinjaman')
describe(LOAN, 'action_close', 'medium', 'Menandai pinjaman selesai setelah semua angsurannya dibukukan.',
         undo='Tidak ada tombol untuk membukanya lagi.')
describe(LOAN, 'action_draft', 'high', 'Mengembalikan pinjaman ke draf dan membongkar entri yang dibuatnya.',
         effects=['Jurnal pencairan dan entri angsuran dihapus atau dibatalkan.', 'Mutasi bank yang sudah dicocokkan dilepas lagi.'],
         undo='Klik “Validasi” lagi.', confirm='Ya, Kembalikan ke Draf')
describe(LOAN, 'action_cancel', 'medium', 'Membatalkan pinjaman yang masih draf.', undo='Klik “Setel Ulang ke Draf”.')
describe(LOAN, 'action_book_disbursement', 'high', 'Membukukan pencairan ke akun bank atau kas tanpa menunggu mutasi.',
         effects=['Jurnalnya langsung diposting bertanggal pinjaman.'], undo=UNDO_LOAN,
         check='Mutasi banknya tidak akan diimpor; kalau diimpor, uangnya tercatat dua kali.', confirm='Ya, Catat Pencairan')
describe(LOAN, 'action_disbursement_before', 'medium', 'Menandai pencairannya sudah ada di pembukuan, tanpa jurnal baru.',
         undo='Hilangkan centang “Pencairan Sudah Dicatat” di pinjamannya.')
describe(MUTATION, 'action_book_loan_disbursement', 'high', 'Membukukan mutasi bank ini sebagai pencairan pinjaman.',
         undo='Di Rekonsiliasi, klik “Batalkan” pada mutasinya.', confirm='Ya, Cocokkan Pencairan')
describe(MUTATION, 'action_book_loan_installment', 'high', 'Membukukan mutasi bank ini sebagai pembayaran angsuran.',
         effects=['Pokok masuk ke akun utang dan bunga ke akun beban.'],
         undo='Di Rekonsiliasi, klik “Batalkan” pada mutasinya.', confirm='Ya, Cocokkan Angsuran')
describe(LOAN, 'action_book_installments', 'high', 'Memposting semua angsuran yang menunggu tanpa mutasi bank.',
         effects=['Angsuran yang mutasinya sudah ada dilewati.'],
         undo='Jurnalnya bisa dikembalikan ke draf selama periodenya belum dikunci.',
         check='Mutasi banknya tidak akan diimpor; kalau diimpor, uangnya tercatat dua kali.', confirm='Ya, Catat Angsuran')
describe(LINE, 'action_book_without_mutation', 'high', 'Memposting angsuran ini ke akun bank pinjaman tanpa mutasi.',
         undo='Jurnalnya bisa dikembalikan ke draf selama periodenya belum dikunci.',
         check='Mutasi banknya tidak akan diimpor; kalau diimpor, uangnya tercatat dua kali.', confirm='Ya, Catat Angsuran')
describe(LINE, 'action_mark_booked', 'high', 'Menutup angsuran yang sudah ada di pembukuan dengan jumlah lain, tanpa entri baru.',
         effects=['Entri draf angsurannya dibuang.'], undo=UNDO_LOAN, confirm='Ya, Tandai Dibukukan')


def _money(records, value, currency):
    return formatLang(records.env, value, currency_obj=currency)


@facts(LOAN, 'action_confirm')
def _(loans):
    return [loans.env._('%(name)s: %(amount)s dalam %(count)s angsuran.', name=loan.name, amount=_money(loan, loan.amount, loan.currency_id), count=loan.duration)
            for loan in loans[:3]]


@facts(LINE, 'action_book_without_mutation')
def _(lines):
    return [lines.env._('Angsuran %(no)s: %(amount)s.', no=line.sequence, amount=_money(line, line.payment, line.currency_id)) for line in lines[:3]]


@facts(MUTATION, 'action_book_loan_disbursement', 'action_book_loan_installment')
def _(lines):
    return [lines.env._('Mutasi %(label)s: %(amount)s.', label=line.payment_ref or '-',
                        amount=_money(line, abs(line.amount), line.journal_id.currency_id or line.company_id.currency_id)) for line in lines[:3]]
