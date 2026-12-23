"""EmployeeCapacityService: jam kapasitas karyawan, terpisah dari jam SLA."""
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, pi_timezone
from odoo.exceptions import AccessError, UserError, ValidationError

from ..lib import intervals, scoring


class WorkEntryType(models.Model):
    _inherit = 'hr.work.entry.type'

    reduces_capacity = fields.Boolean('Mengurangi Kapasitas', compute='_compute_reduces_capacity', store=True, readonly=False,
                                      help='Nyalakan untuk tugas luar atau pelatihan: tetap dihitung bekerja, tetapi tidak tersedia untuk pekerjaan harian.')

    @api.depends('count_as')
    def _compute_reduces_capacity(self):
        for rec in self:
            rec.reduces_capacity = rec.count_as == 'absence' or rec.reduces_capacity


class WorkCapacity(models.Model):
    _name = 'clickerp.work.capacity'
    _description = 'Kapasitas Kerja'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char(compute='_compute_name')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', index='btree_not_null', tracking=True, help='Kosongkan untuk mengatur satu departemen sekaligus.')
    department_id = fields.Many2one('hr.department', 'Departemen', index='btree_not_null', tracking=True, help='Dipakai untuk anggota yang tidak punya pengaturan sendiri.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    allocation_percent = fields.Float('Alokasi (%)', default=100, tracking=True, help='Bagian jam kerja untuk pekerjaan yang diukur. Contoh: 50 untuk paruh waktu di dua tim.')
    overhead_percent = fields.Float('Di Luar Operasional (%)', default=10, tracking=True, help='Rapat, administrasi, dan pelatihan rutin. Dikurangkan dari alokasi.')
    date_from = fields.Date('Mulai', required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date('Sampai', tracking=True, help='Kosong = seterusnya.')
    note = fields.Char('Alasan')

    _percent = models.Constraint('CHECK(allocation_percent >= 0 AND allocation_percent <= 100 AND overhead_percent >= 0 AND overhead_percent <= 100)', 'Persen harus 0 sampai 100.')
    _dates = models.Constraint('CHECK(date_to IS NULL OR date_to >= date_from)', 'Tanggal sampai tidak boleh sebelum mulai.')

    @api.depends('employee_id', 'department_id')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.employee_id.name or rec.department_id.name or self.env._('Semua karyawan')

    @api.constrains('employee_id', 'department_id', 'date_from', 'date_to', 'company_id')
    def _check_overlap(self):
        for rec in self:
            if rec.employee_id and rec.department_id:
                raise ValidationError(self.env._('Pilih karyawan atau departemen, jangan keduanya.'))
            domain = [('id', '!=', rec.id), ('company_id', '=', rec.company_id.id), ('employee_id', '=', rec.employee_id.id), ('department_id', '=', rec.department_id.id),
                      '|', ('date_to', '=', False), ('date_to', '>=', rec.date_from)]
            if rec.date_to:
                domain.append(('date_from', '<=', rec.date_to))
            if self.sudo().search_count(domain, limit=1):
                raise ValidationError(self.env._('Sudah ada kapasitas untuk %s pada tanggal itu. Isi "Sampai" pada pengaturan lama lebih dulu.', rec.name))


class WorkCapacityService(models.AbstractModel):
    _name = 'clickerp.work.capacity.service'
    _description = 'Layanan Kapasitas'

    @api.model
    def _setting(self, employee, day):
        Capacity = self.env['clickerp.work.capacity'].sudo()
        dates = [('company_id', '=', employee.company_id.id), ('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)]
        found = Capacity.search([*dates, ('employee_id', '=', employee.id)], limit=1)
        node = employee.department_id
        while node and not found:
            found = Capacity.search([*dates, ('employee_id', '=', False), ('department_id', '=', node.id)], limit=1)
            node = node.parent_id
        return found or Capacity.search([*dates, ('employee_id', '=', False), ('department_id', '=', False)], limit=1)

    @api.model
    def _absences(self, employee, start, end):
        leaves = self.env['resource.calendar.leaves'].sudo().search([('resource_id', '=', employee.resource_id.id), ('date_from', '<', end), ('date_to', '>', start)])
        away = leaves.filtered(lambda l: l.count_as == 'absence' or l.work_entry_type_id.reduces_capacity)
        return intervals.merge([(l.date_from, l.date_to) for l in away])

    @api.model
    def _available(self, employee, start, end):
        """→ (detik tersedia, bukti). Detik per hari = (jadwal − ketidakhadiran) × alokasi × (1 − di luar operasional)."""
        employee, hours = employee.sudo(), self.env['clickerp.work.hours']
        tz = ZoneInfo(str(pi_timezone(self.env, employee.company_id)))
        evidence = {'scheduled': 0, 'absent': 0, 'available': 0, 'calendars': [], 'settings': []}
        if start >= end:
            return 0, evidence
        first, last = (d.replace(tzinfo=UTC).astimezone(tz).date() for d in (start, end))
        fallback = employee.resource_calendar_id or employee.company_id.resource_calendar_id
        periods = employee._get_calendar_periods(first, last, check_contract=False).get(employee) or [(first, last, fallback)]
        absent = self._absences(employee, start, end)
        total = 0.0
        cuts = sorted({first, *self._setting_dates(employee, first, last)})
        for index, cut in enumerate(cuts):
            stop = cuts[index + 1] if index + 1 < len(cuts) else last + timedelta(days=1)
            setting = self._setting(employee, cut)
            share = (setting.allocation_percent / 100 * (1 - setting.overhead_percent / 100)) if setting else 1.0
            for period_from, period_to, calendar in periods:
                a = max(start, self._midnight(max(cut, self._day(period_from)), tz))
                b = min(end, self._midnight(min(stop, self._day(period_to) + timedelta(days=1)), tz))
                planned = hours._windows(calendar or fallback, a, b)
                present = intervals.subtract(planned, absent)
                evidence['scheduled'] += intervals.seconds(planned)
                evidence['absent'] += intervals.seconds(planned) - intervals.seconds(present)
                total += intervals.seconds(present) * share
                if (calendar or fallback).id not in evidence['calendars']:
                    evidence['calendars'].append((calendar or fallback).id)
            evidence['settings'].append({'from': cut.isoformat(), 'share': round(share, 4), 'id': setting.id})
        evidence['available'] = round(total)
        return round(total), evidence

    @api.model
    def _setting_dates(self, employee, first, last):
        rows = self.env['clickerp.work.capacity'].sudo().search([('company_id', '=', employee.company_id.id), '|', ('employee_id', '=', employee.id), ('employee_id', '=', False)])
        days = {r.date_from for r in rows} | {r.date_to + timedelta(days=1) for r in rows if r.date_to}
        return [d for d in days if first < d <= last]

    @staticmethod
    def _day(value):
        return value.date() if isinstance(value, datetime) else value

    @staticmethod
    def _midnight(day, tz):
        return datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC).replace(tzinfo=None)

    @api.model
    def _absent(self, user, company):
        employee = self.env['clickerp.work.hours']._employee(user, company)
        now = self.env['clickerp.work.hours']._now()
        return bool(employee and self._absences(employee, now, now + timedelta(seconds=1)))

    @api.model
    def _load(self, user, company):
        """Beban = usaha berbobot pekerjaan yang sedang dikerjakan. Yang menunggu pihak lain dihitung terpisah."""
        instances = self.env['clickerp.sla.instance'].sudo().search([('credited_user_id', '=', user.id), ('company_id', '=', company.id), ('is_open', '=', True), ('eligible', '=', True)])
        active = instances.filtered(lambda i: i.phase == 'active')
        return {'load': sum(active.mapped('effort_seconds')), 'active': len(active), 'waiting': len(instances - active), 'overdue': len(instances.filtered('breached')), 'ids': active.ids}

    @api.model
    def _pressure(self, employee, now=None):
        """WPI satu karyawan untuk cakrawala ke depan."""
        now = now or self.env['clickerp.work.hours']._now()
        version = self.env['clickerp.kpi.profile']._version_for(employee, now.date())
        days = version.horizon_days or 7
        capacity, evidence = self._available(employee, now, now + timedelta(days=days))
        load = self._load(employee.user_id, employee.company_id)
        wpi, status = scoring.pressure(load['load'], capacity)
        limit = version.overload_threshold or 1.25
        return {**load, 'capacity': capacity, 'wpi': wpi, 'wpi_status': status, 'horizon_days': days, 'evidence': evidence,
                'overloaded': status == 'no_capacity' or (wpi or 0) > limit, 'limit': limit}

    @api.model
    def _candidates(self, instance):
        """Rekan sedepartemen yang hadir dan bebannya masih di bawah kapasitas, dari yang paling longgar. Hanya saran."""
        instance = instance.sudo()
        department = instance.department_id
        if not department:
            return []
        out = []
        for employee in self.env['hr.employee'].sudo().search([('department_id', '=', department.id), ('company_id', '=', instance.company_id.id), ('user_id', '!=', False)]):
            if employee.user_id == instance.credited_user_id or not employee.user_id.active or self._absent(employee.user_id, instance.company_id):
                continue
            data = self._pressure(employee)
            if data['wpi'] is not None and data['wpi'] < 1:
                out.append({'user_id': employee.user_id.id, 'name': employee.name, 'wpi': data['wpi']})
        return sorted(out, key=lambda o: (o['wpi'], o['name']))


class WorkloadSnapshot(models.Model):
    _name = 'clickerp.workload.snapshot'
    _description = 'Rekaman Beban Harian'
    _order = 'date desc, id desc'
    _rec_name = 'employee_id'

    date = fields.Date('Tanggal', required=True, readonly=True, index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, readonly=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', 'Pengguna', readonly=True, index=True)
    department_id = fields.Many2one('hr.department', 'Departemen', readonly=True, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    load_seconds = fields.Integer('Beban (detik)', readonly=True)
    capacity_seconds = fields.Integer('Kapasitas (detik)', readonly=True)
    wpi = fields.Float('Indeks Beban', readonly=True, aggregator='avg')
    wpi_status = fields.Selection([('ok', 'Tersedia'), ('idle', 'Tanpa Beban dan Kapasitas'), ('no_capacity', 'Kapasitas Nol')], 'Keadaan', readonly=True)
    overloaded = fields.Boolean('Beban Berlebih', readonly=True)
    active_count = fields.Integer('Dikerjakan', readonly=True)
    waiting_count = fields.Integer('Menunggu', readonly=True)
    overdue_count = fields.Integer('Lewat Target', readonly=True)

    _day = models.Constraint('unique(date, employee_id)', 'Beban karyawan ini sudah direkam pada tanggal itu.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Rekaman beban hanya dibuat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Rekaman beban tidak dapat diubah.'))
        return super().write(vals)

    @api.model
    def _cron_capture(self):
        now = self.env['clickerp.work.hours']._now()
        Snapshot = internal(self.sudo())
        for employee in self.env['hr.employee'].sudo().search([('user_id', '!=', False)]):
            today = now.replace(tzinfo=UTC).astimezone(ZoneInfo(str(pi_timezone(self.env, employee.company_id)))).date()
            data = self.env['clickerp.work.capacity.service']._pressure(employee, now)
            vals = {'user_id': employee.user_id.id, 'department_id': employee.department_id.id, 'company_id': employee.company_id.id, 'load_seconds': data['load'], 'capacity_seconds': data['capacity'],
                    'wpi': data['wpi'] or 0, 'wpi_status': data['wpi_status'], 'overloaded': data['overloaded'], 'active_count': data['active'], 'waiting_count': data['waiting'], 'overdue_count': data['overdue']}
            existing = Snapshot.search([('date', '=', today), ('employee_id', '=', employee.id)])
            existing.write(vals) if existing else Snapshot.create({'date': today, 'employee_id': employee.id, **vals})


class WorkReassign(models.TransientModel):
    _name = 'clickerp.work.reassign'
    _description = 'Alihkan atau Delegasikan Pekerjaan'

    instance_id = fields.Many2one('clickerp.sla.instance', 'Pekerjaan', required=True, readonly=True, ondelete='cascade')
    mode = fields.Selection([('delegate', 'Delegasikan: penanggung jawab tetap'), ('reassign', 'Alihkan: penanggung jawab berganti'), ('assist', 'Tambah pembantu')], 'Cara', default='delegate', required=True)
    user_id = fields.Many2one('res.users', 'Kepada', required=True, domain=[('share', '=', False)])
    reason = fields.Char('Alasan', required=True)
    suggestion = fields.Char('Rekan yang Longgar', compute='_compute_suggestion')

    @api.depends('instance_id')
    def _compute_suggestion(self):
        for rec in self:
            options = self.env['clickerp.work.capacity.service']._candidates(rec.instance_id)[:3] if rec.instance_id.can_manage else []
            rec.suggestion = ', '.join(f'{o["name"]} (beban {o["wpi"]:.0%})' for o in options) or self.env._('Tidak ada saran.')

    def action_apply(self):
        self.ensure_one()
        instance = self.instance_id
        instance.check_access('read')
        if not instance.can_manage:
            raise AccessError(self.env._('Hanya atasan pelaksana atau pengelola kapasitas yang dapat mengalihkan pekerjaan ini.'))
        if instance.process_code == 'approval' and self.mode != 'assist':
            raise UserError(self.env._('Persetujuan didelegasikan dari permintaannya: buka dokumennya lalu klik "Delegasikan".'))
        lifecycle, now = self.env['clickerp.sla.lifecycle'], self.env['clickerp.work.hours']._now()
        key = f'wizard:{self.id}'
        if self.mode == 'reassign':
            record = self.env[instance.res_model].browse(instance.res_id).exists()
            field = getattr(record, '_work_owner_field', None)
            if not record or not field:
                raise UserError(self.env._('Dokumen ini tidak punya penanggung jawab yang bisa diganti. Pilih "Delegasikan".'))
            record.write({field: self.user_id.id})   # hak pengguna sendiri; pencatatannya lewat peristiwa dokumen
            lifecycle._log(internal(instance.sudo()), 'evidence', now, key, self.env.uid, self.reason)
        elif self.mode == 'delegate':
            lifecycle.delegate(internal(instance.sudo()), self.user_id.id, now, key, self.env.uid, self.reason)
        elif lifecycle._log(internal(instance.sudo()), 'assist', now, key, self.env.uid, self.reason, {'user': self.user_id.id}):
            internal(instance.sudo()).write({'assistant_ids': [(4, self.user_id.id)]})
        return {'type': 'ir.actions.act_window_close'}
