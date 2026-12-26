from odoo import api, models
from odoo.tools.misc import formatLang


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        names = super()._section_names()
        at = names.index('payslip') + 1
        return [*names[:at], 'commission', *names[at:]]

    def _section_commission(self, employee):
        _ = self.env._
        rows = self.env['hcm.commission.statement'].sudo().search([('employee_id', '=', employee.id), ('period_state', '=', 'locked')], limit=3)
        if not rows:
            return None
        return {'title': _('Komisi'), 'icon': 'work', 'rows': [{'name': r.period_id.display_name, 'badge': formatLang(self.env, r.payable, currency_obj=r.currency_id), 'action': self._open(_('Komisi'), 'hcm.commission.statement', res_id=r.id)} for r in rows],
                'buttons': [{'label': _('Semua Komisi'), 'action': self._open(_('Komisi Saya'), 'hcm.commission.statement', [('employee_id', '=', employee.id)])}]}

    def _section_team(self, employee):
        section, _ = super()._section_team(employee), self.env._
        domain = [('approver_ids', 'in', self.env.user.ids), ('state', '=', 'review')]
        if not (count := self.env['hcm.commission.period'].sudo().search_count(domain)):
            return section
        row = {'name': _('Komisi'), 'badge': str(count), 'tone': 'warning', 'action': self._open(_('Komisi'), 'hcm.commission.period', domain)}
        return {'title': _('Menunggu Keputusan Saya'), 'icon': 'task_alt', **(section or {}), 'rows': [*(section or {}).get('rows', []), row]}
