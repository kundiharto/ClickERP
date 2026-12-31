"""Penjelasan tombol impor mutasi bank."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.bank.import', 'action_import', 'high', 'Memasukkan mutasi dari berkas ke rekening ini; yang sudah pernah diimpor dilewati.',
         effects=['Transaksinya tercatat di jurnal banknya dan menunggu dicocokkan.'],
         undo='Transaksi yang keliru bisa dihapus lewat “Hapus” di Rekonsiliasi selama belum dicocokkan.',
         opens='Jendela impornya punya tombol “Uji” untuk memeriksa berkasnya dulu.')
describe('clickerp.bank.duplicate', 'action_delete_selected', 'critical', 'Menghapus transaksi bank yang dicentang.',
         effects=['Transaksi yang sudah direkonsiliasi ditolak.'], undo='Tidak bisa dibatalkan; impor lagi berkasnya bila terhapus keliru.',
         check='Yang dicentang benar-benar ganda.', confirm='Ya, Hapus Transaksi')


@facts('clickerp.bank.duplicate', 'action_delete_selected')
def _(wizard):
    return [wizard.env._('%s transaksi dicentang untuk dihapus.', len(wizard.line_ids.filtered('selected')))]
