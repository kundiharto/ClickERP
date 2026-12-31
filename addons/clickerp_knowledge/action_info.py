from odoo.addons.clickerp_guide.action_info import describe, facts

ART = 'clickerp.knowledge.article'

describe(ART, 'action_toggle_favorite', 'low', 'Menambah atau melepas artikel ini dari favorit Anda.')
describe(ART, 'action_new_child', 'medium', 'Membuat artikel kosong di bawah artikel ini.', undo='Pindahkan artikel barunya ke sampah.')
describe(ART, 'action_save_version', 'low', 'Menyimpan salinan isi artikel saat ini ke riwayat versi.')
describe(ART, 'action_archive_article', 'medium', 'Mengarsipkan artikel ini beserta semua artikel di bawahnya.', undo='Klik “Pulihkan dari Arsip”.')
describe(ART, 'action_unarchive_article', 'medium', 'Mengeluarkan artikel ini beserta artikel di bawahnya dari arsip.', undo='Klik “Arsipkan” lagi.')
describe(ART, 'action_trash', 'high', 'Memindahkan artikel ini beserta semua artikel di bawahnya ke sampah.',
         effects=['Setelah 30 hari di sampah, semuanya dihapus permanen.'], undo='Klik “Pulihkan dari Sampah” selama belum 30 hari.',
         confirm='Ya, Pindahkan ke Sampah')
describe(ART, 'action_restore', 'medium', 'Mengeluarkan artikel ini beserta artikel di bawahnya dari sampah.', undo='Klik “Pindah ke Sampah” lagi.')
describe('clickerp.knowledge.version', 'action_restore', 'medium', 'Mengembalikan isi artikel ke versi ini.',
         effects=['Isi yang sekarang disimpan dulu sebagai versi.'], undo='Pulihkan versi yang baru disimpan itu.', confirm='Ya, Pulihkan Versi')


@facts(ART, 'action_trash')
def _(articles):
    count = articles.with_context(active_test=False).search_count([('id', 'child_of', articles.ids)]) - len(articles)
    return [articles.env._('%s artikel di bawahnya ikut pindah.', count)] if count > 0 else []
