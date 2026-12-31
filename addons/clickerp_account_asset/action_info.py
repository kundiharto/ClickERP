"""Penjelasan tombol aset tetap."""
from odoo import fields
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

ASSET = 'account.asset'

describe(ASSET, 'validate', 'medium', 'Menjalankan aset ini dan menyusun entri penyusutannya sebagai draf.',
         effects=['Entri yang sudah jatuh tempo diposting oleh jadwal harian.'],
         undo='Klik “Setel ke Draf” selama belum ada penyusutan yang diposting.')
describe(ASSET, 'compute_depreciation_board', 'medium', 'Menyusun ulang entri penyusutan yang masih draf.',
         effects=['Entri yang sudah diposting dipertahankan.'], undo='Ubah isian asetnya lalu hitung lagi.')
describe(ASSET, 'action_post_due', 'high', 'Memposting penyusutan yang jatuh tempo sampai hari ini.',
         undo='Entrinya bisa dikembalikan ke draf selama periodenya belum dikunci, tetapi jadwal harian akan mempostingnya lagi.',
         confirm='Ya, Posting Penyusutan')
describe(ASSET, 'action_pause', 'medium', 'Menghentikan sementara penyusutan aset ini.',
         effects=['Semua entri penyusutan yang masih draf dihapus.'], undo='Klik “Lanjutkan Penyusutan”.')
describe(ASSET, 'action_resume', 'medium', 'Melanjutkan penyusutan dengan menyusun entri baru dari sisa nilai.', undo='Klik “Jeda”.')
describe(ASSET, 'action_set_to_draft', 'medium', 'Mengembalikan aset ke draf supaya isiannya bisa diubah.',
         effects=['Entri penyusutan draf dihapus.'], undo='Klik “Konfirmasi” lagi.')
describe(ASSET, 'action_cancel', 'high', 'Membatalkan aset yang belum pernah disusutkan.',
         effects=['Entri penyusutan draf dihapus.'], undo='Tidak ada tombol untuk mengaktifkannya lagi; buat aset baru.',
         confirm='Ya, Batalkan Aset')
describe('account.asset.sell', 'action_confirm', 'high', 'Menjual atau melepas aset dan memposting jurnalnya.',
         effects=['Penyusutan sampai tanggal pelepasan diposting.', 'Asetnya ditutup.'],
         undo='Tidak ada tombol pembatalnya di aset.', opens='Jendela isiannya sudah menjadi kesempatan memeriksa.')
describe('account.asset.modify', 'action_modify', 'high', 'Mengubah sisa durasi dan nilai sisa, lalu menyusun ulang penyusutannya.',
         effects=['Penyusutan yang jatuh tempo sampai tanggal itu diposting.'],
         undo='Ubah lagi lewat “Ubah Penyusutan”; yang sudah diposting tetap.', opens='Jendela isiannya sudah menjadi kesempatan memeriksa.')


@facts(ASSET, 'action_post_due')
def _(assets):
    env = assets.env
    today = fields.Date.context_today(assets)
    due = assets.filtered(lambda a: a.state == 'open').depreciation_move_ids.filtered(
        lambda m: m.state == 'draft' and m.asset_move_type == 'depreciation' and m.date <= today)
    return [env._('%(count)s entri akan diposting.', count=len(due))] if due else []


@facts(ASSET, 'action_cancel')
def _(assets):
    env = assets.env
    return [env._('%(name)s, nilai perolehan %(value)s.', name=asset.name, value=formatLang(env, asset.original_value, currency_obj=asset.currency_id))
            for asset in assets[:3]]
