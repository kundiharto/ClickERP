from odoo import fields, models
from odoo.exceptions import AccessError, UserError

from ..models.policy import MANAGER


class WarrantyGrant(models.TransientModel):
    _name = 'clickerp.warranty.grant'
    _description = 'Perpanjang Garansi Tanpa Biaya'

    unit_id = fields.Many2one('clickerp.customer.unit', 'Alat', required=True, readonly=True)
    months = fields.Integer('Ditambah (bulan)', required=True, default=3)
    reason = fields.Char('Alasan', required=True)

    def action_confirm(self):
        self.ensure_one()
        if not (self.env.user.has_group(MANAGER) or self.env.user.has_group('sales_team.group_sale_manager')):
            raise AccessError(self.env._('Hanya Manajer Layanan atau Manajer Penjualan yang dapat memperpanjang tanpa biaya.'))
        if not 1 <= self.months <= 60 or not (self.reason or '').strip():
            raise UserError(self.env._('Isi 1 sampai 60 bulan, beserta alasannya.'))
        self.unit_id.check_access('read')
        self.env['clickerp.warranty.extension'].sudo().create({'unit_id': self.unit_id.id, 'months': self.months, 'granted_by': self.env.uid, 'reason': self.reason.strip()})
        self.unit_id.sudo().message_post(body=self.env._('Garansi diperpanjang %(m)s bulan tanpa biaya oleh %(u)s. Alasan: %(r)s', m=self.months, u=self.env.user.name, r=self.reason))
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
