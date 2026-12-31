from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    landed_cost_active = fields.Boolean('Masukkan Biaya Impor ke Nilai Stok')
    landed_cost_since = fields.Date('Berlaku untuk Penerimaan Sejak')

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._landed_cost_default_since(vals) for vals in vals_list])

    def write(self, vals):
        if vals.get('landed_cost_active') and not vals.get('landed_cost_since') and not all(self.mapped('landed_cost_since')):
            vals = self._landed_cost_default_since(vals)
        return super().write(vals)

    def _landed_cost_default_since(self, vals):
        """Penerimaan lama tidak tiba-tiba ditagih biaya impornya."""
        if vals.get('landed_cost_active') and not vals.get('landed_cost_since'):
            return {**vals, 'landed_cost_since': fields.Date.context_today(self)}
        return vals


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    landed_cost_active = fields.Boolean(related='company_id.landed_cost_active', readonly=False)
    landed_cost_since = fields.Date(related='company_id.landed_cost_since', readonly=False,
                                    help='Penerimaan dari luar negeri sejak tanggal ini ditandai sampai biaya impornya dibagi.')
    inventory_valuation = fields.Selection(related='company_id.inventory_valuation', readonly=False)
    inventory_period = fields.Selection(related='company_id.inventory_period', readonly=False)
    cost_method = fields.Selection(related='company_id.cost_method', readonly=False)
