"""Penjelasan tombol rekrutmen."""
from odoo.addons.clickerp_guide.action_info import asks_when, describe

describe('hr.applicant', 'action_hcm_score', 'low', 'Membuka lembar wawancara Anda untuk pelamar ini; dibuat bila belum ada.')
describe('hr.applicant', 'action_hcm_read_cv', 'low', 'Membuat draf ringkasan CV dengan layanan AI; data pribadi dibuang sebelum dikirim.',
         effects=['Draf belum masuk ke lamaran sebelum Anda menyimpannya.'])
describe('hr.job', 'action_hcm_draft_description', 'low', 'Membuat draf uraian jabatan dengan layanan AI untuk Anda periksa.')
describe('hr.job', 'action_hcm_draft_questions', 'low', 'Membuat draf pertanyaan wawancara dengan layanan AI untuk Anda periksa.')
describe('hcm.ai.draft', 'action_use', 'medium', 'Menyimpan draf AI yang sudah Anda baca ke data pelamar atau jabatan.',
         effects=['Ringkasan CV ditambahkan ke catatan; uraian jabatan dan pertanyaan mengganti isi lama.'],
         undo='Ubah isinya langsung di datanya. Isi lama yang tergantikan tidak disimpan di sini.')
describe('hcm.interview.scorecard', 'action_submit', 'medium', 'Mengirim penilaian wawancara Anda.',
         check='Semua kriteria dan saran sudah diisi.',
         undo='Tidak ada tombol untuk menariknya.')

describe('hr.applicant', 'create_employee_from_applicant', 'high', 'Menerima pelamar ini dan membuat data karyawannya.',
         effects=['Lamarannya pindah ke tahap Diterima.', 'Gaji yang disepakati diisikan ke data karyawannya.', 'Daftar masuk kerjanya dibuat.'],
         undo='Tidak ada tombol untuk membatalkannya. Data karyawan dan daftar masuk kerjanya diurus sendiri-sendiri.', check='Jabatan, gaji, dan tanggal mulai yang disepakati.', confirm='Ya, Terima Pelamar')


@asks_when('hr.applicant', 'create_employee_from_applicant')
def _(applicants):
    return not applicants.employee_id       # yang sudah menjadi karyawan hanya dibuka datanya
