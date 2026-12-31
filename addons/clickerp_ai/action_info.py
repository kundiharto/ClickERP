from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.ai.action', 'action_reject', 'medium', 'Menolak usulan AI ini sehingga tidak dijalankan.',
         undo='Tidak bisa dibuka lagi. Minta lagi kepada AI bila diperlukan.')
describe('res.config.settings', 'action_clickerp_ai_test', 'low', 'Mengirim pesan uji singkat ke penyedia AI untuk memastikan sambungannya.')
describe('clickerp.ai.action', 'action_approve', 'high', 'Menjalankan usulan AI ini sekarang dengan hak akses Anda.',
         effects=['Yang dikerjakan sesuai isi usulan yang tampil.', 'Bila gagal atau tidak lagi sah, tidak ada yang berubah dan alasannya dicatat.'],
         undo='Tidak ada satu tombol batal untuk semua usulan; koreksi di dokumen yang dihasilkan.', check='Isi usulannya.',
         confirm='Ya, Jalankan Usulan')
