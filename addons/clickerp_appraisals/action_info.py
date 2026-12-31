"""Penjelasan tombol penilaian."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('hr.appraisal', 'action_confirm', 'medium', 'Memulai penilaian yang masih draf dan menugaskan penilainya.',
         effects=['Karyawan dan penilai mendapat pesan di aplikasi atau email.', 'Penilai yang punya akun mendapat tugas mengisi umpan balik.'],
         undo='Klik “Reset” selama penilaiannya belum selesai.')
describe('hr.appraisal', 'action_done', 'medium', 'Menandai penilaian selesai dan menerapkan hasil keahlian ke data karyawan.',
         effects=['Tugas penilaian yang masih terbuka ditutup.'],
         undo='Klik “Buka Kembali”. Keahlian yang sudah diterapkan tetap di data karyawan.')
describe('hr.appraisal', 'action_reopen', 'medium', 'Membuka lagi penilaian yang sudah selesai supaya bisa diubah.',
         undo='Klik “Tandai Selesai” lagi.')
describe('hr.appraisal', 'action_reset', 'high', 'Mengembalikan penilaian ke draf dan mengosongkan isinya.',
         effects=['Catatan dan umpan balik yang sudah diketik diganti teks awal templat.', 'Indikator dan penyesuaian nilai, bila ada, dihapus.'],
         undo='Tidak bisa dibatalkan. Isinya harus diketik ulang.', confirm='Ya, Reset Penilaian')


@facts('hr.appraisal', 'action_reset')
def _(records):
    return [records.env._('Penilaian %s.', name) for name in records[:5].employee_id.mapped('name')]


describe('hr.appraisal.skill', 'action_recommend_goal', 'medium', 'Membuat sasaran untuk meningkatkan keahlian ini, dengan tenggat tiga bulan.',
         undo='Hapus sasarannya dari daftar sasaran.')
describe('hr.appraisal.campaign', 'action_schedule', 'medium', 'Membuat penilaian draf untuk karyawan yang masuk kampanye ini.',
         effects=['Yang sudah punya penilaian serupa tidak digandakan.'],
         undo='Hapus penilaian draf yang tidak diperlukan.')
describe('hr.appraisal.campaign', 'action_schedule_notify', 'medium', 'Membuat penilaian untuk karyawan terpilih, langsung memulainya, dan mengabari mereka.',
         effects=['Karyawan dan penilainya mendapat pesan; penilai mendapat tugas.'],
         undo='Klik “Reset” pada penilaiannya. Pesan yang sudah terkirim tidak bisa ditarik.')
describe('hr.appraisal.feedback.wizard', 'action_send', 'high', 'Mengirim permintaan umpan balik 360 kepada orang yang dipilih.',
         effects=['Tiap orang menerima tautan survei.', 'Nama penerimanya dicatat di riwayat penilaian.'],
         undo='Tidak bisa ditarik setelah terkirim.',
         opens='Jendela ini sudah menampilkan penerima dan tenggatnya untuk diperiksa')

describe('hr.appraisal.goal', 'action_mark_done', 'medium', 'Menandai sasaran ini tercapai 100%; bila punya sub-sasaran, semuanya ikut.',
         undo='Ubah kemajuannya di sasaran.')
describe('hr.appraisal.goal', 'action_save_as_template', 'medium', 'Menyalin sasaran ini tanpa nama karyawan ke pustaka templat.',
         undo='Hapus templatnya dari pustaka.')
describe('hr.appraisal.goal.assign', 'action_assign', 'medium', 'Membuat sasaran dari templat untuk setiap karyawan yang dipilih.',
         undo='Hapus sasaran yang tidak diperlukan.')
describe('hr.appraisal.settings', 'action_save', 'medium', 'Menyimpan pengaturan penilaian untuk perusahaan.',
         undo='Ubah lagi pengaturannya.')
describe('survey.user_input', 'action_resend_appraisal_feedback', 'high', 'Mengirim ulang undangan umpan balik kepada yang belum selesai mengisi.',
         undo='Tidak bisa ditarik setelah terkirim.', confirm='Ya, Kirim Ulang Undangan')


@facts('survey.user_input', 'action_resend_appraisal_feedback')
def _(answers):
    waiting = answers.filtered(lambda a: a.appraisal_id and a.state != 'done')
    return [answers.env._('%s undangan akan dikirim ulang.', len(waiting))]
