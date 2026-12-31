"""Penjelasan tombol penutupan buku."""
from odoo.tools.misc import format_date, formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

CLOSING = 'clickerp.closing'

describe(CLOSING, 'action_review', 'medium', 'Menjalankan pemeriksaan pembukuan periode ini dan menandainya sudah ditinjau.',
         undo='Klik “Setel Ulang ke Draf”.')
describe(CLOSING, 'action_refresh_checks', 'low', 'Menjalankan ulang pemeriksaan dengan data pembukuan terbaru.')
describe(CLOSING, 'action_validate', 'medium', 'Mengesahkan penutupan tahunan bila tidak ada temuan bertanda Galat.',
         effects=['Pembukuan belum dikunci.'], undo='Klik “Setel Ulang ke Draf” selama belum dikunci.')
describe(CLOSING, 'action_closing_entry', 'medium', 'Membuat draf entri penutup yang memindahkan laba rugi ke laba ditahan.',
         effects=['Entrinya belum diposting.'], undo='Selama masih draf, entrinya bisa dihapus lalu dibuat lagi.')
describe(CLOSING, 'action_submit', 'critical', 'Mengunci tahun buku supaya pembukuannya tidak bisa diubah lagi.',
         effects=['Pembukuan terkunci sampai akhir tahun buku itu.', 'Bila belum ada entri penutup, ditanyakan dulu lewat jendela kunci.'],
         undo='Manajer Akuntansi bisa klik “Buka Kembali” dengan menulis alasannya.', check='Semua dokumen tahun itu sudah diposting.',
         confirm='Ya, Kunci Tahun Buku')
describe('clickerp.closing.lock', 'action_confirm', 'high', 'Mengunci pembukuan periode ini, atau membukanya kembali.',
         effects=['Tanggal kunci perusahaan diubah sesuai yang tertulis di jendela ini.'],
         undo='Kuncian dibuka lewat “Buka Kembali” di penutupannya; yang sudah dibuka bisa ditinjau dan dikunci lagi.',
         opens='Jendela ini menampilkan tanggal kunci sebelum dan sesudahnya.')
describe(CLOSING, 'action_reset', 'medium', 'Mengembalikan penutupan yang belum dikunci ke draf.', undo='Klik “Tinjau” lagi.')
describe('account.move', 'action_clickerp_book_this_month', 'medium', 'Mencatat dokumen draf ini di bulan berjalan, bukan di bulan tanggalnya.',
         effects=['Tanggal pada tagihan atau fakturnya tidak berubah.'], undo='Ubah tanggal pencatatannya lagi selama masih draf.')


@facts(CLOSING, 'action_submit')
def _(closings):
    env = closings.env
    return [env._('%(name)s: terkunci sampai %(date)s, laba rugi %(profit)s.', name=c.name, date=format_date(env, c.date_to),
                  profit=formatLang(env, c.profit, currency_obj=c.currency_id)) for c in closings[:3]]
