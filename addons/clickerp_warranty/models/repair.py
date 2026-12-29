from odoo import api, fields, models
from odoo.exceptions import UserError

from .policy import MANAGER


class RepairOrder(models.Model):
    _inherit = 'repair.order'

    warranty_pending = fields.Boolean('Garansi Menunggu Keputusan', readonly=True, copy=False)
    warranty_decided = fields.Boolean('Garansi Diputuskan Orang', readonly=True, copy=False)       # berbayar karena keputusan, bukan karena garansinya belum diketahui
    warranty_reject_id = fields.Many2one('clickerp.warranty.reason', 'Alasan Penolakan', readonly=True, copy=False, ondelete='restrict', index='btree_not_null')

    def _check_free_repair(self):
        """Perbaikan barang pelanggan tanpa tiket tidak punya dasar garansi, jadi manajer yang menentukannya."""
        if self.env.su or self.env.user.has_group(MANAGER) or self.env.user.has_group('stock.group_stock_manager'):
            return
        for repair in self.filtered(lambda r: r.under_warranty and r.partner_id and not r.sudo().ticket_id and r.partner_id.commercial_partner_id != r.company_id.partner_id):
            if self.env['clickerp.warranty.policy']._for(repair.company_id).repair_rule == 'manager':
                raise UserError(self.env._('Buat tiketnya dulu supaya garansinya terbaca dari pengiriman, atau minta manajer menandainya sebagai garansi.'))

    @api.model_create_multi
    def create(self, vals_list):
        repairs = super().create(vals_list)
        repairs._check_free_repair()
        return repairs

    def write(self, vals):
        res = super().write(vals)
        if vals.get('under_warranty') or vals.get('partner_id'):
            self._check_free_repair()
        return res
