"""Penjelasan tombol kebijakan penggajian, lembur, kehadiran, THR, dan email slip."""
from odoo.tools import format_date

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('hr.payroll.policy', 'action_activate', 'high', 'Memberlakukan kebijakan ini untuk perhitungan gaji sejak tanggal mulainya.',
         effects=['Slip yang dihitung sesudah ini memakainya.', 'Slip yang sudah divalidasi tidak berubah.'],
         undo='Klik “Hentikan”.', confirm='Ya, Berlakukan Kebijakan')
describe('hr.payroll.policy', 'action_deactivate', 'high', 'Menghentikan kebijakan ini sehingga tidak dipakai lagi saat menghitung gaji.',
         effects=['Slip yang dihitung sesudah ini tidak memakainya, termasuk untuk bulan yang lalu.'],
         undo='Klik “Berlakukan” lagi.',
         check='Bila hanya aturannya yang berganti, pakai “Ubah Mulai Bulan Depan”.', confirm='Ya, Hentikan Kebijakan')
describe('hr.payroll.policy', 'action_new_version', 'medium', 'Membuat salinan kebijakan yang belum berlaku, dengan tanggal mulai bulan depan.',
         effects=['Salinannya baru dipakai sesudah Anda klik “Berlakukan”.'],
         undo='Hapus salinannya selama belum diberlakukan.')


@facts('hr.payroll.policy', 'action_activate', 'action_deactivate')
def _(policies):
    env = policies.env
    return [env._('%(name)s, berlaku mulai %(date)s.', name=p.name, date=format_date(env, p.date_from)) for p in policies[:3]]


describe('hr.overtime.request', 'action_submit', 'medium', 'Mengajukan lembur ini untuk diputuskan.',
         effects=['Bila penyetujunya sudah terisi, ia mendapat tugas untuk memutuskannya.'],
         undo='Klik “Kembalikan ke Draf” selama belum diputuskan.')
describe('hr.overtime.request', 'action_approve', 'medium', 'Menyetujui lembur ini supaya bisa dihitung dalam gaji.',
         effects=['Karyawan yang punya akun diberi tahu.', 'Slip draf yang terdampak ditandai perlu dihitung ulang.'],
         undo='Klik “Kembalikan ke Draf” selama lemburnya belum masuk slip gaji.')
describe('hr.overtime.request', 'action_refuse', 'medium', 'Menolak lembur ini sehingga tidak dibayar.',
         effects=['Karyawan yang punya akun diberi tahu.'],
         undo='Atasan atau petugas penggajian bisa klik “Kembalikan ke Draf”.')
describe('hr.overtime.request', 'action_reset', 'medium', 'Mengembalikan lembur ke draf supaya bisa diubah atau diputuskan ulang.',
         effects=['Keputusan sebelumnya dihapus.', 'Slip draf yang terdampak ditandai perlu dihitung ulang.'],
         undo='Klik “Ajukan” lagi.')

# keputusan kehadiran: slip draf yang memuat harinya langsung dihitung ulang
describe('hr.attendance.exception', 'action_deduct', 'medium', 'Memutuskan kejadian ini dipotong dari gaji.',
         effects=['Slip draf yang memuat hari itu langsung dihitung ulang.'], undo='Pilih keputusan lain.')
describe('hr.attendance.exception', 'action_duty', 'medium', 'Mencatat ketidakhadiran ini sebagai dinas luar.',
         effects=['Slip draf yang memuat hari itu langsung dihitung ulang.'], undo='Pilih keputusan lain.')
describe('hr.attendance.exception', 'action_forgot', 'medium', 'Mencatat ketidakhadiran ini sebagai lupa absen.',
         effects=['Slip draf yang memuat hari itu langsung dihitung ulang.'], undo='Pilih keputusan lain.')
describe('hr.attendance.exception', 'action_excuse', 'medium', 'Memutuskan kejadian ini tidak dipotong dari gaji.',
         effects=['Slip draf yang memuat hari itu langsung dihitung ulang.'], undo='Pilih keputusan lain.')

describe('hr.thr.wizard', 'action_create', 'medium', 'Membuat penyesuaian gaji berisi THR untuk karyawan yang dicentang.',
         effects=['THR ikut ke slip gaji sesuai tanggal mulainya.'],
         undo='Klik “Selesai” pada penyesuaiannya sebelum ikut slip gaji.')

describe('hr.payslip', 'action_send_slip', 'high', 'Mengirim slip gaji ini ke email karyawannya.',
         effects=['Emailnya masuk antrean kirim.', 'Bila alamat email atau sandi berkasnya belum lengkap, slip tidak dikirim dan namanya disebutkan.'],
         undo='Tidak bisa ditarik setelah email terkirim.', confirm='Ya, Kirim Slip Gaji')
describe('hr.payslip.run', 'action_send_slips', 'high', 'Mengirim slip gaji di pay run ini ke email masing-masing karyawan.',
         effects=['Yang sudah terkirim atau masih dalam antrean tidak dikirim lagi.', 'Yang datanya belum lengkap disebutkan dan tidak dikirim.'],
         undo='Tidak bisa ditarik setelah email terkirim.', confirm='Ya, Kirim Slip Gaji')


@facts('hr.payslip', 'action_send_slip')
def _(slips):
    env = slips.env
    again = slips.filtered(lambda s: s.email_status == 'sent')
    return [env._('%s slip sudah pernah terkirim dan akan dikirim lagi.', len(again))] if again else []


@facts('hr.payslip.run', 'action_send_slips')
def _(runs):
    slips = runs.slip_ids.filtered(lambda s: s.state in ('validated', 'paid') and not s.refund_of_id and s.email_status in ('no', 'failed'))
    return [runs.env._('%s slip akan dikirim.', len(slips))]
