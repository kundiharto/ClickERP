from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    money_other_due = fields.Monetary('Tagihan Lain yang Terbuka', compute='_compute_money_other_due', compute_sudo=True, currency_field='company_currency_id',
                                      help='Sisa tagihan pelanggan ini. Tawarkan dulu dipakai untuk tagihan itu sebelum dikembalikan.')

    @api.depends('partner_id')
    def _compute_money_other_due(self):
        partners = self.partner_id.commercial_partner_id
        due = {(partner.commercial_partner_id, company): 0.0 for partner in partners for company in self.company_id}
        if partners:
            for partner, company, amount in self.env['account.move.line']._read_group(
                    [('partner_id', 'child_of', partners.ids), ('company_id', 'in', self.company_id.ids), ('parent_state', '=', 'posted'),
                     ('account_id.account_type', '=', 'asset_receivable'), ('amount_residual', '>', 0)], ['partner_id', 'company_id'], ['amount_residual:sum']):
                key = (partner.commercial_partner_id, company)
                due[key] = due.get(key, 0.0) + amount
        for line in self:
            line.money_other_due = due.get((line.partner_id.commercial_partner_id, line.company_id), 0.0)
