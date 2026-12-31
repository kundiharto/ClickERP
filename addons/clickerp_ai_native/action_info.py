from odoo.addons.clickerp_guide.action_info import describe

ANOMALY = 'clickerp.anomaly'
BACK = 'Klik “Buka Kembali”.'

describe(ANOMALY, 'action_confirm', 'medium', 'Menandai temuan ini memang anomali.', effects=['Nama Anda dicatat sebagai peninjau.'], undo=BACK)
describe(ANOMALY, 'action_false_positive', 'medium', 'Menandai temuan ini bukan anomali.',
         effects=['Temuan sejenis dari kelompok yang sama diredam selama 90 hari.'],
         undo='“Buka Kembali” membuka temuannya, tetapi peredamannya tetap berlaku.')
describe(ANOMALY, 'action_reopen', 'medium', 'Membuka lagi temuan ini untuk ditinjau.', undo='Tandai lagi setelah ditinjau.')
describe('clickerp.agent.policy', 'action_run_now', 'high', 'Menjalankan agen ini sekarang.',
         effects=['Mode usulan: agen menyusun paket langkah untuk disetujui pemiliknya.',
                  'Mode otomatis: langkahnya langsung dikerjakan sampai batas harian.'],
         undo='Paket yang terlaksana hanya sebagian bisa dibalik lewat “Batalkan Hasilnya”.', confirm='Ya, Jalankan Agen')
describe('clickerp.ai.action', 'action_undo_plan', 'high', 'Membalikkan hasil paket langkah yang sudah dijalankan agen.',
         effects=['Pesanan penjualan yang dikonfirmasi dibatalkan dan faktur yang diposting dikembalikan ke draf.', 'Langkah jenis lain tidak dibalik.'],
         undo='Tidak bisa diulang. Kerjakan lagi dokumennya satu per satu.', confirm='Ya, Batalkan Hasilnya')
