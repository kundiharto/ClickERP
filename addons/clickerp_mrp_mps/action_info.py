"""Penjelasan tombol pembatalan pasokan dari jadwal induk."""
from odoo.addons.clickerp_guide.action_info import describe, facts

describe('clickerp.mps.run', 'action_cancel_open', 'high', 'Membatalkan semua pasokan di kelompok ini yang belum dikerjakan.',
         effects=['Order produksi, transfer, atau baris pembeliannya dibatalkan atau dikurangi.', 'Jumlahnya kembali muncul di jadwal induk.',
                  'Yang sudah berjalan tidak diubah.'],
         undo='Tidak bisa dibatalkan; pasokannya harus dibuat lagi dari jadwal induk.', confirm='Ya, Batalkan Pasokan')
describe('clickerp.mps.run.line', 'action_cancel', 'high', 'Membatalkan pasokan ini dan mengembalikan jumlahnya ke jadwal induk.',
         effects=['Order produksi, transfer, atau baris pembeliannya dibatalkan atau dikurangi.'],
         undo='Tidak bisa dibatalkan; pasokannya harus dibuat lagi dari jadwal induk.', confirm='Ya, Batalkan Pasokan')


@facts('clickerp.mps.run', 'action_cancel_open')
def _open_supply(runs):
    free = runs.line_ids.filtered(lambda l: l.state == 'done' and not l._cancel_blocker())
    return [runs.env._('%s pasokan akan dibatalkan.', len(free))] if free else []


@facts('clickerp.mps.run.line', 'action_cancel')
def _supply(lines):
    return [lines.env._('%(q)g %(p)s (%(d)s).', q=l.qty, p=l.product_id.display_name, d=l.document_names or '-') for l in lines][:3]
