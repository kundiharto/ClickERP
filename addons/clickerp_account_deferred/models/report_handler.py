"""Laporan Pendapatan Diterima di Muka / Beban Dibayar di Muka (penangan khusus untuk mesin laporan ClickERP)."""
from collections import defaultdict

from odoo import api, fields, models
from odoo.addons.clickerp_account_reports.models import handlers as H
from odoo.addons.clickerp_account_reports.models.engine import Evaluator
from odoo.exceptions import UserError

from .account_move import EXPENSE_TYPES, REVENUE_TYPES
from .spread import month_end, spread


class AccountReport(models.Model):
    _inherit = 'account.report'

    clickerp_handler = fields.Selection(selection_add=[('deferred_expense', 'Beban Dibayar di Muka'), ('deferred_revenue', 'Pendapatan Diterima di Muka')],
                                        ondelete={'deferred_expense': 'set null', 'deferred_revenue': 'set null'})


class DeferredReport(Evaluator):
    kind = 'expense'

    def column_defs(self):
        d = self.periods[0]['date_to']
        return [{'label': 'Total', 'sub': '', 'figure': 'monetary'}, {'label': 'Sebelumnya', 'sub': f'< {d.replace(day=1):%m/%Y}', 'figure': 'monetary'},
                {'label': 'Periode', 'sub': f'{d:%m/%Y}', 'figure': 'monetary'}, {'label': 'Mendatang', 'sub': f'> {d:%m/%Y}', 'figure': 'monetary'}]

    def _lines(self):
        types = EXPENSE_TYPES if self.kind == 'expense' else REVENUE_TYPES
        mt = ('in_invoice', 'in_refund') if self.kind == 'expense' else ('out_invoice', 'out_refund')
        dt = self.periods[0]['date_to']
        return self.AML.search(self.base_domain() + [('move_id.move_type', 'in', mt), ('account_id.account_type', 'in', types),
                                                      ('deferred_start_date', '!=', False), ('deferred_end_date', '!=', False), ('date', '<=', dt)])

    def _split(self, line):
        """(total, sebelumnya, periode, mendatang) bertanda sesuai arah (beban +, pendapatan +)."""
        dt = self.periods[0]['date_to']
        company = self.company
        method = company[f'deferred_{self.kind}_amount_computation_method']
        direction = 1 if (line.balance if self.kind == 'expense' else -line.balance) > 0 else -1
        total = abs(line.balance)
        cur_start, cur_end = dt.replace(day=1), month_end(dt)
        before = cur = after = 0.0
        for d, a in spread(total, line.deferred_start_date, line.deferred_end_date, method, self.currency.decimal_places):
            if d < cur_start:
                before += a
            elif d <= cur_end:
                cur += a
            else:
                after += a
        return [direction * x for x in (total, before, cur, after)]

    def build_lines(self):
        per_acc = defaultdict(lambda: [0.0] * 4)
        for l in self._lines():
            per_acc[l.account_id.id] = [a + b for a, b in zip(per_acc[l.account_id.id], self._split(l))]
        info = self.acc_info(list(per_acc))
        out, tot = [], [0.0] * 4
        for aid in sorted(per_acc, key=lambda k: info[k][0]):
            vals = per_acc[aid]
            tot = [a + b for a, b in zip(tot, vals)]
            out.append({'id': f'a{aid}', 'name': f'{info[aid][0]} {info[aid][1]}'.strip(), 'level': 0, 'parent': None, 'foldable': True, 'folded': True,
                        'bold': False, 'lazy': True, 'unfold_token': {'k': 'acc', 'id': aid},
                        'columns': [H._cell(self, v) for v in vals]})
        out.append({'id': 'total', 'name': 'Total', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._cell(self, v) for v in tot]})
        return out

    def unfold(self, token):
        out = []
        for l in self._lines().filtered(lambda x: x.account_id.id == token['id']):
            out.append({'id': f'a{token["id"]}|m{l.id}', 'name': f'{l.move_id.name} · {l.name or ""} ({l.deferred_start_date} → {l.deferred_end_date})',
                        'level': 1, 'parent': f'a{token["id"]}', 'foldable': False, 'folded': False, 'bold': False,
                        'columns': [H._cell(self, v, audit={'k': 'move', 'id': l.move_id.id} if i == 0 else None) for i, v in enumerate(self._split(l))]})
        return out

    def audit_action(self, token):
        if token.get('k') == 'move':
            return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': int(token['id']), 'views': [[False, 'form']]}
        raise UserError('Token drill-down tidak dikenal.')

    def custom_actions(self):
        if self.company[f'generate_deferred_{self.kind}_entries_method'] == 'manual':
            return [{'key': 'generate', 'label': 'Buat Entri'}]
        return []

    def do_generate(self):
        moves = self.env['account.move'].clickerp_generate_grouped_deferred(self.kind, self.periods[0]['date_to'])
        return {'type': 'ir.actions.act_window', 'name': 'Entri-Entri yang Didefer', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', moves.ids)]}


class DeferredExpenseReport(DeferredReport):
    kind = 'expense'


class DeferredRevenueReport(DeferredReport):
    kind = 'revenue'


H.HANDLERS['deferred_expense'] = DeferredExpenseReport
H.HANDLERS['deferred_revenue'] = DeferredRevenueReport
