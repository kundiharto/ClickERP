"""Penjelasan tombol penagihan dan penghapusan piutang."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

PARTNER = 'res.partner'
SENT = 'Email yang sudah terkirim tidak bisa ditarik.'

describe(PARTNER, 'clickerp_followup_process', 'high', 'Menjalankan tingkat pengingat yang sudah waktunya untuk pelanggan ini.',
         effects=['Bila tingkatnya memakai email, pengingatnya dikirim ke pelanggan.', 'Bila tingkatnya membuat tugas, tugasnya dijadwalkan.'],
         undo=SENT, confirm='Ya, Proses Pengingat')
describe(PARTNER, 'action_clickerp_followup_run', 'high', 'Menjalankan tingkat pengingat yang sudah waktunya untuk pelanggan yang dipilih.',
         effects=['Bila tingkatnya memakai email, pengingatnya dikirim ke pelanggan.', 'Yang belum waktunya dilewati dan disebut jumlahnya.'],
         undo=SENT, confirm='Ya, Proses Pengingat')


@facts(PARTNER, 'clickerp_followup_process', 'action_clickerp_followup_run')
def _(partners):
    env = partners.env
    late = sum(1 for partner in partners[:200] if partner._clickerp_overdue_invoices())
    return [env._('%(late)s dari %(count)s pelanggan punya faktur jatuh tempo yang tidak ditunda.', late=late, count=len(partners))]


describe('clickerp.followup.hold', 'action_hold', 'medium', 'Menunda penagihan faktur ini sampai tanggal yang dipilih.',
         effects=['Alasannya dicatat di riwayat faktur.'], undo='Klik “Lanjutkan Penagihan” di fakturnya.')
describe('account.move', 'action_clickerp_followup_resume', 'medium', 'Mencabut penundaan supaya faktur ini ditagih lagi.',
         undo='Klik “Tunda Penagihan” lagi.')


RESTORE = 'Membalik jurnal penghapusan supaya piutangnya kembali harus dibayar.'
AGAIN = 'Bila perlu dihapus lagi, ajukan lewat “Hapus Piutang”.'
POSTED = ['Jurnal pembaliknya diposting bertanggal hari ini.']
describe('clickerp.bad.debt', 'action_restore', 'high', RESTORE, effects=POSTED, undo=AGAIN, confirm='Ya, Pulihkan Piutang')
describe('account.move', 'action_clickerp_bad_debt_restore', 'high', RESTORE, effects=POSTED, undo=AGAIN, confirm='Ya, Pulihkan Piutang')


def _restored(debts):
    env = debts.env
    return [env._('%(invoice)s · %(partner)s · %(amount)s', invoice=debt.move_id.name, partner=debt.partner_id.name,
                  amount=formatLang(env, debt.amount, currency_obj=debt.currency_id)) for debt in debts[:3]]


@facts('clickerp.bad.debt', 'action_restore')
def _(debts):
    return _restored(debts)


@facts('account.move', 'action_clickerp_bad_debt_restore')
def _(moves):
    return _restored(moves.bad_debt_id)


describe('clickerp.bad.debt', 'action_submit', 'medium', 'Mengajukan penghapusan piutang ini ke penyetuju.',
         effects=['Piutangnya belum berubah sampai pengajuannya disetujui.', 'Pengajuannya dicatat di riwayat fakturnya.'],
         undo='Batalkan permintaannya lewat “Batalkan” di halaman persetujuan.')
