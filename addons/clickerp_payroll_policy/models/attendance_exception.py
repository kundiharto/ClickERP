from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date

from ..lib import hours as H
from .attendance_reader import AttendanceReader

DECISIONS = [('pending', 'Belum Diputuskan'), ('deduct', 'Dipotong'), ('noted', 'Dicatat Saja'), ('duty', 'Dinas Luar'), ('forgot', 'Lupa Absen'),
             ('excused', 'Tidak Dipotong')]


class HrAttendanceException(models.Model):
    """Hari yang terlambat atau tanpa absensi. Barisnya dibuat dan dihapus sendiri mengikuti absensi; yang diisi orang hanya keputusannya."""
    _name = 'hr.attendance.exception'
    _description = 'Terlambat dan Tidak Hadir'
    _inherit = ['mail.thread']
    _order = 'date desc, employee_id'

    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, index=True, ondelete='cascade', readonly=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, readonly=True, index=True)
    department_id = fields.Many2one('hr.department', string='Departemen', related='employee_id.department_id')
    date = fields.Date('Tanggal', required=True, index=True, readonly=True)
    kind = fields.Selection([('absent', 'Tidak Hadir'), ('late', 'Terlambat')], string='Kejadian', required=True, readonly=True)
    arrival = fields.Char('Absen Masuk', readonly=True)
    minutes = fields.Integer('Menit Terlambat', readonly=True, help='Menit yang dihitung menurut Kebijakan Penggajian, sesudah toleransi.')
    day_part = fields.Float('Bagian Hari', readonly=True, default=1.0, help='Kurang dari 1 bila sebagian hari itu cuti.')
    decision = fields.Selection(DECISIONS, string='Keputusan', required=True, default='pending', tracking=True, index=True, readonly=True)
    decided_by_id = fields.Many2one('res.users', string='Diputuskan Oleh', readonly=True)
    note = fields.Char('Keterangan', tracking=True)

    _unique_day = models.Constraint('unique(employee_id, date, kind)', 'Kejadian ini sudah tercatat.')

    @api.depends('employee_id', 'date', 'kind')
    def _compute_display_name(self):
        kinds = dict(self._fields['kind']._description_selection(self.env))
        for row in self:
            row.display_name = f'{row.employee_id.name or ""}, {kinds.get(row.kind, "")} {format_date(self.env, row.date) if row.date else ""}'.strip()

    # ------------------------------------------------------------------ keputusan
    def _decide(self, decision):
        rows = self.filtered(lambda r: r.decision != decision or not r.decided_by_id)
        only_absent = rows.filtered(lambda r: r.kind == 'late') if decision in ('duty', 'forgot') else rows.browse()
        if only_absent:
            raise UserError(self.env._('Pilihan ini hanya untuk yang tidak hadir. Untuk yang terlambat, pilih “Dipotong” atau “Tidak Dipotong”.'))
        rows.write({'decision': decision, 'decided_by_id': self.env.uid})
        rows._recompute_drafts()
        return True

    def action_deduct(self):
        return self._decide('deduct')

    def action_duty(self):
        return self._decide('duty')

    def action_forgot(self):
        return self._decide('forgot')

    def action_excuse(self):
        return self._decide('excused')

    def _recompute_drafts(self):
        """Slip yang masih draf langsung mengikuti keputusan ini."""
        slips = self.env['hr.payslip']
        for row in self:
            slips |= self.env['hr.payslip.policy.day'].search([
                ('employee_id', '=', row.employee_id.id), ('date', '=', row.date), ('payslip_id.state', '=', 'draft')]).payslip_id
        slips.filtered(lambda s: s.state == 'draft').action_compute_sheet()

    # ------------------------------------------------------------------ mengikuti absensi
    @api.model
    def _default_decision(self, day, never_present):
        if day.late:
            return 'deduct' if day.policy.late_mode in ('minute', 'fixed', 'tiers', 'allowance') else 'noted'
        # Tanpa satu absensi pun, lebih mungkin mesinnya atau pendaftarannya yang bermasalah daripada orangnya tidak masuk sebulan.
        return 'deduct' if day.policy.absence_mode == 'auto' and not never_present else 'pending'

    @api.model
    def _sync(self, employee, company, days, first, last):
        """Samakan catatan dengan absensi pada rentang ini, lalu kembalikan {(tanggal, kejadian): catatan}. Keputusan orang tidak ditimpa."""
        Row = self.sudo()
        existing = {(r.date, r.kind): r for r in Row.search([('employee_id', '=', employee.id), ('date', '>=', first), ('date', '<=', last)])}
        never_present = not any(day.present for day in days.values())
        result, new = {}, []
        for date, day in days.items():
            if not first <= date <= last or not (day.late or day.absent):
                continue
            kind = 'late' if day.late else 'absent'
            vals = {'minutes': day.late, 'arrival': H.clock(day.arrival.hour + day.arrival.minute / 60.0) if day.arrival else False, 'day_part': day.absent or 1.0}
            row = existing.pop((date, kind), None)
            if row is None:
                new.append(dict(vals, employee_id=employee.id, company_id=company.id, date=date, kind=kind, decision=self._default_decision(day, never_present)))
                continue
            if not row.decided_by_id:
                vals['decision'] = self._default_decision(day, never_present)
            changed = {k: v for k, v in vals.items() if (abs(row[k] - v) > 1e-6 if isinstance(v, float) else row[k] != v)}
            if changed:
                row.with_context(tracking_disable=True).write(changed)
            result[date, kind] = row
        for row in Row.with_context(tracking_disable=True, mail_create_nolog=True).create(new):
            result[row.date, row.kind] = row
        stale = [r.id for r in existing.values() if r.date in days]
        Row.browse(stale).unlink()
        return result

    @api.model
    def _cron_sync(self):
        """Tiap pagi: catat yang terlambat dan tidak hadir sampai kemarin, supaya HR memutuskannya selagi masih ingat."""
        today = fields.Date.context_today(self)
        last, first = today - timedelta(days=1), today.replace(day=1) - relativedelta(months=1)
        for company in self.env['hr.payroll.policy'].sudo().search([('state', '=', 'active')]).company_id:
            policies, cache = self.env['hr.payroll.policy']._for_company(company), {}
            begin = max(first, min(policies.mapped('date_from')))
            if begin > last:
                continue
            Employee = self.env['hr.employee'].sudo().with_company(company)
            for employee in Employee.search([('company_id', '=', company.id)]):
                if not employee._get_versions_with_contract_overlap_with_period(begin, last):
                    continue
                counted = self.env['hr.payslip.policy.day']._counted_dates(employee, begin, last)
                days = AttendanceReader(company, employee, policies, cache).read(begin, last)
                self._sync(employee, company, {d: day for d, day in days.items() if d not in counted}, begin, last)
