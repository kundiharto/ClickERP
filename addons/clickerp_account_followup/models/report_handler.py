from datetime import timedelta  # noqa: F401

from odoo import fields, models
from odoo.addons.clickerp_account_reports.models import handlers as H
from odoo.addons.clickerp_account_reports.models.engine import Evaluator
from odoo.exceptions import UserError


class AccountReport(models.Model):
    _inherit = 'account.report'

    clickerp_handler = fields.Selection(selection_add=[('followup', 'Laporan Tindak Lanjut')], ondelete={'followup': 'set null'})


class FollowupReport(Evaluator):
    """Per pelanggan: tingkat saat ini, faktur tertua (hari), total terlambat, tanggal pengingat berikutnya."""

    def column_defs(self):
        return [{'label': 'Tingkat', 'sub': '', 'figure': 'text'}, {'label': 'Terlambat (hari)', 'sub': '', 'figure': 'integer'},
                {'label': 'Total Terlambat', 'sub': '', 'figure': 'monetary'}, {'label': 'Pengingat Berikutnya', 'sub': '', 'figure': 'text'}]

    def _partners(self):
        ids = self.env['res.partner']._clickerp_overdue_partner_ids()
        return self.env['res.partner'].browse(ids).sorted('name')

    def build_lines(self):
        today = self.periods[0]['date_to']
        out, total = [], 0.0
        for p in self._partners():
            invs = p._clickerp_overdue_invoices()
            if not invs:
                continue
            amount = sum(invs.mapped('amount_residual_signed'))
            total += amount
            days = (today - invs[0].invoice_date_due).days
            out.append({'id': f'p{p.id}', 'name': p.display_name, 'level': 0, 'parent': None, 'foldable': True, 'folded': True, 'bold': False, 'lazy': True,
                        'unfold_token': {'k': 'partner', 'id': p.id},
                        'columns': [{'raw': None, 'text': p.followup_line_id.name or '—', 'figure': 'text', 'audit': None},
                                    H._cell(self, float(days), 'integer'), H._cell(self, amount),
                                    {'raw': None, 'text': str(p.followup_next_action_date or '—'), 'figure': 'text', 'audit': None}]})
        out.append({'id': 'total', 'name': 'Total', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._blank(), H._blank(), H._cell(self, total), H._blank()]})
        return out

    def unfold(self, token):
        today = self.periods[0]['date_to']
        partner = self.env['res.partner'].browse(token['id'])
        return [{'id': f'p{partner.id}|m{i.id}', 'name': f'{i.name} · jatuh tempo {i.invoice_date_due}', 'level': 1, 'parent': f'p{partner.id}',
                 'foldable': False, 'folded': False, 'bold': False,
                 'columns': [H._blank(), H._cell(self, float((today - i.invoice_date_due).days), 'integer'),
                             H._cell(self, i.amount_residual_signed, audit={'k': 'move', 'id': i.id}), H._blank()]} for i in partner._clickerp_overdue_invoices()]

    def audit_action(self, token):
        if token.get('k') == 'move':
            return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': int(token['id']), 'views': [[False, 'form']]}
        raise UserError('Token drill-down tidak dikenal.')


H.HANDLERS['followup'] = FollowupReport
