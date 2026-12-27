from odoo import models
from odoo.addons.clickerp_project.models.my_work import LIMIT

STEPS = {'refund': 'Buat nota kredit, lalu kembalikan uangnya', 'move': 'Buat nota kredit, lalu pasang ke faktur pesanan lain',
         'keep': 'Periksa perjanjiannya, lalu klik “Boleh Ditahan”', 'void': 'Buat nota kredit untuk faktur yang belum dibayar',
         'undecided': 'Tanyakan ke sales uangnya dikembalikan atau dipakai, lalu buat nota kreditnya'}


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        """Uang dari pesanan yang batal menunggu Keuangan. Barisnya hilang sendiri setelah uangnya kembali, dipakai, atau boleh ditahan."""
        out = super()._documents(taken)
        Order = self.env['sale.order']
        if not self.env.user.has_group('account.group_account_invoice') or not Order.has_access('read'):
            return out
        orders = Order.search([('dp_cancel_open', '=', True), ('company_id', '=', self.env.company.id)], order='write_date', limit=LIMIT)
        return out + [self._item('document', f'sale.order-{order.id}', f'{order.name} · {order.partner_id.sudo().name}', self._local_day(order.write_date),
                                 sub=STEPS[order.dp_cancel_decision], origin='Uang pesanan batal', model='sale.order', res_id=order.id)
                      for order in orders if (order._name, order.id) not in taken]
