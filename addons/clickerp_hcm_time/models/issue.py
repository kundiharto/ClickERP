from collections import defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import format_date

from .attendance_import import to_local, to_utc, tz_of

KINDS = [('open', 'Lupa Absen Keluar'), ('single', 'Hanya Satu Kali Absen'), ('duplicate', 'Absen Berulang'), ('leave', 'Absen Saat Cuti'), ('shift', 'Dijadwalkan Saat Cuti'),
         ('late', 'Terlambat Berulang'), ('area', 'Di Luar Area')]


class HcmAttendanceIssue(models.Model):
    """Yang perlu dilihat orang. Dibuat dan ditutup sendiri mengikuti datanya; hari terlambat dan tidak hadir tetap dihitung di satu tempat, yaitu Terlambat dan Tidak Hadir."""
    _name = 'hcm.attendance.issue'
    _description = 'Masalah Absensi'
    _order = 'date desc, id desc'

    key = fields.Char(required=True, readonly=True, index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    department_id = fields.Many2one('hr.department', 'Departemen', related='employee_id.department_id')
    date = fields.Date('Tanggal', required=True, readonly=True, index=True)
    kind = fields.Selection(KINDS, 'Masalah', required=True, readonly=True, index=True)
    note = fields.Char('Rincian', readonly=True)
    attendance_id = fields.Many2one('hr.attendance', 'Absensi', readonly=True, ondelete='set null')
    state = fields.Selection([('open', 'Perlu Dilihat'), ('resolved', 'Beres'), ('ignored', 'Dibiarkan')], 'Status', default='open', required=True, readonly=True, index=True)
    decided_by_id = fields.Many2one('res.users', 'Dibiarkan Oleh', readonly=True)

    _key_unique = models.Constraint('unique(key)', 'Masalah ini sudah tercatat.')

    @api.depends('employee_id', 'kind', 'date')
    def _compute_display_name(self):
        kinds = dict(self._fields['kind']._description_selection(self.env))
        for rec in self:
            rec.display_name = f"{rec.employee_id.name or ''}, {kinds.get(rec.kind, '')} {format_date(self.env, rec.date) if rec.date else ''}"

    def action_ignore(self):
        self.check_access('write')
        self.sudo().filtered(lambda r: r.state == 'open').write({'state': 'ignored', 'decided_by_id': self.env.uid})
        return True

    def action_reopen(self):
        self.check_access('write')
        self.sudo().filtered(lambda r: r.state == 'ignored').write({'state': 'open', 'decided_by_id': False})
        return True

    def action_fix(self):
        """Buka tempat memperbaikinya."""
        self.ensure_one()
        if self.kind in ('open', 'single', 'duplicate', 'area'):
            old = self.env['hcm.attendance.correction'].search([('employee_id', '=', self.employee_id.id), ('date', '=', self.date), ('state', 'in', ['draft', 'submitted'])], limit=1)
            return {'type': 'ir.actions.act_window', 'name': self.env._('Koreksi Absensi'), 'res_model': 'hcm.attendance.correction', 'view_mode': 'form', 'res_id': old.id or False,
                    'context': {'default_employee_id': self.employee_id.id, 'default_date': fields.Date.to_string(self.date)}}
        if self.kind == 'late':
            return {'type': 'ir.actions.act_window', 'name': self.env._('Terlambat'), 'res_model': 'hr.attendance.exception', 'view_mode': 'list,form', 'domain': [('employee_id', '=', self.employee_id.id), ('kind', '=', 'late')]}
        return {'type': 'ir.actions.act_window', 'name': self.env._('Cuti'), 'res_model': 'hr.leave', 'view_mode': 'list,form', 'domain': [('employee_id', '=', self.employee_id.id), ('state', '=', 'validate')]}

    # ------------------------------------------------------------------ mengikuti data
    @api.model
    def _cron_sync(self):
        self._sync(self.env['hcm.policy'].sudo().search([]).company_id)

    @api.model
    def _sync(self, companies):
        """Samakan daftar dengan keadaan sebulan terakhir. Boleh dijalankan berulang; yang sudah dibiarkan orang tidak dibuka lagi."""
        for company in companies:
            today = self.env['hcm.reminder']._today(company)
            first = today - relativedelta(months=1)
            found = self.sudo().with_company(company)._scan(company, first, today)
            existing = {r.key: r for r in self.sudo().search([('company_id', '=', company.id), '|', ('date', '>=', first), ('state', '=', 'open')])}
            self.sudo().create([dict(vals, key=key, company_id=company.id) for key, vals in found.items() if key not in existing])
            for key, vals in found.items():
                row = existing.get(key)
                if row and row.state == 'resolved':
                    row.write({**vals, 'state': 'open'})
                elif row and row.note != vals.get('note'):
                    row.note = vals.get('note')
            gone = [r.id for key, r in existing.items() if key not in found and r.state == 'open']
            self.sudo().browse(gone).write({'state': 'resolved'})

    @api.model
    def _scan(self, company, first, last):
        """{kunci: isi} masalah yang ada sekarang."""
        policy, found, now = self.env['hcm.policy']._for(company), {}, fields.Datetime.now()

        def add(kind, employee, day, note, ref, attendance=None):
            found[f'{kind}:{employee.id}:{ref}'] = {'kind': kind, 'employee_id': employee.id, 'date': day, 'note': note, 'attendance_id': attendance.id if attendance else False}

        edge = to_utc(datetime.combine(first, time.min), ZoneInfo(company.tz or 'Asia/Jakarta'))
        rows = self.env['hr.attendance'].search([('employee_id.company_id', '=', company.id), ('check_in', '>=', edge), ('state', '!=', 'refused'), ('source_attendance_id', '=', False), ('time_rule_id', '=', False)], order='employee_id, check_in')
        leaves = defaultdict(self.env['hr.leave'].browse)
        for leave in self.env['hr.leave'].search([('employee_id.company_id', '=', company.id), ('state', '=', 'validate'), ('date_to', '>=', edge), ('work_entry_type_id.count_as', '=', 'absence')]):
            leaves[leave.employee_id] |= leave
        previous = None
        for row in rows:
            employee, start = row.employee_id, to_local(row.check_in, tz_of(row.employee_id))
            if not row.check_out:
                if now - row.check_in > timedelta(hours=policy.open_hours):
                    add('open', employee, start.date(), self.env._('Masuk %s, belum ada jam keluar.', f'{start:%H.%M}'), row.id, row)
            elif row.hcm_single:
                add('single', employee, start.date(), self.env._('Mesin hanya mencatat jam %s.', f'{start:%H.%M}'), row.id, row)
            if previous and previous.employee_id == employee and policy.punch_gap and (row.check_in - previous.check_in) < timedelta(minutes=policy.punch_gap):
                add('duplicate', employee, start.date(), self.env._('Dua absen masuk berjarak %s menit.', int((row.check_in - previous.check_in).total_seconds() // 60)), row.id, row)
            if row.hcm_area == 'outside':
                add('area', employee, start.date(), self.env._('Di luar area %s.', row.hcm_area_id.name or '-'), row.id, row)
            for leave in leaves.get(employee, ()):
                if leave.date_from <= row.check_in < leave.date_to:
                    add('leave', employee, start.date(), self.env._('Tercatat masuk %s, padahal sedang cuti.', f'{start:%H.%M}'), row.id, row)
            previous = row
        for employee, taken in leaves.items():
            for leave in taken:
                for slot in self.env['clickerp.planning.slot'].search([('employee_id', '=', employee.id), ('state', '=', 'published'), ('start_datetime', '<', leave.date_to), ('end_datetime', '>', leave.date_from)]):
                    day = to_local(slot.start_datetime, tz_of(employee)).date()
                    if day >= first:
                        add('shift', employee, day, self.env._('Shift tetap terbit pada hari cutinya.'), slot.id)
        if policy.late_repeat_count:
            since = last - timedelta(days=policy.late_repeat_days)
            for employee, count, latest in self.env['hr.attendance.exception']._read_group(
                    [('company_id', '=', company.id), ('kind', '=', 'late'), ('date', '>', since), ('decision', '!=', 'excused')], ['employee_id'], ['__count', 'date:max'],
                    having=[('__count', '>=', policy.late_repeat_count)]):
                add('late', employee, latest, self.env._('%(count)s kali dalam %(days)s hari.', count=count, days=policy.late_repeat_days), f'{latest:%Y-%m}')
        return found
