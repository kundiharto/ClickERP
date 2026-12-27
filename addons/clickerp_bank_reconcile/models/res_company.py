from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_fx_tolerance = fields.Float('Batas Beda Kurs Rekonsiliasi (%)', default=5.0)
    clickerp_bank_fee_max = fields.Monetary('Biaya Transfer Terbesar', default=0.0)
    clickerp_bank_fee_account_id = fields.Many2one('account.account', 'Akun Biaya Transfer')

    @api.constrains('clickerp_fx_tolerance', 'clickerp_bank_fee_max')
    def _check_clickerp_bank_limits(self):
        for company in self:
            if not 0 <= company.clickerp_fx_tolerance <= 50 or company.clickerp_bank_fee_max < 0:
                raise ValidationError(self.env._('Isi batas beda kurs antara 0 dan 50 persen, dan biaya transfer tidak boleh negatif.'))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_fx_tolerance = fields.Float(
        related='company_id.clickerp_fx_tolerance', readonly=False,
        help='Pembayaran valas dari rekening rupiah hanya dicocokkan bila kurs yang terjadi berbeda paling banyak sekian persen dari tabel kurs hari itu.')
    clickerp_bank_fee_max = fields.Monetary(
        related='company_id.clickerp_bank_fee_max', readonly=False, currency_field='company_currency_id',
        help='Selisih sampai sebesar ini disarankan sebagai biaya transfer. 0 = tidak disarankan.')
    clickerp_bank_fee_account_id = fields.Many2one(
        related='company_id.clickerp_bank_fee_account_id', readonly=False, domain="[('account_type', 'in', ('expense', 'expense_other', 'expense_direct_cost'))]")
