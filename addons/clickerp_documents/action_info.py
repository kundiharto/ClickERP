from odoo.addons.clickerp_guide.action_info import describe, facts

DOC = 'clickerp.documents.document'
FOLDER = 'clickerp.documents.folder'
PURGE = 'Sesudah masa simpan sampah habis, isinya dihapus permanen.'

describe(DOC, 'action_trash', 'medium', 'Memindahkan dokumen ini ke sampah.', effects=[PURGE], undo='Klik “Pulihkan” selama belum terhapus permanen.')
describe(DOC, 'action_restore', 'medium', 'Mengeluarkan dokumen ini dari sampah.', undo='Klik “Pindah ke Sampah” lagi.')
describe(FOLDER, 'action_trash', 'high', 'Memindahkan folder ini beserta seluruh isinya ke sampah.',
         effects=['Semua subfolder dan dokumen di dalamnya ikut pindah.', PURGE],
         undo='Klik “Pulihkan” selama belum terhapus permanen.', confirm='Ya, Buang Folder ke Sampah')
describe(FOLDER, 'action_restore', 'medium', 'Mengeluarkan folder ini beserta seluruh isinya dari sampah.',
         effects=['Isi yang sebelumnya dibuang satu per satu ikut dipulihkan.'], undo='Klik “Pindah ke Sampah” lagi.')
describe(DOC, 'action_lock', 'medium', 'Mengunci dokumen supaya hanya Anda atau manajer Dokumen yang bisa mengubahnya.', undo='Klik “Buka Kunci”.')
describe(DOC, 'action_unlock', 'medium', 'Membuka kunci supaya dokumen ini bisa diubah orang yang berhak.', undo='Klik “Kunci” lagi.')
describe([DOC, FOLDER], 'action_toggle_favorite', 'low', 'Memberi atau melepas bintang untuk daftar favorit Anda.')
describe(DOC, 'action_create_shortcut', 'medium', 'Membuat pintasan ke dokumen ini di folder yang sama.',
         effects=['Isi dokumennya tidak digandakan.'], undo='Pindahkan pintasannya ke sampah.')
describe(DOC, 'action_send_reminder', 'medium', 'Mengingatkan orang yang diminta supaya mengunggah berkasnya.',
         effects=['Ia menerima pemberitahuan berisi nama dan pesan permintaannya.'], undo='Pengingat yang sudah terkirim tidak bisa ditarik.')
describe(FOLDER, 'action_ai_sort', 'high', 'Memindahkan berkas di folder ini ke folder yang cocok, dibantu AI.',
         effects=['Bila AI aktif, nama dan cuplikan isi berkas dikirim ke penyedia AI.', 'Paling banyak 30 berkas diproses sekali jalan, dan labelnya bisa ditambah.'],
         undo='Tidak ada tombol batal. Pindahkan kembali berkasnya satu per satu.', confirm='Ya, Urutkan Berkas')
describe('clickerp.documents.action.wizard', 'action_run', 'medium', 'Menjalankan tindakan yang dipilih pada dokumen terpilih.',
         undo='Tergantung tindakannya. Periksa dokumennya sesudah dijalankan.')
describe('clickerp.documents.request.wizard', 'action_request', 'medium', 'Membuat permintaan berkas untuk diunggah orang yang dipilih.',
         effects=['Ia mendapat tugas mengunggah berkasnya.'], undo='Pindahkan permintaannya ke sampah.')
describe('clickerp.documents.settings', 'action_save', 'medium', 'Menyimpan lama dokumen disimpan di sampah.',
         effects=['Sampah yang lebih lama dari batas ini akan dihapus permanen.'], undo='Ubah lagi angkanya sebelum pembersihan berikutnya.')
describe('clickerp.documents.pdf.wizard', 'action_apply', 'medium', 'Memisah atau menggabung PDF menjadi dokumen baru.',
         effects=['Bila “hapus asli” dicentang, dokumen aslinya pindah ke sampah.'], undo='Buang hasilnya, lalu pulihkan yang asli dari sampah.')
describe('clickerp.documents.central', 'action_collect_existing', 'medium', 'Menyalin lampiran lama ke folder Dokumen sesuai aturan ini.',
         effects=['Lampiran aslinya tetap di tempatnya.'], undo='Salinannya bisa dipindahkan ke sampah.')
describe('clickerp.documents.upload.wizard', 'action_upload', 'medium', 'Menyimpan berkas yang dipilih sebagai dokumen di folder tujuan.',
         undo='Pindahkan dokumennya ke sampah.')
describe('clickerp.documents.version', 'action_restore', 'medium', 'Menjadikan versi ini sebagai berkas dokumen saat ini.',
         effects=['Tercatat sebagai versi baru; versi lain tetap tersimpan.'], undo='Pulihkan versi yang sebelumnya dari daftar versi.',
         confirm='Ya, Pulihkan Versi')


@facts(FOLDER, 'action_trash')
def _(folders):
    env = folders.env
    count = env[DOC].search_count([('folder_id', 'child_of', folders.ids)])
    days = env['ir.config_parameter'].sudo().get_int('clickerp_documents.deletion_delay', 30)
    return [env._('%(count)s dokumen ikut pindah. Masa simpan sampah %(days)s hari.', count=count, days=days)]


@facts(FOLDER, 'action_ai_sort')
def _(folders):
    env = folders.env
    count = env[DOC].search_count([('folder_id', 'in', folders.ids), ('type', '=', 'binary')])
    return [env._('%s berkas ada di folder ini.', count)]
