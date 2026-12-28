from datetime import datetime, time

from odoo import api, fields, models

from odoo.addons.clickerp_hcm.lib.text import plain

from .attendance_import import to_local, to_utc, tz_of


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        names = super()._section_names()
        at = names.index('profile')
        return [*names[:at], 'team', 'attendance', 'leave', 'overtime', *names[at:]]

    @api.model
    def set_location_consent(self, agree):
        """Persetujuan milik pengguna yang masuk sendiri."""
        self.env.user.employee_id._hcm_set_location_consent(bool(agree))
        return self.get_data()

    def _section_team(self, employee):
        """Pengajuan yang menunggu keputusan pengguna ini, termasuk yang ia putuskan mewakili orang lain."""
        _, user = self.env._, self.env.user
        stands_for = (self.env['clickerp.approval.delegation']._acting_for(user) | user).ids
        kinds = [('hr.leave', _('Cuti'), [('state', 'in', ['confirm', 'validate1']), ('employee_id.leave_manager_id', 'in', stands_for), ('employee_id.user_id', '!=', user.id)]),
                 ('hr.overtime.request', _('Lembur'), [('state', '=', 'submitted'), ('approver_id', 'in', stands_for), ('employee_id.user_id', '!=', user.id)]),
                 ('hcm.attendance.correction', _('Koreksi absen'), [('can_decide', '=', True), ('approver_id', 'in', stands_for)])]
        rows = [{'name': label, 'badge': str(count), 'tone': 'warning', 'action': self._open(label, model, domain)} for model, label, domain in kinds if (count := self.env[model].search_count(domain))]
        return {'title': _('Menunggu Keputusan Saya'), 'icon': 'task_alt', 'rows': rows} if rows else None

    def _section_attendance(self, employee):
        _, tz, policy = self.env._, tz_of(employee), self.env['hcm.policy']._for(employee.company_id)
        today = to_local(fields.Datetime.now(), tz).date()
        rows = self.env['hr.attendance'].sudo().search([('employee_id', '=', employee.id), ('check_in', '>=', to_utc(datetime.combine(today.replace(day=1), time.min), tz)), ('state', '!=', 'refused')], order='check_in')
        spans = rows._hcm_spans()
        last, began, ended = spans[-1] if spans else (rows, False, False)
        inside = bool(last) and not last.check_out
        now = _('masuk sejak %s', f'{to_local(began, tz):%H.%M}') if inside else _('belum absen masuk') if not last or to_local(began, tz).date() != today else _('sudah pulang %s', f'{to_local(ended or began, tz):%H.%M}')
        single = len(rows.filtered('hcm_single'))
        facts = [{'label': _('Hari ini'), 'value': now}, {'label': _('Hari masuk bulan ini'), 'value': str(len({to_local(r.check_in, tz).date() for r in rows}))}]
        if single:
            facts.append({'label': _('Hanya satu kali absen'), 'value': _('%s hari', single), 'tone': 'warning'})
        section = {'title': _('Absensi'), 'icon': 'schedule', 'facts': facts, 'buttons': [
            {'label': _('Koreksi Absen'), 'action': self._open(_('Koreksi Absensi'), 'hcm.attendance.correction', context={'default_employee_id': employee.id})},
            {'label': _('Riwayat Koreksi'), 'action': self._open(_('Koreksi Absensi Saya'), 'hcm.attendance.correction', [('employee_id', '=', employee.id)])}]}
        if policy.location_mode != 'off':
            agreed = bool(employee.hcm_location_consent)
            section['note'] = _('Anda mengizinkan lokasi dicatat saat absen.') if agreed else policy.location_notice
            section['buttons'].append({'label': _('Tarik Izin Lokasi') if agreed else _('Izinkan Lokasi Saat Absen'), 'method': 'set_location_consent', 'args': [not agreed], 'primary': not agreed})
        if punch := self._punch_button(employee, policy):
            section['buttons'].insert(0, punch)
        return section

    def _punch_button(self, employee, policy):
        """Tombol absen. Yang mencatat tetap panel absen di bilah atas (static/src/attendance_menu), supaya lokasi, foto, dan aturannya satu jalur."""
        if not employee._has_attendance_check_in_ability():
            return None
        inside = employee.attendance_state == 'checked_in'
        if inside and employee.company_id.single_check_in and not employee.version_id._is_flexible():
            return None     # cukup absen sekali: absen keluar pasti ditolak
        stuck = policy.location_mode == 'area' and policy.area_rule == 'block' and not employee.hcm_location_consent
        return {'label': self.env._('Absen Keluar') if inside else self.env._('Absen Masuk'), 'event': 'HCM:PUNCH', 'detail': {'checkedIn': inside}, 'primary': not stuck}

    def _section_leave(self, employee):
        _ = self.env._
        Type = self.env['hr.work.entry.type'].sudo().with_company(employee.company_id)
        types = self.env['hr.leave.allocation'].sudo().search([('employee_id', '=', employee.id), ('state', '=', 'validate')]).work_entry_type_id
        balances = Type.browse(types.ids).get_allocation_data(employee)[employee] if types else []
        unit = lambda data: _('jam') if data['unit_of_measure'] == 'hour' else _('hari')
        Leave = self.env['hr.leave'].sudo()
        waiting = Leave.search([('employee_id', '=', employee.id), ('state', 'in', ['confirm', 'validate1'])], order='request_date_from')
        lacking = Leave.search([*Leave._hcm_document_domain(employee.company_id), ('employee_id', '=', employee.id)], order='request_date_from')
        span = lambda l: f'{self._day(l.request_date_from)} – {self._day(l.request_date_to)}'
        return {'title': _('Cuti'), 'icon': 'luggage', 'status': 'available' if balances else 'unavailable', 'note': False if balances else _('Hak cuti Anda belum dicatat.'),
                'facts': [{'label': name, 'value': f"{plain(data['virtual_remaining_leaves'])} {unit(data)}"} for name, data, _needs, _id in balances],
                'rows': [{'name': span(l), 'sub': _('Lampirkan paling lambat %s', self._day(l.hcm_document_due)), 'badge': _('berkas belum ada'), 'tone': 'warning', 'action': l._hcm_attach_action()} for l in lacking]
                + [{'name': span(l), 'badge': _('menunggu keputusan'), 'action': self._open(_('Cuti'), 'hr.leave', res_id=l.id)} for l in waiting],
                'buttons': [{'label': _('Ajukan Cuti'), 'action': 'hr_holidays.hr_leave_action_my_request', 'primary': True}, {'label': _('Cuti Saya'), 'action': 'hr_holidays.hr_leave_action_my'}]}

    def _section_overtime(self, employee):
        _ = self.env._
        domain = [('employee_id', '=', employee.id)]
        rows = self.env['hr.overtime.request'].sudo().search([*domain, ('state', 'in', ['draft', 'submitted'])], order='date', limit=5)
        states = dict(rows._fields['state']._description_selection(self.env))
        return {'title': _('Lembur'), 'icon': 'timer', 'note': False if rows else _('Tidak ada pengajuan lembur yang berjalan.'), 'rows': [{'name': self._day(r.date), 'badge': states[r.state], 'action': self._open(_('Lembur'), 'hr.overtime.request', res_id=r.id)} for r in rows],
                'buttons': [{'label': _('Ajukan Lembur'), 'action': self._open(_('Lembur'), 'hr.overtime.request')}, {'label': _('Lembur Saya'), 'action': self._open(_('Lembur Saya'), 'hr.overtime.request', domain)}]}
