"""Kekalahan dicatat sekali. Alasan, pesaing, dan harganya tersimpan di setiap dokumen yang ditutup bersama, dan terhapus saat dokumennya dibuka lagi."""
from odoo import fields, models
from odoo.exceptions import UserError

EMPTY = {'lost_competitor': False, 'lost_competitor_price': 0.0, 'lost_currency_id': False}


class LostMixin(models.AbstractModel):
    _name = 'clickerp.lost.mixin'
    _description = 'Catatan Kekalahan'

    lost_competitor = fields.Char('Pesaing', copy=False, help='Yang memenangkan pelanggan ini.')
    lost_competitor_price = fields.Monetary('Harga Pesaing', currency_field='lost_currency_id', copy=False)
    lost_currency_id = fields.Many2one('res.currency', 'Mata Uang Harga Pesaing', copy=False)


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.lost.mixin']

    def action_unarchive(self):
        reopened = self.filtered(lambda lead: not lead.active and lead.lost_competitor)
        result = super().action_unarchive()
        reopened.write(EMPTY)
        return result

    def action_close_lost(self):
        self.check_access('write')
        return self.env['crm.lead.lost']._open(lead_ids=[(6, 0, self.ids)])


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.lost.mixin']

    lost_reason_id = fields.Many2one('crm.lost.reason', 'Alasan Kalah', copy=False, readonly=True, index='btree_not_null', ondelete='restrict')

    def action_draft(self):
        result = super().action_draft()
        self.filtered(lambda order: order.state == 'draft' and (order.lost_reason_id or order.lost_competitor)).write({**EMPTY, 'lost_reason_id': False})
        return result

    def action_close_lost(self):
        """Pelanggan memilih yang lain. Salah ketik atau dobel cukup “Batal”, tanpa alasan."""
        self.ensure_one()
        self.check_access('write')
        if self.state == 'sale':
            raise UserError(self.env._('Dokumen ini sudah menjadi pesanan. Klik “Batal” bila pelanggan membatalkannya.'))
        if self.state == 'cancel':
            raise UserError(self.env._('Penawaran ini sudah dibatalkan. Klik “Atur ke Penawaran” dulu bila ingin mencatat alasan kalahnya.'))
        return self.env['crm.lead.lost']._open(order_id=self.id)
