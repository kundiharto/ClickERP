"""Penjelasan tombol ringkasan mingguan, simulasi, dan survei."""
from odoo.addons.clickerp_guide.action_info import describe

describe('hcm.brief.item', 'action_take', 'medium', 'Mengambil hal ini sebagai pekerjaan Anda.',
         undo='Klik “Selesai” atau “Lewati” sesudahnya.')
describe('hcm.brief.item', 'action_done', 'medium', 'Menandai hal ini selesai atas nama Anda.',
         undo='Tidak ada tombol untuk mengembalikannya ke daftar yang dikerjakan.')
describe('hcm.brief.item', 'action_dismiss', 'medium', 'Melewati hal ini atas nama Anda.',
         undo='Klik “Saya Kerjakan” bila ternyata perlu dikerjakan.')

describe('hcm.scenario', 'action_submit', 'medium', 'Mengajukan simulasi ini dan membekukan angkanya untuk diputuskan.',
         effects=['Yang berhak menyetujui mendapat tugas.'],
         undo='Tidak bisa ditarik. Buat salinannya bila perlu diubah.')
describe('hcm.scenario', 'action_approve', 'medium', 'Menyetujui arah perubahan di simulasi ini.',
         effects=['Data karyawan tidak berubah; pelaksanaannya lewat dokumen masing-masing.'],
         undo='Tidak bisa dibatalkan.')
describe('hcm.scenario', 'action_reject', 'medium', 'Menolak simulasi ini dengan alasan yang sudah ditulis.',
         undo='Tidak bisa dibuka lagi. Buat salinannya untuk diajukan ulang.')
describe('hcm.scenario', 'action_manpower', 'medium', 'Membuat draf permintaan tambahan orang dari simulasi yang disetujui.',
         effects=['Satu draf per baris tambah orang; diklik lagi tidak menggandakan.'],
         undo='Hapus drafnya sebelum diajukan.')

describe('hcm.pulse', 'action_open', 'medium', 'Membuka survei dan menetapkan siapa saja yang diundang mengisi.',
         effects=['Kelompok peserta ditetapkan sekali di awal.'],
         undo='Tidak bisa kembali ke draf. Survei yang dibuka hanya bisa ditutup.')
describe('hcm.pulse', 'action_close', 'critical', 'Menutup survei, menghitung hasilnya, dan menghapus jawaban angka mentahnya.',
         effects=['Survei tidak bisa diisi lagi.'],
         undo='Tidak bisa dibuka lagi.', confirm='Ya, Tutup Survei')
describe('hcm.pulse', 'action_summarize_comments', 'medium', 'Membuat draf ringkasan komentar dengan AI dan menyimpannya di survei.',
         effects=['Ringkasan sebelumnya tertimpa.'],
         undo='Ubah teks ringkasannya sendiri.')
