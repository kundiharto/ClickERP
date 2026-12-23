from odoo import api, fields, models

RATE_FIELDS = {'rate', 'company_rate', 'inverse_company_rate'}


class ResCurrencyRate(models.Model):
    _inherit = 'res.currency.rate'

    clickerp_source = fields.Selection([('manual', 'Manual'), ('bi', 'Bank Indonesia'), ('ecb', 'Bank Sentral Eropa')], 'Sumber', default='manual',
                                       readonly=True, copy=False, help='Asal kurs ini. Kurs otomatis yang Anda ubah menjadi Manual dan tidak ditimpa lagi.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get('clickerp_rate_feed'):
            vals_list = [{**vals, 'clickerp_source': 'manual'} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if RATE_FIELDS & vals.keys() and not self.env.context.get('clickerp_rate_feed'):
            vals = {**vals, 'clickerp_source': 'manual'}
        return super().write(vals)
