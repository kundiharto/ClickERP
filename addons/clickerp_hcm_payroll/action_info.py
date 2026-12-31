"""Penjelasan tombol pemeriksaan gaji, kasbon, setoran, dan tarif."""
from odoo.tools import format_amount

from odoo.addons.clickerp_guide.action_info import describe, facts

SLIPS = ['hr.payslip', 'hr.payslip.run']

# ---------------------------------------------------------------------- pemeriksaan gaji
describe(SLIPS, 'action_send_review', 'medium', 'Menghitung yang belum dihitung, mencari kejanggalan, lalu mengirim gaji untuk diperiksa.',
         effects=['Bila masih ada yang menghalangi, gajinya tidak dikirim dan daftar masalahnya dibuka.', 'Yang berhak menyetujui mendapat tugas memeriksa.'],
         undo='Klik “Tarik untuk Diperbaiki” sebelum dikunci.')
describe(SLIPS, 'action_withdraw', 'medium', 'Menarik gaji dari pemeriksaan supaya bisa diperbaiki.',
         effects=['Persetujuan yang sudah diberikan dihapus.'],
         undo='Klik “Kirim untuk Diperiksa” lagi.')
describe(SLIPS, 'action_approve_pay', 'high', 'Menyetujui gaji yang sedang diperiksa.',
         effects=['Bila Kebijakan SDM mengunci saat disetujui, slip langsung disahkan dan tidak bisa dibuka lagi.'],
         undo='Selama belum dikunci, klik “Tarik untuk Diperbaiki”.', confirm='Ya, Setujui Gaji')
describe(SLIPS, 'action_lock_pay', 'high', 'Mengunci gaji yang sudah disetujui dan mengesahkan slipnya.',
         effects=['Slip mendapat nomor, dan draf jurnal gaji dibuat bila aturannya punya akun.', 'Data slip dipotret sebagai bukti.'],
         undo='Tidak bisa dibuka lagi. Koreksi lewat “Perbarui Slip Gaji”, yang membuat slip koreksi.', confirm='Ya, Kunci Gaji')
describe(SLIPS, 'action_find', 'low', 'Memeriksa ulang slip draf dan memperbarui daftar kejanggalannya.')


@facts('hr.payslip', 'action_approve_pay', 'action_lock_pay')
def _(slips):
    env = slips.env
    return [env._('%(count)s slip, total gaji bersih %(total)s.', count=len(slips), total=format_amount(env, sum(slips.mapped('net_wage')), slips.currency_id[:1]))]


@facts('hr.payslip.run', 'action_approve_pay', 'action_lock_pay')
def _(runs):
    env = runs.env
    slips = runs.slip_ids.filtered(lambda s: s.state == 'draft')
    return [env._('%(count)s slip, total gaji bersih %(total)s.', count=len(slips), total=format_amount(env, sum(slips.mapped('net_wage')), slips.currency_id[:1]))] if slips else []


describe('hcm.payroll.finding', 'action_accept', 'medium', 'Menerima penjelasan atas kejanggalan ini.',
         check='Penjelasannya sudah ditulis. Temuan yang menghalangi harus dibetulkan, bukan diterima.',
         undo='Klik “Buka Lagi” selama slipnya belum dikunci.')
describe('hcm.payroll.finding', 'action_reopen', 'medium', 'Membuka lagi kejanggalan yang penjelasannya sudah diterima.',
         undo='Klik “Terima” lagi.')

# ---------------------------------------------------------------------- kasbon
describe('hcm.cash.advance', 'action_submit', 'medium', 'Mengajukan kasbon ini untuk diputuskan.',
         effects=['Yang berhak menyetujui mendapat tugas.'],
         undo='Klik “Tarik ke Draf” selama belum diputuskan.')
describe('hcm.cash.advance', 'action_withdraw', 'medium', 'Menarik kasbon yang belum diputuskan kembali ke draf.',
         undo='Klik “Ajukan” lagi.')
describe('hcm.cash.advance', 'action_approve', 'high', 'Menyetujui kasbon ini supaya bisa dibayarkan.',
         effects=['Bila kas dan akun kasbon sudah diatur, draf pembayarannya dibuat. Uang belum keluar.'],
         undo='Klik “Batalkan” selama uangnya belum dibayarkan.', confirm='Ya, Setujui Kasbon')
describe('hcm.cash.advance', 'action_reject', 'medium', 'Menolak kasbon ini dengan alasan yang sudah ditulis.',
         effects=['Karyawan yang punya akun dikirimi alasannya.'],
         undo='Tidak bisa dibuka lagi. Ajukan kasbon baru.')
describe('hcm.cash.advance', 'action_cancel', 'high', 'Membatalkan kasbon yang uangnya belum keluar.',
         effects=['Draf pembayarannya ikut dibatalkan.'],
         undo='Tidak bisa dibatalkan. Ajukan kasbon baru.', confirm='Ya, Batalkan Kasbon')
describe('hcm.cash.advance', 'action_pay', 'medium', 'Membuka pembayaran kasbon, atau isian kas dan akunnya bila belum diatur.',
         effects=['Draf pembayaran dibuat bila belum ada. Uang baru tercatat keluar setelah pembayarannya dikonfirmasi.'],
         undo='Batalkan draf pembayarannya.')
describe('hcm.advance.account', 'action_apply', 'medium', 'Menyimpan kas dan akun kasbon untuk seterusnya, lalu membuka pembayarannya.',
         effects=['Bila akunnya dikosongkan, akun Piutang Kasbon Karyawan baru dibuat.', 'Draf pembayaran dibuat.'],
         undo='Kas dan akunnya bisa diganti di Kebijakan SDM.')
describe('hcm.cash.advance', 'action_settle', 'medium', 'Menyiapkan draf penerimaan untuk sisa kasbon yang dilunasi di luar gaji.',
         effects=['Sisa kasbon baru berkurang setelah pembayarannya dikonfirmasi.'],
         undo='Batalkan draf pembayarannya.')
describe('hcm.cash.advance', 'action_deduct_all', 'medium', 'Memajukan semua cicilan yang belum terpotong supaya ikut slip gaji berikutnya.',
         undo='Tidak ada tombol untuk membagi ulang cicilannya.', confirm='Ya, Potong Semua Sisanya')


@facts('hcm.cash.advance', 'action_approve', 'action_cancel', 'action_deduct_all')
def _(advances):
    env = advances.env
    field = 'remaining' if all(a.state == 'paid' for a in advances) else 'amount'
    return [env._('%(name)s: %(amount)s.', name=a.employee_id.name, amount=format_amount(env, a[field], a.currency_id)) for a in advances[:3]]


# ---------------------------------------------------------------------- setoran dan tarif
describe('hcm.deposit', 'action_mark_deposited', 'medium', 'Mencatat setoran ini sudah disetor, memakai nomor bukti yang diisi.',
         effects=['Tugas pengingatnya ditutup.'],
         undo='Klik “Batalkan Tanda Setor”.')
describe('hcm.deposit', 'action_unmark', 'medium', 'Mencabut tanda setor manual; setoran dihitung lagi dari pembukuan.',
         effects=['Bila pembayarannya tidak dibukukan, setoran kembali dianggap belum disetor.'],
         undo='Klik “Sudah Disetor” lagi.', confirm='Ya, Batalkan Tanda Setor')
describe('hr.rule.parameter.value', 'action_verify', 'medium', 'Menyatakan atas nama Anda bahwa angka ini cocok dengan sumber resminya.',
         effects=['Dicatat di riwayat akses.'],
         undo='Tidak ada tombol untuk mencabutnya. Tandanya hilang bila angka atau tanggal berlakunya diubah.')
