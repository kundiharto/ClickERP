from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_date

APPROVE = ('validate', 'validate1')


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    hcm_substitute_id = fields.Many2one('res.users', 'Pengganti Persetujuan', domain="[('share', '=', False), ('id', '!=', user_id)]", tracking=True,
                                        help='Yang memutuskan persetujuan Anda selama cuti ini. Bila kosong, mengikuti Kebijakan SDM.')
    hcm_is_approver = fields.Boolean(compute='_compute_hcm_is_approver')
    hcm_team_note = fields.Char(compute='_compute_hcm_team_note')
    hcm_acting = fields.Boolean(compute='_compute_hcm_acting', search='_search_hcm_acting')

    # ------------------------------------------------------------------ mewakili penyetuju yang sedang berhalangan
    @api.depends_context('uid')
    @api.depends('employee_id')
    def _compute_hcm_acting(self):
        acting = self.env['clickerp.approval.delegation']._acting_for(self.env.user)
        for leave in self:
            leave.hcm_acting = leave.sudo().employee_id.leave_manager_id in acting

    def _search_hcm_acting(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domain = fields.Domain('employee_id.leave_manager_id', 'in', self.env['clickerp.approval.delegation']._acting_for(self.env.user).ids)
        return domain if True in value else ~domain

    def _get_responsible_for_approval(self):
        users, Delegation = super()._get_responsible_for_approval(), self.env['clickerp.approval.delegation']
        own = self.sudo().employee_id.user_id
        return self.env['res.users'].union(*[person if (person := Delegation._resolve(user)[0]) != own else user for user in users])

    def _check_approval_update(self, state, raise_if_not_possible=True):
        if self.env.is_superuser():
            return super()._check_approval_update(state, raise_if_not_possible)
        officer = self.env.user.has_group('hr_holidays.group_hr_holidays_user')
        for leave in self:
            person = leave.sudo().employee_id
            problem = leave._hcm_problem() if state in APPROVE else False
            if problem:
                if raise_if_not_possible:
                    raise UserError(problem)
                return False
            holder = leave.with_user(person.leave_manager_id) if leave.hcm_acting and not officer and person.user_id != self.env.user else leave
            if not super(HrLeave, holder)._check_approval_update(state, raise_if_not_possible):
                return False
        return True

    def _hcm_problem(self):
        """Alasan cuti ini tidak boleh disetujui pengguna ini, menurut Kebijakan SDM."""
        self.ensure_one()
        person = self.sudo().employee_id
        policy = self.env['hcm.policy']._for(person.company_id or self.env.company)
        if person.user_id == self.env.user and self.validation_type != 'no_validation' and not policy.leave_self_approve:
            return self.env._('Cuti Anda sendiri harus disetujui orang lain.')
        if policy.team_leave_rule == 'block' and self.state in ('confirm', 'validate1'):
            over, note = self._hcm_team_load(policy)
            return note if over else False
        return False

    # ------------------------------------------------------------------ tim yang cuti bersamaan
    def _hcm_team_load(self, policy):
        """(melewati batas, kalimatnya) untuk hari terpadat selama cuti ini."""
        self.ensure_one()
        person = self.sudo().employee_id
        team = person.department_id
        if policy.team_leave_rule == 'off' or not team or not self.request_date_from or not self.request_date_to:
            return False, False
        size = self.env['hr.employee'].sudo().search_count([('department_id', '=', team.id), ('company_id', '=', person.company_id.id)])
        if size < policy.team_leave_min:
            return False, False
        others = self.env['hr.leave'].sudo().search([
            ('department_id', '=', team.id), ('employee_id', '!=', person.id), ('employee_id.active', '=', True), ('state', '=', 'validate'), ('work_entry_type_id.count_as', '=', 'absence'),
            ('request_date_from', '<=', self.request_date_to), ('request_date_to', '>=', self.request_date_from)])
        peak, peak_day = 0, None
        for offset in range(min((self.request_date_to - self.request_date_from).days, 366) + 1):
            day = self.request_date_from + timedelta(days=offset)
            away = len(others.filtered(lambda l, d=day: l.request_date_from <= d <= l.request_date_to).employee_id) + 1
            if away > peak:
                peak, peak_day = away, day
        percent = round(100 * peak / size)
        if peak < 2 or percent <= policy.team_leave_percent:
            return False, False
        return True, self.env._('Pada %(date)s, %(away)s dari %(size)s orang di %(team)s cuti (%(percent)s%%). Batas perusahaan %(limit)s%%.',
                                date=format_date(self.env, peak_day), away=peak, size=size, team=team.name, percent=percent, limit=policy.team_leave_percent)

    @api.depends('employee_id', 'request_date_from', 'request_date_to', 'state')
    def _compute_hcm_team_note(self):
        for leave in self:
            waiting = leave.employee_id and leave.state in ('confirm', 'validate1')
            leave.hcm_team_note = leave._hcm_team_load(self.env['hcm.policy']._for(leave.sudo().employee_id.company_id or self.env.company))[1] if waiting else False

    # ------------------------------------------------------------------ pengganti selama cuti
    def _hcm_approves_others(self, user):
        """Benar bila ada persetujuan yang bisa tertahan selama orang ini pergi."""
        user = user.sudo()
        return bool(user) and bool(
            self.env['hr.employee'].sudo().search_count(['|', '|', ('leave_manager_id', '=', user.id), ('attendance_manager_id', '=', user.id), ('parent_id.user_id', '=', user.id)], limit=1)
            or self.env['clickerp.approval.category.approver'].sudo().search_count([('user_id', '=', user.id)], limit=1)
            or self.env['clickerp.approval.approver'].sudo().search_count([('user_id', '=', user.id), ('status', 'in', ['new', 'pending']), ('request_id.state', '=', 'pending')], limit=1))

    @api.depends('employee_id')
    def _compute_hcm_is_approver(self):
        for leave in self:
            person = leave.sudo().employee_id
            leave.hcm_is_approver = self.env['hcm.policy']._for(person.company_id or self.env.company).substitute_mode in ('chosen_or_manager', 'chosen_only') and self._hcm_approves_others(person.user_id)

    def _hcm_sync_delegation(self):
        """Samakan penggantian dengan cutinya. Tidak pernah menggagalkan persetujuan cuti; bila penggantinya tidak bisa dipakai, alasannya dicatat."""
        Delegation = self.env['clickerp.approval.delegation'].sudo()
        for leave in self.sudo():
            user = leave.employee_id.user_id
            current = Delegation.search([('origin_model', '=', 'hr.leave'), ('origin_id', '=', leave.id), ('cancelled', '=', False)])
            policy = self.env['hcm.policy']._for(leave.employee_id.company_id)
            whole = leave.state == 'validate' and leave.work_entry_type_id.count_as == 'absence' and leave.number_of_days >= 1
            if not whole or not user or policy.substitute_mode == 'off' or not self._hcm_approves_others(user):
                current.filtered(lambda d: d.state in ('scheduled', 'active')).write({'cancelled': True})
                continue
            manager = leave.employee_id.leave_manager_id or leave.employee_id.parent_id.user_id
            order = {'chosen_or_manager': [leave.hcm_substitute_id, manager], 'manager': [manager], 'chosen_only': [leave.hcm_substitute_id]}[policy.substitute_mode]
            vals = {'user_id': user.id, 'date_from': leave.request_date_from, 'date_to': leave.request_date_to, 'reason': leave.env._('Cuti')}
            error = False
            for person in [p for p in order if p and p.active and p != user]:
                try:
                    with self.env.cr.savepoint():
                        if current:
                            current[:1].write({**vals, 'substitute_id': person.id})
                        else:
                            current = Delegation.create({**vals, 'substitute_id': person.id, 'origin_model': 'hr.leave', 'origin_id': leave.id})
                        self.env.flush_all()
                    leave.message_post(body=self.env._('Persetujuan %(name)s diputuskan %(sub)s selama cuti ini.', name=user.name, sub=person.name))
                    error = False
                    break
                except (UserError, ValidationError) as problem:
                    error, current = str(problem), current.exists()
            if error:
                leave.message_post(body=self.env._('Pengganti persetujuan belum terpasang: %s', error))

    @api.model_create_multi
    def create(self, vals_list):
        leaves = super().create(vals_list)
        leaves.filtered(lambda l: l.state == 'validate')._hcm_sync_delegation()
        return leaves

    def write(self, vals):
        stands_in = self.browse() if self.env.su or vals.get('state') not in (*APPROVE, 'refuse') else self.filtered('hcm_acting')
        res = super().write(vals)
        if {'state', 'request_date_from', 'request_date_to', 'hcm_substitute_id'} & set(vals):
            self._hcm_sync_delegation()
        for leave in stands_in:
            leave.sudo().message_post(body=self.env._('%(user)s memutuskan mewakili %(boss)s.', user=self.env.user.name, boss=leave.sudo().employee_id.leave_manager_id.name))
        return res

    @api.ondelete(at_uninstall=False)
    def _hcm_cancel_delegation(self):
        self.env['clickerp.approval.delegation'].sudo().search([('origin_model', '=', 'hr.leave'), ('origin_id', 'in', self.ids), ('cancelled', '=', False)]).write({'cancelled': True})
