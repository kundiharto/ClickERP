from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.backup.policy', 'action_backup_now', 'low', 'Meminta layanan pencadangan membuat cadangan sekarang; hasilnya muncul di Riwayat.')
describe('clickerp.backup.policy', 'action_test_restore', 'medium', 'Menguji apakah cadangan terbaru bisa dipulihkan, di database percobaan.',
         effects=['Data yang dipakai tidak tersentuh; percobaannya dibuang sesudahnya.', 'Server bisa melambat beberapa menit.'],
         undo='Tidak ada yang perlu dibatalkan.', confirm='Ya, Uji Pemulihan')
