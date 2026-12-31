from odoo.addons.clickerp_guide.action_info import describe

CAND = 'partner.duplicate.candidate'

describe(CAND, 'action_scan_now', 'low', 'Mencari kontak yang diduga ganda sekarang.')
describe(CAND, 'action_mark_not_duplicate', 'medium', 'Menandai kedua kontak ini memang berbeda.', undo='Klik “Buka kembali”.')
describe(CAND, 'action_reopen', 'medium', 'Mengembalikan pasangan ini ke daftar tinjauan.', undo='Tandai lagi setelah ditinjau.')
describe('partner.safe.merge.wizard', 'action_merge', 'critical', 'Menggabungkan dua kontak menjadi satu.',
         effects=['Transaksi dan data terkait dipindahkan ke kontak yang dipertahankan.', 'Kontak satunya diarsipkan.'],
         undo='Tidak bisa dibatalkan.', opens='Jendela ini menampilkan pratinjau dan meminta centang konfirmasi lebih dulu')
