from odoo import api, models
from odoo.tools.misc import formatLang


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        names = super()._section_names()
        at = names.index('payslip') + 1
        return [*names[:at], 'money', *names[at:]]

    def _section_money(self, employee):
        _, policy = self.env._, self.env['hcm.policy']._for(employee.company_id)
        running = self.env['hcm.cash.advance'].sudo().search([('employee_id', '=', employee.id), ('state', 'in', ['submitted', 'approved', 'paid'])])
        claims = self.env['hr.expense'].sudo().search_count([('employee_id', '=', employee.id), ('state', 'in', ['draft', 'submitted', 'approved', 'posted'])])
        states = dict(running._fields['state']._description_selection(self.env))
        owed = sum(running.mapped('remaining'))
        buttons = [{'label': _('Ajukan Penggantian Biaya'), 'action': 'hr_expense.hr_expense_actions_my_all'}]
        if policy.advance_on:
            buttons.append({'label': _('Ajukan Kasbon'), 'action': self._open(_('Kasbon'), 'hcm.cash.advance', context={'default_employee_id': employee.id})})
        return {'title': _('Kasbon dan Penggantian Biaya'), 'icon': 'payments', 'buttons': buttons,
                'facts': [{'label': _('Sisa kasbon'), 'value': formatLang(self.env, owed, currency_obj=employee.company_id.currency_id)}] * bool(owed) + [{'label': _('Klaim belum selesai'), 'value': str(claims)}] * bool(claims),
                'rows': [{'name': a.display_name, 'badge': states[a.state], 'action': self._open(_('Kasbon'), 'hcm.cash.advance', res_id=a.id)} for a in running[:3]],
                'note': False if running or claims else _('Tidak ada kasbon atau klaim yang berjalan.')}

    def _section_team(self, employee):
        section = super()._section_team(employee)
        _, user = self.env._, self.env.user
        kinds = [('hr.payslip.run', _('Pemeriksaan gaji'), [('reviewer_ids', 'in', user.ids), ('review_state', 'in', ['under_review', 'approved']), ('prepared_by_id', '!=', user.id)]),
                 ('hcm.cash.advance', _('Kasbon'), [('approver_ids', 'in', user.ids), ('state', '=', 'submitted')])]
        rows = [{'name': label, 'badge': str(count), 'tone': 'warning', 'action': self._open(label, model, domain)} for model, label, domain in kinds if (count := self.env[model].sudo().search_count(domain))]
        if not rows:
            return section
        return {'title': _('Menunggu Keputusan Saya'), 'icon': 'task_alt', **(section or {}), 'rows': [*(section or {}).get('rows', []), *rows]}
