from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

from ..lib import hours as H

HR_GROUP = 'clickerp_payroll.group_payroll_user'


class HrOvertimeRequest(models.Model):
    _name = 'hr.overtime.request'
    _description = 'Pengajuan Lembur'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    def _default_start(self):
        """Jam pulang menurut kebijakan karyawan ini, supaya biasanya tinggal mengisi jam selesai."""
        policy = self._policy_for(self.env.user.employee_id, fields.Date.context_today(self))
        return policy.work_start + 8.0 + policy.break_hours if policy else 17.0

    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, index=True, default=lambda s: s.env.user.employee_id, tracking=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', compute='_compute_company_id', store=True, index=True)
    department_id = fields.Many2one('hr.department', string='Departemen', compute='_compute_company_id', store=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today, index=True, tracking=True)
    hour_from = fields.Float('Mulai Jam', required=True, default=_default_start, tracking=True)
    hour_to = fields.Float('Sampai Jam', required=True, default=lambda s: s._default_start() + 2.0, tracking=True,
                           help='Bila lebih kecil dari jam mulai, berarti selesai keesokan harinya.')
    hours = fields.Float('Lama', compute='_compute_hours', store=True)
    reason = fields.Char('Alasan', required=True, tracking=True)
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu Atasan'), ('approved', 'Disetujui'), ('refused', 'Ditolak')],
                             string='Status', default='draft', required=True, readonly=True, tracking=True, copy=False, index=True)
    approver_id = fields.Many2one('res.users', string='Atasan', compute='_compute_approver_id', store=True, readonly=False, tracking=True,
                                  domain="[('share', '=', False)]", help='Kosong berarti disetujui petugas payroll.')
    decided_by_id = fields.Many2one('res.users', string='Diputuskan Oleh', readonly=True, copy=False)
    refuse_reason = fields.Char('Alasan Ditolak', copy=False, tracking=True)
    can_approve = fields.Boolean(compute='_compute_can_approve')
    policy_hint = fields.Char('Keterangan', compute='_compute_policy_hint')
    day_ids = fields.Many2many('hr.payslip.policy.day', 'hr_payslip_policy_day_overtime_rel', 'request_id', 'day_id', copy=False, groups=HR_GROUP)
    payslip_id = fields.Many2one('hr.payslip', string='Dibayar di Slip', compute='_compute_payslip_id', groups=HR_GROUP)

    _clock = models.Constraint('CHECK(hour_from >= 0 AND hour_from < 24 AND hour_to >= 0 AND hour_to <= 24 AND hour_from <> hour_to)',
                               'Isi jam mulai dan jam selesai yang berbeda, antara 00.00 dan 24.00.')

    @api.depends('employee_id')
    def _compute_company_id(self):
        for request in self:
            employee = request.employee_id.sudo()
            request.company_id = employee.company_id or self.env.company
            request.department_id = employee.department_id

    @api.depends('hour_from', 'hour_to')
    def _compute_hours(self):
        for request in self:
            request.hours = request.hour_to - request.hour_from + (24.0 if request.hour_to < request.hour_from else 0.0)

    @api.depends('employee_id')
    def _compute_approver_id(self):
        for request in self:
            employee = request.employee_id.sudo()
            candidates = [employee.leave_manager_id, employee.parent_id.user_id, employee.department_id.manager_id.user_id]
            request.approver_id = next((user for user in candidates if user and user.active and user != employee.user_id), False)

    @api.depends_context('uid')
    @api.depends('employee_id', 'approver_id', 'state')
    def _compute_can_approve(self):
        officer = self.env.user.has_group(HR_GROUP)
        for request in self:
            own = request.employee_id.sudo().user_id == self.env.user
            request.can_approve = request.state in ('draft', 'submitted') and not own and (officer or request.approver_id == self.env.user)

    @api.depends('employee_id', 'date')
    def _compute_policy_hint(self):
        for request in self:
            policy = self._policy_for(request.employee_id, request.date) if request.employee_id and request.date else None
            if policy is None:
                request.policy_hint = False
            elif not policy or policy.overtime_mode != 'approved':
                request.policy_hint = self.env._('Pengajuan ini dicatat, tetapi belum dibayar otomatis: Kebijakan Penggajian yang berlaku belum memakai persetujuan lembur.')
            elif not policy._has_overtime(request._version()):
                request.policy_hint = self.env._('Menurut Kebijakan Penggajian, karyawan ini tidak mendapat upah lembur.')
            elif policy._is_exempt(request._version()):
                request.policy_hint = False
            else:
                request.policy_hint = self.env._('Yang dibayar adalah jam yang disetujui dan benar-benar tercatat di absensi.')

    @api.depends('day_ids.payslip_id.state')
    def _compute_payslip_id(self):
        for request in self:
            request.payslip_id = request.sudo().day_ids.payslip_id._live()[:1]

    @api.depends('employee_id', 'date')
    def _compute_display_name(self):
        for request in self:
            request.display_name = self.env._('Lembur %(name)s, %(date)s', name=request.employee_id.name or '', date=format_date(self.env, request.date) if request.date else '')

    @api.constrains('employee_id', 'date', 'hour_from', 'hour_to', 'state')
    def _check_overlap(self):
        for request in self.filtered(lambda r: r.state != 'refused'):
            start, stop = request._absolute()
            for other in self.sudo().search([('id', '!=', request.id), ('employee_id', '=', request.employee_id.id), ('state', '!=', 'refused'),
                                             ('date', '>=', request.date - timedelta(days=1)), ('date', '<=', request.date + timedelta(days=1))]):
                a, b = other._absolute()
                if start < b and a < stop:
                    raise ValidationError(self.env._('%(name)s sudah punya pengajuan lembur pada %(date)s jam %(start)s–%(stop)s. Ubah yang itu, atau pilih jam lain.',
                                                     name=request.employee_id.name, date=format_date(self.env, other.date), start=H.clock(other.hour_from), stop=H.clock(other.hour_to)))

    # ------------------------------------------------------------------ data
    def _absolute(self):
        start = self.date.toordinal() * 24.0 + self.hour_from
        return start, start + self.hours

    def _interval(self, reader):
        return reader.at(self.date, self.hour_from), reader.at(self.date, self.hour_from + self.hours)

    def _version(self):
        employee = self.employee_id.sudo()
        return employee._get_versions_with_contract_overlap_with_period(self.date, self.date)[-1:] or employee.version_id

    @api.model
    def _policy_for(self, employee, day):
        employee = employee.sudo()
        policies = self.env['hr.payroll.policy']._for_company(employee.company_id or self.env.company)
        version = employee._get_versions_with_contract_overlap_with_period(day, day)[-1:] or employee.version_id
        return policies._pick(version, day) if version else policies.browse()

    # ------------------------------------------------------------------ alur
    def _check_not_paid(self):
        paid = self.sudo().filtered(lambda r: r.payslip_id)[:1]
        if paid:
            raise UserError(self.env._('%(name)s sudah masuk slip gaji %(slip)s, jadi tidak bisa diubah lagi.', name=paid.display_name, slip=paid.payslip_id.number or paid.payslip_id.name))

    def action_submit(self):
        for request in self.filtered(lambda r: r.state == 'draft'):
            policy = self._policy_for(request.employee_id, request.date)
            if policy and policy.overtime_mode == 'approved' and not policy._has_overtime(request._version()):
                raise UserError(self.env._('Menurut Kebijakan Penggajian, %s tidak mendapat upah lembur, jadi tidak perlu diajukan.', request.employee_id.name))
            request.sudo().state = 'submitted'
            if request.approver_id:
                request.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=request.approver_id.id, summary=self.env._('Setujui lembur %s', request.employee_id.name))
        return True

    def _check_may_decide(self):
        for request in self:
            if request.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('Lembur Anda sendiri harus disetujui orang lain.'))
            if request.state in ('draft', 'submitted') and not request.can_approve:
                raise AccessError(self.env._('Yang bisa memutuskan lembur ini hanya %s atau petugas payroll.', request.approver_id.name or self.env._('atasannya')))

    def _finish(self, state, vals=None):
        requests = self.filtered(lambda r: r.state in ('draft', 'submitted'))
        requests._check_may_decide()
        requests.sudo().write(dict(vals or {}, state=state, decided_by_id=self.env.uid))
        requests.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return requests

    def action_approve(self):
        for request in self._finish('approved', {'refuse_reason': False}):
            request._mark_drafts(self.env._('Lembur %s disetujui sesudah slip ini dihitung.', format_date(self.env, request.date)))
            request._tell_employee(self.env._('Lembur Anda pada %s disetujui.', format_date(self.env, request.date)))
        return True

    def action_refuse(self):
        for request in self._finish('refused'):
            request._tell_employee(self.env._('Lembur Anda pada %s ditolak.', format_date(self.env, request.date)))
        return True

    def action_reset(self):
        """Kembali ke draf: pemiliknya selama belum diputuskan, sesudahnya hanya yang berhak memutuskan."""
        self._check_not_paid()
        for request in self:
            own = request.employee_id.sudo().user_id == self.env.user
            decider = not own and (self.env.user.has_group(HR_GROUP) or request.approver_id == self.env.user)
            if not (decider or (own and request.state in ('submitted', 'refused'))):
                raise UserError(self.env._('Lembur yang sudah diputuskan hanya bisa dibuka lagi oleh atasan atau petugas payroll.'))
            request._mark_drafts(self.env._('Lembur %s dibuka lagi sesudah slip ini dihitung.', format_date(self.env, request.date)))
            request.sudo().write({'state': 'draft', 'decided_by_id': False})
            request.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def _tell_employee(self, text):
        user = self.employee_id.sudo().user_id
        if user:
            self.sudo().message_notify(partner_ids=user.partner_id.ids, body=text, subject=self.display_name)

    def _mark_drafts(self, reason):
        """Slip draf tidak dihitung ulang diam-diam; petugas payroll diberi tahu supaya menghitungnya."""
        for request in self.sudo():
            slips = self.env['hr.payslip'].sudo().search([('employee_id', '=', request.employee_id.id), ('state', '=', 'draft'), ('refund_of_id', '=', False), ('date_to', '>=', request.date)])
            slips.filtered('policy_id').write({'policy_stale': reason})

    def write(self, vals):
        if not self.env.su:
            if 'state' in vals or 'decided_by_id' in vals:
                raise UserError(self.env._('Status lembur diubah lewat tombolnya.'))
            if vals.keys() & {'employee_id', 'date', 'hour_from', 'hour_to'} and self.filtered(lambda r: r.state in ('approved', 'refused')):
                raise UserError(self.env._('Lembur ini sudah diputuskan. Klik “Kembalikan ke Draf” dulu bila perlu diubah.'))
            if 'approver_id' in vals and not self.env.user.has_group(HR_GROUP):
                raise UserError(self.env._('Atasan yang menyetujui hanya bisa diganti petugas payroll.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        officer = self.env.su or self.env.user.has_group(HR_GROUP)
        for vals in vals_list:
            if not self.env.su:
                vals.pop('state', None)
                vals.pop('decided_by_id', None)
            if not officer:
                vals.pop('approver_id', None)
        return super().create(vals_list)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_decided(self):
        if self.filtered(lambda r: r.state == 'approved'):
            raise UserError(self.env._('Lembur yang sudah disetujui tidak bisa dihapus. Klik “Kembalikan ke Draf” dulu.'))
