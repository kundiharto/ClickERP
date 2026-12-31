"""Penjelasan tombol tahap pembayaran."""
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.action_info import describe, facts

describe('sale.order', 'action_bill_stage', 'medium', 'Membuat faktur draf untuk tahap pembayaran yang siap ditagih.',
         effects=['Tahap terakhir bisa menjadi faktur penuh yang memotong uang muka.'],
         undo='Selama masih draf, fakturnya bisa dihapus atau dibatalkan.')
describe('clickerp.sale.stage', 'action_mark_reached', 'high', 'Menandai tahap pembayaran tercapai sehingga siap ditagih.',
         effects=['Nama Anda dicatat.', 'Bila tahapnya siap ditagih, Keuangan diberi tugas menagih.',
                  'Pelanggan bisa langsung dikirimi email, sesuai pengaturan perusahaan.'],
         undo='Tidak bisa dibatalkan.', check='Kejadiannya memang sudah terjadi.', confirm='Ya, Tandai Tercapai')


@facts('clickerp.sale.stage', 'action_mark_reached')
def _(stages):
    env, lines = stages.env, []
    for stage in stages[:1]:
        order = stage.order_id
        lines.append(env._('%(stage)s untuk %(order)s senilai %(amount)s.', stage=stage.name, order=order.name, amount=formatLang(env, stage.amount, currency_obj=order.currency_id)))
        control = env['clickerp.sale.control']._for(order.company_id)
        if stage.event in ('ready', 'ship') and control.stage_customer == 'auto' and order.partner_id.email:
            lines.append(env._('Email barang siap bisa dikirim langsung ke %s.', order.partner_id.email))
    return lines
