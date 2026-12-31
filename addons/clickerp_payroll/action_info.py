"""Penjelasan tombol penggajian."""
from odoo.tools import format_amount

from odoo.addons.clickerp_guide.action_info import describe, facts

# ---------------------------------------------------------------------- slip gaji
describe('hr.payslip', 'action_compute_sheet', 'medium', 'Menghitung ulang slip draf dari kontrak, hari kerja, dan penyesuaian terbaru.',
         effects=['Rincian lama diganti. Angka yang Anda ubah sendiri dipertahankan.'],
         undo='Betulkan datanya, lalu klik “Hitung” lagi.')
describe('hr.payslip', 'action_validate', 'high', 'Mengesahkan slip gaji supaya siap dibayar dan tidak bisa diubah langsung.',
         effects=['Slip mendapat nomor.', 'Bila aturan gajinya punya akun, draf jurnal gaji dibuat.',
                  'Bila Kebijakan Penggajian diatur begitu, slipnya masuk antrean email karyawan.'],
         undo='Klik “Setel ke Draf”, selama slip belum dibayar atau dikunci dan jurnalnya belum diposting.',
         confirm='Ya, Validasi Slip Gaji')
describe('hr.payslip', 'action_payslip_draft', 'medium', 'Mengembalikan slip ke draf supaya bisa dihitung atau diubah lagi.',
         effects=['Draf jurnal gajinya dihapus atau dibatalkan.'],
         undo='Klik “Validasi” lagi.',
         check='Slip yang sudah dikunci atau jurnalnya sudah diposting tidak bisa dikembalikan ke draf.')
describe('hr.payslip', 'action_payslip_cancel', 'high', 'Membatalkan slip gaji sehingga tidak dibayarkan.',
         effects=['Draf jurnal gajinya dihapus atau dibatalkan.'],
         undo='Klik “Setel ke Draf”, lalu “Validasi” lagi.',
         confirm='Ya, Batalkan Slip Gaji')
describe('hr.payslip', 'action_mark_unpaid', 'medium', 'Membatalkan tanda sudah dibayar, sehingga slip kembali berstatus Divalidasi.',
         effects=['Slip yang dibayar dalam satu transfer yang sama ikut dibuka.', 'Bonus dan potongan yang terpakai dihitung belum terpakai lagi.'],
         undo='Klik “Bayar” lagi.',
         check='Tombol ini hanya mengubah catatan; uang yang sudah ditransfer tidak ditarik kembali.')


@facts('hr.payslip', 'action_validate', 'action_payslip_cancel')
def _(slips):
    env = slips.env
    return [env._('%(count)s slip, total gaji bersih %(total)s.', count=len(slips), total=format_amount(env, sum(slips.mapped('net_wage')), slips.currency_id[:1]))]


# ---------------------------------------------------------------------- pay run
describe('hr.payslip.run', 'action_generate_slips', 'medium', 'Membuat dan menghitung slip untuk karyawan yang berhak tetapi belum ada di pay run ini.',
         undo='Slip yang masih draf bisa dihapus dari daftar slip.')
describe('hr.payslip.run', 'action_recompute', 'medium', 'Menghitung ulang semua slip draf di pay run ini dari data terbaru.',
         effects=['Rincian lama diganti. Angka yang Anda ubah sendiri dipertahankan.'],
         undo='Betulkan datanya, lalu klik “Hitung Ulang Slip” lagi.')
describe('hr.payslip.run', 'action_draft', 'medium', 'Mengembalikan slip yang sudah divalidasi di pay run ini ke draf.',
         effects=['Draf jurnal gajinya dihapus atau dibatalkan.'],
         undo='Validasi lagi pay run-nya.',
         check='Slip yang sudah dikunci atau jurnalnya sudah diposting tidak bisa dikembalikan ke draf.')
describe('hr.payslip.run', 'action_mark_unpaid', 'medium', 'Membatalkan tanda sudah dibayar pada slip di pay run ini.',
         effects=['Bonus dan potongan yang terpakai dihitung belum terpakai lagi.'],
         undo='Klik “Bayar” lagi.',
         check='Tombol ini hanya mengubah catatan; uang yang sudah ditransfer tidak ditarik kembali.')
describe('hr.payslip.run.wizard', 'action_create', 'medium', 'Membuat pay run untuk periode ini beserta slip gaji karyawan yang berhak.',
         undo='Selama slipnya masih draf, pay run dan slipnya bisa dihapus.')

# ---------------------------------------------------------------------- bayar dan koreksi
describe('hr.payslip.pay.wizard', 'action_pay', 'high', 'Menandai slip yang divalidasi sebagai dibayar; mode file bank juga membuat file transfernya.',
         effects=['Aplikasi tidak mentransfer uang.', 'Bonus dan potongan pada slip dicatat sudah terpakai.'],
         undo='Klik “Tandai Belum Dibayar” pada slip atau pay run.',
         opens='Jendela pembayaran ini sudah meminta cara dan tanggal bayar')
describe('hr.payslip.correction.wizard', 'action_correct', 'high', 'Membuat slip pembalik dari slip lama dan slip pengganti yang dihitung ulang.',
         effects=['Slip pembalik langsung divalidasi.', 'Slip pengganti masih draf.'],
         undo='Tidak ada tombol untuk membatalkannya. Periksa slip pengganti sebelum divalidasi.',
         opens='Jendela ini sudah menampilkan selisihnya sebelum disimpan')
describe('hr.payslip.correction.wizard', 'action_revert', 'high', 'Membuat slip pembalik dari slip lama tanpa membuat slip pengganti.',
         effects=['Slip pembalik langsung divalidasi.'],
         undo='Tidak ada tombol untuk membatalkannya.',
         opens='Jendela ini sudah menjelaskan yang berubah sebelum dipilih')
describe('hr.payslip.correction.wizard', 'action_keep', 'medium', 'Membiarkan slip apa adanya dan mencatat alasannya di riwayat slip.',
         effects=['Tanda perlu dikoreksi pada slip hilang.'],
         undo='Tidak ada tombol untuk memunculkan tanda itu lagi.')

# ---------------------------------------------------------------------- penyesuaian
describe('hr.salary.attachment', 'action_done', 'medium', 'Menghentikan penyesuaian ini supaya tidak lagi ikut ke slip gaji berikutnya.',
         undo='Klik “Berjalan”.')
describe('hr.salary.attachment', 'action_running', 'medium', 'Menjalankan lagi penyesuaian ini supaya ikut ke slip gaji berikutnya.',
         undo='Klik “Selesai”.')
describe('hr.salary.attachment.wizard', 'action_create', 'medium', 'Membuat penyesuaian gaji yang sama untuk setiap karyawan yang dipilih.',
         undo='Klik “Selesai” pada penyesuaiannya sebelum ikut slip gaji.')
