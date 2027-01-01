from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

from .attendance_import import to_local, to_utc, tz_of

OFFICER = 'hr_attendance.group_hr_attendance_user'


def clock(hours):
    minutes = round(hours * 60)
    return f'{minutes // 60 % 24:02d}.{minutes % 60:02d}'


class HcmAttendanceCorrection(models.Model):
    _name = 'hcm.attendance.correction'
    _description = 'Koreksi Absensi'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, default=lambda s: s.env.user.employee_id, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', compute='_compute_org', store=True, index=True)
    department_id = fields.Many2one('hr.department', 'Departemen', compute='_compute_org', store=True)
    approver_id = fields.Many2one('res.users', 'Diputuskan Atasan', compute='_compute_org', store=True, index=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today, index=True, tracking=True)
    hour_in = fields.Float('Jam Masuk', compute='_compute_hours', store=True, readonly=False, tracking=True)
    hour_out = fields.Float('Jam Keluar', compute='_compute_hours', store=True, readonly=False, tracking=True, help='Bila lebih kecil dari jam masuk, berarti pulang keesokan harinya.')
    reason = fields.Char('Alasan', required=True, tracking=True)
    recorded = fields.Char('Tercatat Sekarang', compute='_compute_recorded')
    before = fields.Char('Tercatat Sebelumnya', readonly=True, copy=False)
    attendance_id = fields.Many2one('hr.attendance', 'Absensi', readonly=True, copy=False, ondelete='set null')
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu Atasan'), ('approved', 'Disetujui'), ('refused', 'Ditolak')], 'Status', default='draft', required=True, readonly=True,
                             copy=False, tracking=True, index=True)
    refuse_reason = fields.Char('Alasan Ditolak', copy=False, tracking=True)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    can_decide = fields.Boolean(compute='_compute_can_decide', search='_search_can_decide')

    _hours = models.Constraint('CHECK(hour_in >= 0 AND hour_in < 24 AND hour_out >= 0 AND hour_out < 24)', 'Jam diisi antara 00.00 dan 23.59.')

    @api.depends('employee_id')
    def _compute_org(self):
        for rec in self:
            person = rec.employee_id.sudo()
            rec.company_id, rec.department_id = person.company_id, person.department_id
            candidates = [person.attendance_manager_id, person.parent_id.user_id, person.department_id.manager_id.user_id]
            rec.approver_id = next((u for u in candidates if u and u.active and u != person.user_id), False)

    def _rows(self):
        """Absensi yang tercatat pada hari kerja ini."""
        self.ensure_one()
        person = self.employee_id.sudo()
        if not person or not self.date:
            return self.env['hr.attendance'].sudo()
        tz, cutoff = tz_of(person), self.env['hcm.policy']._for(person.company_id).day_cutoff
        start = to_utc(datetime.combine(self.date, time.min) + timedelta(hours=cutoff), tz)
        stop = to_utc(datetime.combine(self.date + timedelta(days=1), time.min) + timedelta(hours=cutoff), tz)
        return self.env['hr.attendance'].sudo().search([('employee_id', '=', person.id), ('check_in', '>=', start), ('check_in', '<', stop), ('state', '!=', 'refused')], order='check_in')

    def _text(self, rows):
        if not rows:
            return self.env._('Tidak ada absensi')
        tz = tz_of(self.employee_id.sudo())
        return ', '.join(f"{to_local(began, tz):%H.%M}–{to_local(ended, tz):%H.%M}" if ended else f'{to_local(began, tz):%H.%M}–?' for _row, began, ended in rows._hcm_spans())

    @api.depends('employee_id', 'date')
    def _compute_recorded(self):
        for rec in self:
            rec.recorded = rec._text(rec._rows()) if rec.employee_id and rec.date else False

    @api.depends('employee_id', 'date')
    def _compute_hours(self):
        """Terisi dari yang sudah tercatat, atau dari jam kerja karyawan ini; biasanya tinggal membetulkan satu angka."""
        for rec in self:
            if rec.state != 'draft' or not rec.employee_id or not rec.date:
                rec.hour_in, rec.hour_out = rec.hour_in, rec.hour_out
                continue
            person, spans = rec.employee_id.sudo(), rec._rows()._hcm_spans()
            tz, local = tz_of(person), lambda moment: moment.hour + moment.minute / 60.0
            policy = self.env['hr.overtime.request']._policy_for(person, rec.date)
            begin = policy.work_start if policy else 8.0
            rec.hour_in = local(to_local(spans[0][1], tz)) if spans else begin
            last = spans and spans[-1][2]
            rec.hour_out = local(to_local(last, tz)) if last else begin + 8.0 + (policy.break_hours if policy else 1.0)

    @api.depends_context('uid')
    @api.depends('state', 'approver_id', 'employee_id')
    def _compute_can_decide(self):
        officer, user = self.env.user.has_group(OFFICER), self.env.user
        stands_for = self.env['clickerp.approval.delegation']._acting_for(user) | user
        for rec in self:
            rec.can_decide = rec.state == 'submitted' and rec.employee_id.sudo().user_id != user and (officer or rec.approver_id in stands_for)

    def _search_can_decide(self, operator, value):
        if operator != 'in':
            return NotImplemented
        stands_for = self.env['clickerp.approval.delegation']._acting_for(self.env.user) | self.env.user
        domain = fields.Domain([('state', '=', 'submitted'), ('employee_id.user_id', '!=', self.env.uid)])
        if not self.env.user.has_group(OFFICER):
            domain &= fields.Domain('approver_id', 'in', stands_for.ids)
        return domain if True in value else ~domain

    @api.depends('employee_id', 'date')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Koreksi %(name)s, %(date)s', name=rec.employee_id.name or '', date=format_date(self.env, rec.date) if rec.date else '')

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                for name in ('state', 'decided_by_id', 'attendance_id', 'before', 'approver_id'):
                    vals.pop(name, None)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if {'state', 'decided_by_id', 'attendance_id', 'before', 'approver_id'} & set(vals):
                raise UserError(self.env._('Keputusan koreksi diubah lewat tombolnya.'))
            locked = {'employee_id', 'date', 'hour_in', 'hour_out', 'reason'} & set(vals)
            if locked and self.filtered(lambda r: r.state != 'draft' and not (locked <= set(r._adjust_names) and r._adjust_open())):
                raise UserError(self.env._('Koreksi yang sudah diajukan tidak bisa diubah. Tarik dulu ke draf bila perlu.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if self.filtered(lambda r: r.state != 'draft'):
            raise UserError(self.env._('Hanya draf yang bisa dihapus.'))

    def _check_date(self):
        for rec in self:
            person, today = rec.employee_id.sudo(), self.env['hcm.reminder']._today(rec.company_id)
            policy = self.env['hcm.policy']._for(rec.company_id)
            if rec.date > today:
                raise ValidationError(self.env._('Tanggalnya belum terjadi.'))
            if (today - rec.date).days > policy.correction_days and not self.env.user.has_group(OFFICER) and not self.env.su:
                raise ValidationError(self.env._('Koreksi diajukan paling lambat %s hari sesudahnya. Untuk tanggal ini, hubungi bagian SDM.', policy.correction_days))
            if rec.date in self.env['hr.payslip.policy.day'].sudo()._counted_dates(person, rec.date, rec.date):
                raise ValidationError(self.env._('%s sudah masuk slip gaji, jadi absensinya tidak bisa diubah lagi.', format_date(self.env, rec.date)))
            start, stop = rec._interval()
            if start > fields.Datetime.now() or stop > fields.Datetime.now():
                raise ValidationError(self.env._('Jam masuk atau keluarnya belum terjadi.'))

    def _interval(self):
        self.ensure_one()
        tz, day = tz_of(self.employee_id.sudo()), datetime.combine(self.date, time.min)
        at = lambda hours: day + timedelta(minutes=round(hours * 60))
        start, stop = at(self.hour_in), at(self.hour_out)
        return to_utc(start, tz), to_utc(stop + timedelta(days=1) if stop <= start else stop, tz)

    # ------------------------------------------------------------------ alur
    def action_submit(self):
        for rec in self.filtered(lambda r: r.state == 'draft'):
            rec._check_date()
            rec.sudo().write({'state': 'submitted', 'refuse_reason': False})
            rec._adjust_freeze()
            receiver = self.env['clickerp.approval.delegation']._resolve(rec.approver_id)[0] if rec.approver_id else rec.approver_id
            if receiver and receiver != rec.employee_id.sudo().user_id:
                rec.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=receiver.id, summary=self.env._('Putuskan koreksi absen %s', rec.employee_id.name))
        return True

    def _check_may_decide(self):
        for rec in self:
            if rec.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('Koreksi absen Anda sendiri harus diputuskan orang lain.'))
            if rec.state != 'submitted':
                raise UserError(self.env._('Koreksi ini tidak sedang menunggu keputusan.'))
            if not rec.can_decide:
                raise AccessError(self.env._('Yang bisa memutuskan koreksi ini hanya %s atau petugas absensi.', rec.approver_id.name or self.env._('atasannya')))

    def action_approve(self):
        for rec in self:
            rec.lock_for_update()
            rec._check_may_decide()
            rec._check_date()
            if rec._adjust_pause():
                continue
            changed = rec._adjust_diff()
            rows, (start, stop) = rec._rows(), rec._interval()
            before, Attendance = rec._text(rows), self.env['hr.attendance'].sudo()
            row = rows._hcm_spans()[0][0] if rows else rows
            (rows - row).unlink()       # hari itu menjadi satu catatan, sesuai yang disetujui
            vals = {'check_in': start, 'check_out': stop, 'hcm_single': False}
            if row:
                row.write(vals)
            else:
                row = Attendance.create(dict(vals, employee_id=rec.employee_id.id))
            if row.state == 'draft':
                row.action_validate()
            rec = rec.sudo()        # pengganti tidak lagi berhak membacanya begitu keputusannya tersimpan
            rec.write({'state': 'approved', 'decided_by_id': self.env.uid, 'attendance_id': row.id, 'before': before})
            row.message_post(body=self.env._('Dikoreksi menjadi %(start)s–%(stop)s, disetujui %(user)s. Sebelumnya: %(before)s. Alasan: %(reason)s', start=clock(rec.hour_in), stop=clock(rec.hour_out),
                                             user=self.env.user.name, before=before, reason=rec.reason))
            rec._adjust_done() if changed else None
            rec._close(False if changed else self.env._('Koreksi absen Anda untuk %s disetujui.', format_date(self.env, rec.date)))
            rec._mark_drafts()
        self.env['hcm.attendance.issue'].sudo()._sync(self.sudo().company_id)
        return True

    def action_refuse(self):
        for rec in self:
            rec._check_may_decide()
            if not (rec.refuse_reason or '').strip():
                raise UserError(self.env._('Isi “Alasan Ditolak” dulu, supaya karyawannya tahu apa yang perlu dibetulkan.'))
            rec = rec.sudo()
            rec.write({'state': 'refused', 'decided_by_id': self.env.uid})
            rec._close(self.env._('Koreksi absen Anda untuk %(date)s ditolak: %(reason)s', date=format_date(self.env, rec.date), reason=rec.refuse_reason))
        return True

    def action_reset(self):
        """Ditarik pemiliknya selama belum disetujui, atau diajukan ulang sesudah ditolak."""
        for rec in self:
            if rec.state not in ('submitted', 'refused') or not (rec.employee_id.sudo().user_id == self.env.user or rec.create_uid == self.env.user or self.env.user.has_group(OFFICER)):
                raise UserError(self.env._('Koreksi ini tidak bisa ditarik lagi.'))
            rec.sudo().write({'state': 'draft', 'decided_by_id': False})
            rec.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def _close(self, text):
        self.activity_unlink(['mail.mail_activity_data_todo'])
        user = self.employee_id.user_id
        if text and user and user != self.env.user:
            self.message_notify(partner_ids=user.partner_id.ids, body=text, subject=self.display_name)

    def _mark_drafts(self):
        slips = self.env['hr.payslip'].sudo().search([('employee_id', '=', self.employee_id.id), ('state', '=', 'draft'), ('refund_of_id', '=', False), ('date_to', '>=', self.date)])
        slips.filtered('policy_id').write({'policy_stale': self.env._('Absensi %s dikoreksi sesudah slip ini dihitung.', format_date(self.env, self.date))})
