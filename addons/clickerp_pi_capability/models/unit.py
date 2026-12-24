from odoo import models


class Unit(models.Model):
    _inherit = 'pi.measurement.unit'

    def _usage_count(self):
        return super()._usage_count() + self.env['pi.product.capability'].sudo().search_count(
            ['|', ('unit_id', 'in', self.ids), ('accuracy_unit_id', 'in', self.ids)])
