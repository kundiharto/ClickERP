"""Penjelasan tombol pelatihan, tambahan orang, beban kerja, dan nilai."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('hr.appraisal', 'action_hcm_refresh', 'low', 'Membaca ulang angka indikator; nilai yang diisi orang tidak ditimpa.')
describe('hcm.review.calibrate', 'action_apply', 'medium', 'Menyimpan nilai yang disesuaikan beserta alasan dan nama Anda.',
         undo='Sesuaikan lagi selama penilaiannya masih berjalan.')

describe('hcm.training', 'action_plan', 'medium', 'Menetapkan pelatihan ini sebagai direncanakan.',
         undo='Klik “Batalkan”.')
describe('hcm.training', 'action_cancel', 'medium', 'Membatalkan pelatihan ini.',
         undo='Klik “Rencanakan” lagi.')
describe('hcm.training', 'action_done', 'medium', 'Menyelesaikan pelatihan dan mencatat hasil peserta yang lulus.',
         effects=['Riwayat karyawan yang lulus ditambah pelatihan ini.', 'Bila pelatihan menyebut keahlian dan tingkatnya, keahlian peserta lulus diperbarui.'],
         undo='Tidak ada tombol untuk membukanya lagi.',
         check='Hasil setiap peserta sudah benar.')


describe('hcm.manpower.request', 'action_submit', 'medium', 'Mengajukan permintaan tambahan orang ini.',
         effects=['Yang berhak menyetujui mendapat tugas.'],
         undo='Pengaju bisa klik “Tarik Kembali” selama belum diputuskan.')
describe('hcm.manpower.request', 'action_withdraw', 'medium', 'Menarik permintaan kembali ke draf.',
         undo='Klik “Ajukan” lagi.')
describe('hcm.manpower.request', 'action_approve', 'high', 'Menyetujui permintaan dan menambah target rekrutmen pada jabatannya.',
         effects=['Lowongannya tidak langsung diumumkan.'],
         undo='Tidak bisa dibatalkan. Target rekrutmen bisa diubah di data jabatan.', confirm='Ya, Setujui Tambahan Orang')
describe('hcm.manpower.request', 'action_reject', 'medium', 'Menolak permintaan ini dengan alasan yang sudah ditulis.',
         undo='Tidak bisa dibuka lagi. Buat permintaan baru.')


@facts('hcm.manpower.request', 'action_approve')
def _(requests):
    return [requests.env._('%(job)s: tambah %(count)s orang.', job=r.job_id.name, count=r.count) for r in requests[:3]]


describe('hcm.workload.signal', 'action_tell_manager', 'medium', 'Meminta atasan karyawan meninjau beban kerjanya.',
         effects=['Atasan mendapat tugas bertenggat tiga hari.', 'Sinyal ini ditandai sudah ditangani.'],
         undo='Tidak ada tombol untuk menariknya.')
describe('hcm.workload.signal', 'action_done', 'medium', 'Menandai sinyal beban kerja ini sudah ditinjau, atas nama Anda.',
         undo='Tidak ada tombol untuk mencabut tanda ini.')
