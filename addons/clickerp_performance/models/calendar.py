"""BusinessHoursService: jadwal kerja berversi. Jadwal, shift, dan libur tetap dikelola di `resource.calendar`; di sini hanya salinan bekunya."""
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.addons.base.models.res_partner import _tz_get
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, pi_timezone
from odoo.exceptions import UserError, ValidationError

from ..lib import calendar_spec, intervals

EPOCH = datetime(1970, 1, 1)
HORIZON_DAYS = 400


class WorkCalendarVersion(models.Model):
    _name = 'clickerp.work.calendar.version'
    _description = 'Versi Jadwal Kerja'
    _order = 'calendar_id, effective_from desc, id desc'
    _rec_name = 'calendar_id'

    calendar_id = fields.Many2one('resource.calendar', 'Jadwal Kerja', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    effective_from = fields.Datetime('Berlaku Mulai', required=True, readonly=True)
    timezone = fields.Char('Zona Waktu', readonly=True)
    spec = fields.Json(readonly=True)
    digest = fields.Char('Sidik Isi', readonly=True)

    _moment = models.Constraint('unique(calendar_id, effective_from)', 'Versi jadwal untuk waktu itu sudah ada.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise UserError(self.env._('Versi jadwal dibuat otomatis saat jadwal kerja atau hari libur berubah.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise UserError(self.env._('Versi jadwal tidak dapat diubah. Ubah jadwal kerjanya; versi baru dibuat otomatis.'))
        return super().write(vals)


class ResourceCalendar(models.Model):
    _inherit = 'resource.calendar'

    work_tz = fields.Selection(_tz_get, 'Zona Waktu Jadwal', help='Zona waktu untuk menghitung jam kerja SLA dan kapasitas. Kosong = zona waktu perusahaan.')
    work_version_ids = fields.One2many('clickerp.work.calendar.version', 'calendar_id', 'Riwayat Versi', readonly=True)

    def _work_spec(self):
        self.ensure_one()
        calendar = self.sudo().with_context(active_test=False)
        weekly, dated = {}, {}

        def slot(line):
            if line.hour_to > line.hour_from:
                return [round(line.hour_from * 3600), round(min(line.hour_to, 24) * 3600)]
            return [8 * 3600, min(round((8 + line.duration_hours) * 3600), 86400)]

        lines = calendar.attendance_ids
        if calendar.calendar_type == 'variable':
            today = fields.Date.today()
            for day, rows in calendar._get_attendances_by_date(today - timedelta(days=HORIZON_DAYS), today + timedelta(days=HORIZON_DAYS)).items():
                if rows:
                    dated[day.isoformat()] = sorted(slot(r) for r in rows)
        else:
            for line in lines.filtered(lambda l: not l.date):
                weekly.setdefault(line.dayofweek, []).append(slot(line))
        company = calendar.company_id or self.env.company
        leaves = self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('count_as', '=', 'absence'), '|', ('calendar_id', '=', calendar.id),
            '&', ('calendar_id', '=', False), ('company_id', 'in', (company.id, False))], order='date_from, id')
        return {'tz': calendar.work_tz or str(pi_timezone(self.env, company)), 'weekly': {k: sorted(v) for k, v in weekly.items()}, 'dated': dated,
                'leaves': [[l.date_from.isoformat(), l.date_to.isoformat()] for l in leaves]}

    def _work_snapshot(self, force=False):
        """Simpan versi baru bila isinya berubah. Jadwal yang belum pernah dipakai menunggu pemakaian pertamanya, kecuali `force`."""
        Version = internal(self.env['clickerp.work.calendar.version'].sudo())
        now = self.env['clickerp.work.hours']._now()
        for calendar in self.exists():
            latest = Version.search([('calendar_id', '=', calendar.id)], limit=1)
            if not latest and not force:
                continue
            spec = calendar._work_spec()
            digest = calendar_spec.digest(spec)
            if latest.digest == digest:
                continue
            vals = {'spec': spec, 'digest': digest, 'timezone': spec['tz']}
            if latest and latest.effective_from >= now:
                latest.write(vals)
            else:
                Version.create({'calendar_id': calendar.id, 'company_id': calendar.company_id.id, 'effective_from': now if latest else EPOCH, **vals})

    def _work_series(self):
        """[(berlaku_mulai, spec)] dari yang terlama."""
        self.ensure_one()
        domain = [('calendar_id', '=', self.id)]
        versions = self.env['clickerp.work.calendar.version'].sudo().search(domain, order='effective_from')
        if not versions:
            self._work_snapshot(force=True)
            versions = self.env['clickerp.work.calendar.version'].sudo().search(domain, order='effective_from')
        return [(v.effective_from, v.spec) for v in versions]

    def write(self, vals):
        res = super().write(vals)
        if {'work_tz', 'attendance_ids', 'calendar_type', 'global_leave_ids', 'leave_ids', 'company_id'} & set(vals):
            self._work_snapshot()
        return res

    @api.model
    def _cron_refresh_versions(self):
        """Jadwal bertanggal dibentangkan 400 hari ke depan, jadi perlu diperpanjang berkala."""
        self.env['clickerp.work.calendar.version'].sudo().search([]).calendar_id.filtered(lambda c: c.calendar_type == 'variable')._work_snapshot()


class ResourceCalendarAttendance(models.Model):
    _inherit = 'resource.calendar.attendance'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.calendar_id._work_snapshot()
        return lines

    def write(self, vals):
        calendars = self.calendar_id
        res = super().write(vals)
        (calendars | self.calendar_id)._work_snapshot()
        return res

    def unlink(self):
        calendars = self.calendar_id
        res = super().unlink()
        calendars._work_snapshot()
        return res


class ResourceCalendarLeaves(models.Model):
    _inherit = 'resource.calendar.leaves'

    def _work_calendars(self):
        """Hanya libur umum yang mengubah jam SLA; ketidakhadiran karyawan hanya mengurangi kapasitasnya."""
        public = self.filtered(lambda l: not l.resource_id)
        calendars = public.calendar_id
        if public.filtered(lambda l: not l.calendar_id):
            calendars |= self.env['clickerp.work.calendar.version'].sudo().search([]).calendar_id
        return calendars

    @api.model_create_multi
    def create(self, vals_list):
        leaves = super().create(vals_list)
        leaves._work_calendars()._work_snapshot()
        return leaves

    def write(self, vals):
        calendars = self._work_calendars()
        res = super().write(vals)
        (calendars | self._work_calendars())._work_snapshot()
        return res

    def unlink(self):
        calendars = self._work_calendars()
        res = super().unlink()
        calendars._work_snapshot()
        return res


class WorkCalendarAssignment(models.Model):
    _name = 'clickerp.work.calendar.assignment'
    _description = 'Penetapan Kalender SLA'
    _inherit = ['mail.thread']
    _order = 'company_id, employee_id, department_id, id'
    _rec_name = 'calendar_id'

    calendar_id = fields.Many2one('resource.calendar', 'Jadwal Kerja', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', index='btree_not_null', tracking=True, help='Kosongkan bila berlaku untuk departemen atau perusahaan.')
    department_id = fields.Many2one('hr.department', 'Departemen', index='btree_not_null', tracking=True, help='Berlaku juga untuk departemen di bawahnya. Kosong = seluruh perusahaan.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    active = fields.Boolean('Aktif', default=True)

    _target = models.UniqueIndex('(company_id, COALESCE(employee_id, 0), COALESCE(department_id, 0)) WHERE active', 'Sudah ada kalender untuk sasaran ini.')

    @api.constrains('employee_id', 'department_id')
    def _check_scope(self):
        if any(r.employee_id and r.department_id for r in self):
            raise ValidationError(self.env._('Pilih karyawan atau departemen, jangan keduanya.'))


class WorkHours(models.AbstractModel):
    _name = 'clickerp.work.hours'
    _description = 'Layanan Jam Kerja'

    @api.model
    def _now(self):
        return self.env.cr.now().replace(microsecond=0)

    @api.model
    def _resolve(self, user, company, department=None, version=None):
        """Kalender SLA: kebijakan → karyawan → departemen dan induknya → perusahaan → jadwal kerja perusahaan."""
        if version and version.calendar_id:
            return version.calendar_id
        Assignment = self.env['clickerp.work.calendar.assignment'].sudo()
        scope = [('company_id', '=', company.id)]
        employee = self._employee(user, company)
        if employee:
            found = Assignment.search([*scope, ('employee_id', '=', employee.id)], limit=1)
            if found:
                return found.calendar_id
        node = department or employee.department_id
        while node:
            found = Assignment.search([*scope, ('department_id', '=', node.id)], limit=1)
            if found:
                return found.calendar_id
            node = node.parent_id
        found = Assignment.search([*scope, ('department_id', '=', False), ('employee_id', '=', False)], limit=1)
        return found.calendar_id or company.sudo().resource_calendar_id

    @api.model
    def _employee(self, user, company):
        if not user:
            return self.env['hr.employee'].sudo()
        employees = self.env['hr.employee'].sudo().with_context(allowed_company_ids=company.ids).search([('user_id', '=', user.id)], order='id')
        return employees.filtered(lambda e: e.company_id == company)[:1] or employees[:1]

    @api.model
    def _windows(self, calendar, start, end):
        return calendar_spec.series_windows(calendar._work_series(), start, end) if calendar and start < end else []

    @api.model
    def _seconds(self, calendar, start, end):
        return intervals.seconds(self._windows(calendar, start, end))

    @api.model
    def _add(self, calendar, start, amount):
        return calendar_spec.add_seconds(calendar._work_series(), start, amount) if calendar else None
