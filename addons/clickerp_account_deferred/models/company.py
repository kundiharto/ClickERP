from odoo import fields, models

METHODS = [('day', 'Hari'), ('month', 'Bulan'), ('full_months', 'Bulan Penuh')]
GENERATE = [('on_validation', 'Saat faktur/tagihan divalidasi'), ('manual', 'Secara Manual & Kelompok')]


class ResCompany(models.Model):
    _inherit = 'res.company'

    deferred_expense_journal_id = fields.Many2one('account.journal', 'Jurnal Beban Ditangguhkan', domain="[('type', '=', 'general')]")
    deferred_expense_account_id = fields.Many2one('account.account', 'Penangguhan Pengeluaran', domain="[('account_type', '=', 'asset_current')]")
    generate_deferred_expense_entries_method = fields.Selection(GENERATE, 'Buat Entri (Beban)', default='on_validation', required=True)
    deferred_expense_amount_computation_method = fields.Selection(METHODS, 'Berdasarkan pada (Beban)', default='month', required=True)
    deferred_revenue_journal_id = fields.Many2one('account.journal', 'Jurnal Pendapatan Ditangguhkan', domain="[('type', '=', 'general')]")
    deferred_revenue_account_id = fields.Many2one('account.account', 'Penangguhan Pendapatan', domain="[('account_type', '=', 'liability_current')]")
    generate_deferred_revenue_entries_method = fields.Selection(GENERATE, 'Buat Entri (Pendapatan)', default='on_validation', required=True)
    deferred_revenue_amount_computation_method = fields.Selection(METHODS, 'Berdasarkan pada (Pendapatan)', default='month', required=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    deferred_expense_journal_id = fields.Many2one(related='company_id.deferred_expense_journal_id', readonly=False)
    deferred_expense_account_id = fields.Many2one(related='company_id.deferred_expense_account_id', readonly=False)
    generate_deferred_expense_entries_method = fields.Selection(related='company_id.generate_deferred_expense_entries_method', readonly=False)
    deferred_expense_amount_computation_method = fields.Selection(related='company_id.deferred_expense_amount_computation_method', readonly=False)
    deferred_revenue_journal_id = fields.Many2one(related='company_id.deferred_revenue_journal_id', readonly=False)
    deferred_revenue_account_id = fields.Many2one(related='company_id.deferred_revenue_account_id', readonly=False)
    generate_deferred_revenue_entries_method = fields.Selection(related='company_id.generate_deferred_revenue_entries_method', readonly=False)
    deferred_revenue_amount_computation_method = fields.Selection(related='company_id.deferred_revenue_amount_computation_method', readonly=False)
