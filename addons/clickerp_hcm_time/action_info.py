"""Penjelasan tombol absensi, koreksi, hari libur, dan hak cuti."""
from odoo.addons.clickerp_guide.action_info import describe

describe('hcm.attendance.correction', 'action_submit', 'medium', 'Mengajukan koreksi absen ini untuk diputuskan.',
         effects=['Penyetujunya mendapat tugas, bila sudah ditentukan.'],
         undo='Klik “Tarik ke Draf” selama belum disetujui.')
describe('hcm.attendance.correction', 'action_approve', 'medium', 'Menyetujui koreksi dan mengganti absensi hari itu dengan jam yang disetujui.',
         effects=['Catatan absensi hari itu menjadi satu.', 'Slip draf yang terdampak ditandai perlu dihitung ulang.'],
         undo='Tidak bisa dibatalkan. Ajukan koreksi baru bila jamnya keliru.')
describe('hcm.attendance.correction', 'action_refuse', 'medium', 'Menolak koreksi absen ini dengan alasan yang sudah ditulis.',
         effects=['Absensinya tidak berubah.'],
         undo='Pengaju bisa klik “Tarik ke Draf”, lalu mengajukan lagi.')
describe('hcm.attendance.correction', 'action_reset', 'medium', 'Menarik koreksi kembali ke draf supaya bisa diubah.',
         undo='Klik “Ajukan” lagi.')


describe('hcm.attendance.issue', 'action_ignore', 'medium', 'Menandai masalah absensi ini dibiarkan.',
         undo='Klik “Buka Lagi”.')
describe('hcm.attendance.issue', 'action_reopen', 'medium', 'Membuka lagi masalah absensi yang sebelumnya dibiarkan.',
         undo='Klik “Biarkan”.')

describe('hcm.attendance.import', 'action_check', 'low', 'Membaca ulang berkas dan memperbarui daftar barisnya tanpa memasukkan apa pun.')
describe('hcm.attendance.import', 'action_import', 'medium', 'Memasukkan baris yang siap dari berkas ini ke Absensi.',
         effects=['Absen masuk yang belum punya jam keluar dilengkapi.', 'Baris yang sudah tercatat atau bermasalah tidak dimasukkan.'],
         undo='Tidak ada tombol untuk membatalkan sekaligus. Betulkan lewat koreksi absensi.')

describe('hcm.holiday.load', 'action_save', 'high', 'Menyimpan hari libur yang terbaca ke kalender perusahaan.',
         effects=['Tanggal yang sudah tercatat hanya diperbarui.',
                  'Bila cuti bersama diatur memotong jatah, cuti yang langsung disetujui dibuat untuk karyawan.'],
         undo='Tidak ada tombol untuk membatalkan sekaligus. Libur dan cuti yang terbentuk diurus satu per satu.',
         opens='Jendela ini sudah menampilkan tanggal yang terbaca untuk diperiksa')

describe('hr.leave', 'action_hcm_waive_document', 'medium', 'Menandai cuti ini tidak perlu berkas pendukung.',
         undo='Tidak ada tombol untuk membatalkan tanda ini.')
describe('hcm.leave.document', 'action_save', 'medium', 'Menambahkan berkas ini ke pengajuan cuti.',
         undo='Tidak ada tombol untuk menariknya dari jendela ini.')
describe('hcm.policy', 'action_give_annual', 'medium', 'Memberi hak cuti tahun ini kepada karyawan yang berhak dan belum mendapatnya.',
         effects=['Karyawan tanpa tanggal mulai kontrak dilewati.', 'Yang sudah mendapatnya tidak diberi dua kali.'],
         undo='Tidak ada tombol untuk menariknya sekaligus. Hak cuti diatur per karyawan.')
