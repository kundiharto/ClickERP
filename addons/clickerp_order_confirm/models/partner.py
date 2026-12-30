from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS
from odoo.addons.clickerp_guide.navigation import guide_error

WRITE_DENIED_FIELDS.setdefault('res.partner', set()).add('order_confirm_exempt')


class ResPartner(models.Model):
    _inherit = 'res.partner'

    order_confirm_exempt = fields.Boolean('Tanpa Konfirmasi Order', company_dependent=True, copy=False,
                                          help='Pesanan pelanggan ini boleh langsung dikonfirmasi tanpa menunggu jawabannya.')

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ['order_confirm_exempt']

    def _order_confirm_check_exempt(self, before):
        """Dijaga sama seperti termin dan DP standar. Kontak yang hanya mengikuti perusahaan induknya tidak dihitung mengubah."""
        for partner in self:
            value = partner.sudo().order_confirm_exempt
            owner = partner.sudo().commercial_partner_id
            if value != before.get(partner.id, False) and not (owner != partner and value == owner.order_confirm_exempt):
                raise guide_error(self.env, self.env._('“Tanpa Konfirmasi Order” hanya dapat diubah oleh penyetuju yang ditunjuk di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.'),
                                  'clickerp_sale_control.action_control_current', self.env._('Buka Kendali Penjualan'), record=partner, kind=AccessError)

    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        if any(vals.get('order_confirm_exempt') for vals in vals_list) and not self._sale_standard_editable():
            partners._order_confirm_check_exempt({})
        return partners

    def write(self, vals):
        if 'order_confirm_exempt' not in vals or self._sale_standard_editable():
            return super().write(vals)
        before = {partner.id: partner.order_confirm_exempt for partner in self.sudo()}
        result = super().write(vals)
        self._order_confirm_check_exempt(before)
        return result
