"""Penjelasan tombol duplikat dan penggabungan produk serta kategori."""
from odoo.addons.clickerp_guide.action_info import describe, facts

PAIRS = ['product.duplicate.pair', 'product.category.duplicate.pair']

describe(PAIRS, 'action_scan_now', 'low', 'Memeriksa ulang data untuk mencari pasangan yang diduga ganda; tidak menggabungkan apa pun.')
describe(PAIRS, 'action_not_duplicate', 'medium', 'Menandai pasangan ini memang dua data berbeda.',
         effects=['Pasangannya tidak muncul lagi di antrean tinjauan.'], undo='Klik “Tinjau Lagi”.')
describe(PAIRS, 'action_reopen', 'medium', 'Mengembalikan pasangan ini ke antrean tinjauan.', undo='Klik “Bukan Duplikat” lagi.')
describe('clickerp.merge.wizard', 'action_merge', 'critical', 'Menggabungkan dua data menjadi satu; yang tidak dipertahankan diarsipkan.',
         effects=['Isi data yang diarsipkan dipindahkan ke yang dipertahankan.',
                  'Untuk produk, draf, harga pemasok, dokumen, dan sisa stoknya ikut pindah.'],
         undo='Tidak bisa dibatalkan.', check='Data yang dipertahankan dan bagian “Yang ikut berubah”.', confirm='Ya, Gabungkan Data')


@facts('clickerp.merge.wizard', 'action_merge')
def _(wizards):
    winner, loser = wizards[:1]._winner_loser()
    if not winner or not loser:
        return []
    return [wizards.env._('“%(a)s” diarsipkan, isinya pindah ke “%(b)s”.', a=loser.display_name, b=winner.display_name)]
