from odoo import api, models


class FiscalPosition(models.Model):
    _inherit = 'account.fiscal.position'

    @api.model
    def _get_fiscal_position(self, partner, delivery=None):
        """Alamat kirim yang negaranya kosong bukan berarti luar negeri. Ia mengikuti pelanggannya, supaya PPN-nya tidak hilang."""
        if partner and delivery and not delivery.country_id and not delivery.with_company(self.env.company).property_account_position_id:
            delivery = None
        return super()._get_fiscal_position(partner, delivery=delivery)
