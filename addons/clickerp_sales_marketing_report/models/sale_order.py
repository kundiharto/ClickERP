"""Waktu konfirmasi pertama dan pembatalan pesanan, dicatat sistem karena `date_order` ditimpa saat konfirmasi."""
from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    first_confirmed_at = fields.Datetime('Pertama Dikonfirmasi', readonly=True, copy=False)
    cancelled_at = fields.Datetime('Dibatalkan Pada', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.pop('first_confirmed_at', None)
            vals.pop('cancelled_at', None)
        orders = super().create(vals_list)
        orders._stamp_state()
        return orders

    def write(self, vals):
        if {'first_confirmed_at', 'cancelled_at'} & set(vals) and not is_internal(self.env):
            vals = {k: v for k, v in vals.items() if k not in ('first_confirmed_at', 'cancelled_at')}
        res = super().write(vals)
        if 'state' in vals:
            self._stamp_state()
        return res

    def _stamp_state(self):
        now = fields.Datetime.now()
        for order in internal(self.sudo()):
            stamps = {}
            if order.state == 'sale' and not order.first_confirmed_at:
                stamps['first_confirmed_at'] = order.date_order or now
            if order.state == 'cancel' and not order.cancelled_at:
                stamps['cancelled_at'] = now
            elif order.state != 'cancel' and order.cancelled_at:
                stamps['cancelled_at'] = False
            if stamps:
                order.write(stamps)
