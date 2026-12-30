from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib import holidays as H
from ..models.attendance_import import to_utc


class HcmHolidayLoad(models.TransientModel):
    _name = 'hcm.holiday.load'
    _description = 'Isi Hari Libur'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, readonly=True)
    text = fields.Text('Daftar Libur', required=True)
    source = fields.Char('Dasar', help='Misalnya nomor Surat Keputusan Bersama.')
    line_ids = fields.One2many('hcm.holiday.load.line', 'load_id', 'Yang Terbaca', compute='_compute_lines', store=True, readonly=False)
    unread = fields.Text('Baris yang Tidak Terbaca', compute='_compute_lines', store=True)
    joint_rule = fields.Char('Cuti Bersama', compute='_compute_joint_rule')

    @api.depends('text')
    def _compute_lines(self):
        for rec in self:
            found, unread = H.read(rec.text)
            rec.line_ids = [(5, 0, 0), *((0, 0, {'date': day, 'name': name, 'kind': kind}) for day, name, kind in found)]
            rec.unread = '\n'.join(unread) or False

    @api.depends('company_id')
    def _compute_joint_rule(self):
        for rec in self:
            policy = self.env['hcm.policy']._for(rec.company_id)
            rec.joint_rule = dict(policy._fields['joint_leave_rule']._description_selection(self.env))[policy.joint_leave_rule]

    def _bounds(self, day):
        tz = ZoneInfo(self.company_id.tz or 'Asia/Jakarta')
        return to_utc(datetime.combine(day, time.min), tz), to_utc(datetime.combine(day, time.max).replace(microsecond=0), tz)

    def action_save(self):
        """Boleh diulang: tanggal yang sudah tercatat hanya diperbarui nama dan dasarnya."""
        self.ensure_one()
        if not self.env.user.has_group('hr.group_hr_manager') and not self.env.su:
            raise UserError(self.env._('Hari libur diisi Manajer SDM.'))
        if not self.line_ids:
            raise UserError(self.env._('Belum ada tanggal yang terbaca. Contoh yang dikenali: 17 Agustus 2027 Hari Kemerdekaan.'))
        policy, Holiday = self.env['hcm.policy']._for(self.company_id), self.env['resource.calendar.leaves'].sudo()
        added = changed = 0
        short = self.env['hr.employee']
        for line in self.line_ids:
            if line.kind == 'joint' and policy.joint_leave_rule == 'work':
                continue
            if line.kind == 'joint' and policy.joint_leave_rule == 'deduct':
                done, missing = self._deduct(policy, line)
                added, short = added + bool(done), short | missing
                continue
            start, stop = self._bounds(line.date)
            old = Holiday.search([('resource_id', '=', False), ('calendar_id', '=', False), ('company_id', '=', self.company_id.id), ('date_from', '<=', stop), ('date_to', '>=', start)], limit=1)
            vals = {'name': line.name, 'hcm_kind': line.kind, 'hcm_source': self.source or old.hcm_source}
            if old:
                changed += any(old[name] != value for name, value in vals.items())
                old.write(vals)
            else:
                Holiday.create({**vals, 'date_from': start, 'date_to': stop, 'company_id': self.company_id.id})
                added += 1
        message = self.env._('%(added)s hari ditambahkan, %(changed)s diperbarui.', added=added, changed=changed)
        if short:
            message += ' ' + self.env._('%(count)s orang tidak punya cukup saldo cuti untuk cuti bersama: %(names)s.', count=len(short), names=', '.join(short.sudo().mapped('name')[:10]))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'warning' if short else 'success', 'title': self.env._('Hari libur tersimpan'), 'message': message, 'sticky': bool(short),
                                                                                      'next': {'type': 'ir.actions.act_window_close'}}}

    def _deduct(self, policy, line):
        """Cuti bersama yang memotong saldo: satu cuti disetujui per karyawan. (yang tercatat, yang saldonya kurang)"""
        if not policy.annual_type_id:
            raise guide_error(self.env, self.env._('Cuti bersama memotong cuti tahunan, tetapi jenis cuti tahunannya belum dipilih. Pilih di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                              'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
        Leave = self.env['hr.leave'].sudo().with_company(self.company_id).with_context(tracking_disable=True, mail_activity_automation_skip=True, mail_notify_force_send=False, leave_fast_create=True)
        done, missing = self.env['hr.employee'], self.env['hr.employee']
        for employee in self.env['hr.employee'].sudo().search([('company_id', '=', self.company_id.id)]):
            if Leave.search_count([('employee_id', '=', employee.id), ('state', 'not in', ['refuse', 'cancel']), ('request_date_from', '<=', line.date), ('request_date_to', '>=', line.date)], limit=1):
                continue
            if not employee.resource_calendar_id.get_work_hours_count(line.date, line.date, compute_leaves=True):
                continue        # hari itu memang bukan hari kerjanya
            try:
                with self.env.cr.savepoint():
                    leave = Leave.create({'employee_id': employee.id, 'work_entry_type_id': policy.annual_type_id.id, 'request_date_from': line.date, 'request_date_to': line.date, 'name': line.name})
                    if leave.state != 'validate':
                        leave._action_validate(check_state=False)
                    self.env.flush_all()
                done |= employee
            except (UserError, ValidationError):
                missing |= employee
        return done, missing


class HcmHolidayLoadLine(models.TransientModel):
    _name = 'hcm.holiday.load.line'
    _description = 'Hari Libur yang Terbaca'
    _order = 'date'

    load_id = fields.Many2one('hcm.holiday.load', required=True, ondelete='cascade')
    date = fields.Date('Tanggal', required=True)
    name = fields.Char('Nama', required=True)
    kind = fields.Selection([('national', 'Libur Nasional'), ('joint', 'Cuti Bersama'), ('company', 'Libur Perusahaan')], 'Jenis', required=True, default='national')

    @api.depends('date', 'name')
    def _compute_display_name(self):
        for line in self:
            line.display_name = f"{format_date(self.env, line.date) if line.date else ''} {line.name or ''}".strip()
