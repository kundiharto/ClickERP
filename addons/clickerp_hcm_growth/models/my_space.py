from odoo import api, models


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        names = super()._section_names()
        at = names.index('asset')
        return [*names[:at], 'growth', *names[at:]]

    def _section_growth(self, employee):
        _ = self.env._
        review = self.env['hr.appraisal'].sudo().search([('employee_id', '=', employee.id), ('state', '=', 'pending')], limit=1)
        plans = self.env['hcm.training.member'].sudo().search([('employee_id', '=', employee.id), ('training_id.state', '=', 'planned')], limit=5)
        soon = employee.employee_skill_ids.filtered(lambda s: s.hcm_expiry in ('soon', 'expired') and s.is_certification)
        rows = [{'name': _('Penilaian Anda sedang berjalan'), 'sub': _('Isi umpan balik dan penilaian diri'), 'badge': self._day(review.date_close), 'action': self._open(_('Penilaian'), 'hr.appraisal', res_id=review.id)}] if review else []
        rows += [{'name': m.training_id.name, 'sub': dict(m.training_id._fields['kind'].selection)[m.training_id.kind], 'badge': self._day(m.training_id.date_start), 'action': self._open(m.training_id.name, 'hcm.training', res_id=m.training_id.id)} for m in plans]
        rows += [{'name': s.skill_id.name, 'sub': _('Sertifikat'), 'badge': _('sampai %s', self._day(s.valid_to)), 'tone': 'warning'} for s in soon[:3]]
        return {'title': _('Perkembangan'), 'icon': 'history', 'rows': rows, 'note': False if rows else _('Belum ada penilaian atau pelatihan yang berjalan.'),
                'buttons': [{'label': _('Perjalanan Saya'), 'action': {'type': 'ir.actions.server', 'id': self.env.ref('clickerp_hcm_growth.action_my_journey').id}}]}

    def _section_team(self, employee):
        section, _ = super()._section_team(employee), self.env._
        domain, rows = [('approver_ids', 'in', self.env.user.ids), ('state', '=', 'submitted')], []
        if count := self.env['hcm.manpower.request'].sudo().search_count(domain):
            rows.append({'name': _('Tambahan orang'), 'badge': str(count), 'tone': 'warning', 'action': self._open(_('Tambahan Orang'), 'hcm.manpower.request', domain)})
        load = [('employee_id.parent_id', '=', employee.id), ('is_latest', '=', True), ('overload_level', 'in', ('high', 'critical')), ('handled_by_id', '=', False)]
        if count := self.env['hcm.workload.signal'].sudo().search_count(load):
            rows.append({'name': _('Beban kerja tim yang tinggi'), 'badge': str(count), 'tone': 'warning', 'action': self._open(_('Beban Kerja Tim'), 'hcm.workload.signal', load)})
        if not rows:
            return section
        return {'title': _('Menunggu Keputusan Saya'), 'icon': 'task_alt', **(section or {}), 'rows': [*(section or {}).get('rows', []), *rows]}
