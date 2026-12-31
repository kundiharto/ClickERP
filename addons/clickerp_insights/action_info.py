from odoo.addons.clickerp_guide.action_info import describe

RULE = 'clickerp.insight.rule'

describe(RULE, 'action_activate', 'medium', 'Memberlakukan aturan ini sehingga rekomendasinya mulai dibuat.',
         effects=['Aturan buatan sendiri harus lulus kasus ujinya, dan isinya disimpan sebagai versi.'], undo='Klik “Jeda”.')
describe(RULE, 'action_make_tests', 'medium', 'Membuat contoh uji yang memenuhi dan yang tidak memenuhi syarat, lalu menjalankannya.',
         undo='Contoh uji bisa diubah atau dihapus.')
describe(RULE, 'action_run_tests', 'low', 'Menjalankan semua kasus uji aturan ini.')
describe(RULE, 'action_pause', 'medium', 'Menjeda aturan ini.', effects=['Rekomendasinya yang masih berjalan ditutup.'], undo='Klik “Aktifkan”.')
describe(RULE, 'action_retire', 'medium', 'Menghentikan aturan ini dan menutup rekomendasinya.', effects=['Riwayatnya tetap ada.'],
         undo='Klik “Aktifkan” untuk memberlakukannya lagi.', confirm='Ya, Hentikan Aturan')
describe('clickerp.insight.rule.version', 'action_restore', 'medium', 'Menyalin isi versi ini ke formulir aturan.',
         effects=['Sasaran penerima dan kasus uji di formulir diganti.', 'Belum berlaku sampai Anda menekan “Aktifkan”.'],
         undo='Salin versi lain dengan “Pakai Lagi”.', confirm='Ya, Salin Versi Ini')
