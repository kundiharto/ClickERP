from odoo import fields, models
from odoo.addons.clickerp_account_reports.models import handlers as H
from odoo.addons.clickerp_account_reports.models.engine import Evaluator
from odoo.exceptions import UserError


class AccountReport(models.Model):
    _inherit = 'account.report'

    clickerp_handler = fields.Selection(selection_add=[('budget', 'Laporan Anggaran')], ondelete={'budget': 'set null'})


class BudgetReport(Evaluator):
    """Anggaran terbuka yang beririsan dengan periode filter: per anggaran → per akun analitik."""

    def column_defs(self):
        return [{'label': 'Dianggarkan', 'sub': '', 'figure': 'monetary'}, {'label': 'Berkomitmen', 'sub': '', 'figure': 'monetary'},
                {'label': 'Tercapai', 'sub': '', 'figure': 'monetary'}, {'label': 'Teoritis', 'sub': '', 'figure': 'monetary'},
                {'label': 'Pencapaian (%)', 'sub': '', 'figure': 'percentage'}]

    def _budgets(self):
        p = self.periods[0]
        return self.env['clickerp.budget'].search([('state', '=', 'confirmed'), ('date_from', '<=', p['date_to']), ('date_to', '>=', p['date_from'])], order='date_from, id')

    def _cells(self, bud, ach, com, theo, pct):
        return [H._cell(self, bud), H._cell(self, com), H._cell(self, ach), H._cell(self, theo), H._cell(self, pct, 'percentage')]

    def build_lines(self):
        out = []
        for b in self._budgets():
            pct = b.achieved_amount / b.budget_amount * 100 if b.budget_amount else 0.0
            out.append({'id': f'b{b.id}', 'name': b.name, 'level': 0, 'parent': None, 'foldable': True, 'folded': True, 'bold': True, 'lazy': True,
                        'unfold_token': {'k': 'budget', 'id': b.id},
                        'columns': self._cells(b.budget_amount, b.achieved_amount, b.committed_amount, b.theoretical_amount, pct)})
        return out

    def unfold(self, token):
        b = self.env['clickerp.budget'].browse(token['id'])
        return [{'id': f'b{b.id}|l{l.id}', 'name': l.account_id.display_name, 'level': 1, 'parent': f'b{b.id}', 'foldable': False, 'folded': False, 'bold': False,
                 'columns': self._cells(l.budget_amount, l.achieved_amount, l.committed_amount, l.theoretical_amount, l.achieved_percentage)} for l in b.line_ids]

    def audit_action(self, token):
        raise UserError('Laporan anggaran tidak memiliki drill-down tambahan.')


H.HANDLERS['budget'] = BudgetReport
