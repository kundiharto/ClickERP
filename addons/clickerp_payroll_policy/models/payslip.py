from collections import defaultdict
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from ..lib import hours as H
from .attendance_reader import AttendanceReader
from .policy import DAY_KINDS

# Aturan gaji yang menerima hasil kebijakan, dikenali dari kodenya supaya struktur gaji buatan sendiri juga bisa memakainya.
RULE_CODES = {'overtime': 'LEMBUR', 'daily': 'UANG_HARIAN', 'late': 'POT_TERLAMBAT', 'absence': 'POT_TIDAK_HADIR'}
LOOKBACK_DAYS = 92      # lembur yang disetujui terlambat masih ikut slip berikutnya selama ini


class HrPayslipPolicyDay(models.Model):
    _name = 'hr.payslip.policy.day'
    _description = 'Rincian Kehadiran Slip Gaji'
    _order = 'payslip_id, date'

    payslip_id = fields.Many2one('hr.payslip', string='Slip Gaji', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(related='payslip_id.employee_id', store=True, index=True)
    company_id = fields.Many2one(related='payslip_id.company_id', store=True)
    currency_id = fields.Many2one(related='payslip_id.currency_id')
    policy_id = fields.Many2one('hr.payroll.policy', string='Kebijakan', ondelete='set null')
    date = fields.Date('Tanggal', required=True, index=True)
    day_kind = fields.Selection(DAY_KINDS, string='Hari')
    late_claim = fields.Boolean('Susulan', help='Lembur dari periode sebelumnya yang baru disetujui.')
    arrival = fields.Char('Masuk')
    attended_hours = fields.Float('Jam Hadir')
    overtime_hours = fields.Float('Jam Lembur')
    overtime_weighted = fields.Float('Setelah Pengali', help='Jam lembur setelah dikali tarifnya.')
    overtime_amount = fields.Monetary('Upah Lembur')
    late_minutes = fields.Integer('Menit Terlambat')
    late_amount = fields.Monetary('Potongan Terlambat')
    absence_days = fields.Float('Tidak Hadir')
    absence_amount = fields.Monetary('Potongan Tidak Hadir')
    allowance_amount = fields.Monetary('Uang Harian')
    note = fields.Char('Keterangan')
    overtime_request_ids = fields.Many2many('hr.overtime.request', 'hr_payslip_policy_day_overtime_rel', 'day_id', 'request_id', string='Pengajuan Lembur')

    @api.model
    def _counted(self, employee, first, last, excluding=None):
        """Hari yang sudah dibayar lewat slip lain yang masih berlaku."""
        rows = self.sudo().search([('employee_id', '=', employee.id), ('date', '>=', first), ('date', '<=', last), ('payslip_id.state', 'in', ('validated', 'paid')),
                                   ('payslip_id', '!=', excluding.id if excluding else False)])
        live = rows.payslip_id._live()
        return rows.filtered(lambda r: r.payslip_id in live)

    @api.model
    def _counted_dates(self, employee, first, last):
        return set(self._counted(employee, first, last).filtered(lambda r: not r.late_claim).mapped('date'))


class HrPayslipInput(models.Model):
    _inherit = 'hr.payslip.input'

    from_policy = fields.Boolean('Dari Kebijakan', readonly=True, help='Dihitung dari Kebijakan Penggajian; diperbarui setiap kali slip dihitung.')


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    policy_id = fields.Many2one('hr.payroll.policy', string='Kebijakan Penggajian', readonly=True, copy=False)
    policy_day_ids = fields.One2many('hr.payslip.policy.day', 'payslip_id', string='Rincian Kehadiran', readonly=True, copy=False)
    policy_note = fields.Text('Kehadiran dan Lembur', readonly=True, copy=False)
    policy_warning = fields.Text(readonly=True, copy=False)
    policy_until = fields.Date('Absensi Dihitung Sampai', readonly=True, copy=False, help='Hari sesudahnya ikut slip berikutnya.')
    policy_stale = fields.Char('Perlu Dihitung Ulang', readonly=True, copy=False)

    @api.depends('policy_warning', 'policy_stale')
    def _compute_warning_text(self):
        super()._compute_warning_text()
        for slip in self.filtered(lambda s: s.state == 'draft'):
            stale = slip.policy_stale and self.env._('%s Klik “Hitung” supaya ikut.', slip.policy_stale)
            slip.warning_text = '\n'.join(filter(None, [slip.warning_text, stale, slip.policy_warning])) or False

    def _live(self):
        """Slip yang nilainya masih berlaku: sudah divalidasi, bukan pembalik, dan belum dibalik."""
        slips = self.sudo().filtered(lambda s: s.state in ('validated', 'paid') and not s.refund_of_id)
        reversed_ids = self.sudo().search([('refund_of_id', 'in', slips.ids), ('state', '!=', 'cancel')]).refund_of_id
        return slips - reversed_ids

    def _apply_extra_inputs(self):
        super()._apply_extra_inputs()
        old = self.input_line_ids.filtered('from_policy')
        self.write({
            'input_line_ids': [Command.delete(i.id) for i in old], 'policy_day_ids': [Command.clear()],
            'policy_id': False, 'policy_note': False, 'policy_warning': False, 'policy_stale': False, 'policy_until': False})
        if not self.struct_id.use_worked_day_lines or self.refund_of_id:
            return
        policies = self.env['hr.payroll.policy']._for_company(self.company_id)
        main = policies._pick(self.version_id.sudo(), self.date_to) if policies else policies
        if main:
            self.write(PolicyCalculation(self, policies, main).run())


class PolicyCalculation:
    """Hitungan satu slip: baca harinya, lalu ubah menjadi lembur, uang harian, dan potongan."""

    def __init__(self, slip, policies, main):
        self.slip, self.policies, self.main = slip, policies, main
        self.env, self.company, self.employee = slip.env, slip.company_id, slip.employee_id.sudo()
        self.currency = slip.currency_id
        self.reader = AttendanceReader(self.company, self.employee, policies)
        self.hourly_paid = slip.struct_id.sudo().type_id.wage_type == 'hourly'
        self.own_inputs = defaultdict(float)
        for line in slip.input_line_ids.filtered(lambda i: not i.from_policy):
            self.own_inputs[line.salary_rule_id.code] += line.amount
        self.warnings = []
        self.trial = bool(self.env.context.get('clickerp_policy_ignore_counted'))

    # ---- dasar upah
    def _extra(self, rules):
        return sum(self.own_inputs[code] for code in set(rules.mapped('code')))

    def base(self, day):
        """Gaji pokok dan tunjangan tetap sebulan yang berlaku pada hari itu."""
        wage = self.slip._hourly_wage(day.version) * day.policy.hourly_divisor if self.hourly_paid else day.version._get_contract_wage() or 0.0
        return wage + self._extra(day.policy.base_rule_ids)

    def overtime_base(self, day, allowance_total):
        base, policy = self.base(day), day.policy
        if policy.overtime_min_base:
            base = max(base, 0.75 * (base + self._extra(policy.variable_rule_ids - policy.base_rule_ids) + allowance_total))
        return base

    def absence_amount(self, day):
        if self.hourly_paid and not day.policy.absence_divisor:
            return self.slip._hourly_wage(day.version) * day.scheduled * day.absent
        divisor = day.policy.absence_divisor or self.reader.workdays(day.calendar, self.slip.date_from, self.slip.date_to)
        return self.base(day) / divisor * day.absent if divisor else 0.0

    # ---- periode
    def _period(self):
        first, last = self.main._attendance_period(self.slip.date_from, self.slip.date_to)
        end = self.slip.version_id.sudo().contract_date_end
        if end and self.slip.date_from <= end <= self.slip.date_to:     # slip terakhir: tidak ada slip berikutnya untuk sisa harinya
            last = max(last, end)
        if not self.trial:
            # Lanjutkan dari hari terakhir slip sebelumnya, supaya tidak ada hari yang terlewat atau dihitung dua kali
            # walau gajinya dibuat sebelum akhir bulan atau tanggal tutupnya diganti.
            previous = self.slip.sudo().search([
                ('employee_id', '=', self.employee.id), ('state', 'in', ('validated', 'paid')), ('policy_until', '!=', False),
                ('date_to', '<', self.slip.date_from)], order='date_to desc, id desc', limit=5)._live()[:1]
            if previous:
                first = max(previous.policy_until + timedelta(days=1), first - timedelta(days=LOOKBACK_DAYS))
        return first, last

    def _overtime_requests(self, first, last):
        requests = self.env['hr.overtime.request'].sudo().search([
            ('employee_id', '=', self.employee.id), ('state', 'in', ('submitted', 'approved')), ('date', '>=', first - timedelta(days=LOOKBACK_DAYS)), ('date', '<=', last)])
        waiting = requests.filtered(lambda r: r.state == 'submitted')
        if waiting and self.main.overtime_mode == 'approved':
            self.warnings.append(self.env._('%s pengajuan lembur masih menunggu persetujuan, jadi belum dihitung.', len(waiting)))
        return requests - waiting

    def run(self):
        _, slip = self.env._, self.slip
        first, last = self._period()
        yesterday = fields.Date.context_today(slip) - timedelta(days=1)
        until = min(last, yesterday)
        Row = self.env['hr.payslip.policy.day']
        counted = Row if self.trial else Row._counted(self.employee, first - timedelta(days=LOOKBACK_DAYS), last, excluding=slip)
        done = set(counted.filtered(lambda r: not r.late_claim).mapped('date'))
        requests = self._overtime_requests(first, last) - counted.overtime_request_ids
        by_date = requests.grouped('date')
        extra = [d for d in by_date if d <= yesterday and (d < first or d in done)]
        days = self.reader.read(first, until, extra) if until >= first or extra else {}
        regular = {d: day for d, day in days.items() if first <= d <= until and d not in done}
        exceptions = self.env['hr.attendance.exception']._sync(self.employee, self.company, regular, first, until) if regular else {}
        self._check_attendance(regular, exceptions)
        for row in self.env['hr.attendance.exception'].sudo().search([('employee_id', '=', self.employee.id), ('date', 'in', extra)]) if extra else ():
            exceptions.setdefault((row.date, row.kind), row)

        rows = {d: self._attendance_row(day, exceptions) for d, day in regular.items()}
        allowance_total, allowances = self._allowances(regular, exceptions, rows)
        self._overtime({d: days[d] for d in sorted(days)}, regular, by_date, exceptions, rows, allowance_total)
        return self._values(rows, allowances, first, last, until)

    def _check_attendance(self, days, exceptions):
        _ = self.env._
        checked = [day for day in days.values() if day.kind == 'workday' and not day.exempt and day.expected]
        if checked and not any(day.present for day in days.values()):
            self.warnings.append(_('Tidak ada satu pun absensi pada periode ini. Periksa mesin absensinya, atau masukkan karyawan ini ke yang tidak wajib absen.'))
        pending = sorted(row.date for row in exceptions.values() if row.decision == 'pending')
        if pending:
            names = ', '.join(format_date(self.env, d, date_format='d MMM') for d in pending[:5])
            more = _(' dan %s hari lain', len(pending) - 5) if len(pending) > 5 else ''
            self.warnings.append(_('%(count)s hari tidak hadir belum diputuskan (%(days)s%(more)s), jadi belum dipotong. Putuskan di Payroll ▸ Kehadiran ▸ Terlambat dan Tidak Hadir.',
                                   count=len(pending), days=names, more=more))
        unclosed = sorted(d for d, day in days.items() if day.open)
        if unclosed:
            self.warnings.append(_('Lupa absen pulang pada %s. Lembur di hari itu tidak bisa dicocokkan sampai absensinya dilengkapi.',
                                   ', '.join(format_date(self.env, d, date_format='d MMM') for d in unclosed[:5])))

    def _attendance_row(self, day, exceptions):
        row = {'date': day.date, 'day_kind': day.kind, 'policy_id': day.policy.id, 'attended_hours': day.hours,
               'arrival': H.clock(day.arrival.hour + day.arrival.minute / 60.0) if day.arrival else False,
               'late_minutes': day.late, 'late_amount': 0.0, 'absence_days': 0.0, 'absence_amount': 0.0, 'allowance_amount': 0.0,
               'overtime_hours': 0.0, 'overtime_weighted': 0.0, 'overtime_amount': 0.0, 'note': False}
        labels = dict(self.env['hr.attendance.exception']._fields['decision']._description_selection(self.env))
        late, absent = exceptions.get((day.date, 'late')), exceptions.get((day.date, 'absent'))
        if late and late.decision == 'deduct':
            row['late_amount'] = self.currency.round(day.policy._late_amount(day.late, self.base(day) / day.policy.hourly_divisor))
        if late and late.decision == 'excused':
            row['note'] = labels['excused']
        if absent:
            row['absence_days'], row['note'] = day.absent, labels[absent.decision]
            if absent.decision == 'deduct':
                row['absence_amount'] = self.currency.round(self.absence_amount(day))
        elif day.on_leave and not day.present:
            row['note'] = self.env._('Cuti')
        return row

    # ---- uang harian
    def _vouched(self, day, exceptions):
        """Dianggap hadir walau tidak ada absensinya."""
        absent = exceptions.get((day.date, 'absent'))
        return bool(absent and absent.decision in ('duty', 'forgot')) or (day.exempt and day.kind == 'workday' and day.expected > 0)

    def _allowances(self, days, exceptions, rows):
        """(jumlah semuanya, {nama: [hari, nilai]})"""
        totals = {}
        for date, day in days.items():
            late = exceptions.get((date, 'late'))
            penalized = bool(late and late.decision == 'deduct')
            if penalized and day.policy.late_mode == 'allowance':
                continue
            for allowance in day.policy.allowance_ids:
                vouched = self._vouched(day, exceptions)
                if not (day.present or vouched) or (day.kind != 'workday' and not (allowance.on_rest_days and day.present)):
                    continue
                if allowance.min_hours and not vouched and not day.open and day.hours + 1e-6 < allowance.min_hours:
                    continue
                if allowance.skip_when_late and late and late.decision != 'excused':
                    continue
                amount = allowance._amount_for(self.employee)
                rows[date]['allowance_amount'] += amount
                total = totals.setdefault(allowance.name, [0, 0.0])
                total[0] += 1
                total[1] += amount
        return sum(amount for count, amount in totals.values()), totals

    # ---- lembur
    def _overtime(self, days, regular, by_date, exceptions, rows, allowance_total):
        _ = self.env._
        weeks, over_day, over_week = defaultdict(float), [], set()
        for date, day in days.items():
            policy, requests = day.policy, by_date.get(date) or self.env['hr.overtime.request']
            if not policy._has_overtime(day.version) or policy.overtime_mode == 'manual':
                continue
            note = False
            if policy.overtime_mode == 'approved':
                if not requests:
                    continue
                approved, hours = self.reader.overtime_from_requests(day, requests, self._vouched(day, exceptions) or day.exempt)
                if hours + 1 / 60 < approved:
                    note = _('Disetujui %(a)s jam, tercatat di absensi %(b)s jam', a=self._number(approved), b=self._number(hours))
            elif date in regular:
                hours = self.reader.overtime_from_attendance(day)
            else:
                continue
            hours = policy._net_overtime(hours)
            if day.kind == 'workday':
                week, cap = date - timedelta(days=date.weekday()), policy.overtime_limit_action == 'cap'
                if policy.overtime_max_day and hours > policy.overtime_max_day + 1e-6:
                    over_day.append(date)
                    hours = policy.overtime_max_day if cap else hours
                if policy.overtime_max_week and weeks[week] + hours > policy.overtime_max_week + 1e-6:
                    over_week.add(week)
                    hours = max(policy.overtime_max_week - weeks[week], 0.0) if cap else hours
                weeks[week] += hours
            if not hours and not requests:
                continue
            row = rows.get(date)
            if row is None:
                row = rows[date] = dict(self._attendance_row(day, {}), late_claim=True, late_minutes=0, note=False)
            row.update(self._overtime_values(day, hours, allowance_total))
            row['note'] = ', '.join(filter(None, [row['note'], note])) or False
            row['overtime_request_ids'] = [Command.set(requests.ids)]
        names = lambda dates: ', '.join(format_date(self.env, d, date_format='d MMM') for d in sorted(dates)[:5])
        if over_day:
            self.warnings.append(_('Lembur melewati batas jam per hari pada %s.', names(over_day)))
        if over_week:
            self.warnings.append(_('Lembur melewati batas jam per minggu pada pekan mulai %s.', names(over_week)))

    def _overtime_values(self, day, hours, allowance_total):
        policy = day.policy
        if policy.overtime_rate == 'fixed':
            rate = policy.overtime_fixed_workday if day.kind == 'workday' else policy.overtime_fixed_rest
            return {'overtime_hours': hours, 'overtime_weighted': hours, 'overtime_amount': self.currency.round(hours * rate)}
        per_week = round(day.calendar.days_per_week or 5)
        shortest = per_week >= 6 and day.kind == 'holiday' and self.reader.is_shortest_day(day.calendar, day.date)
        weighted = H.weighted_hours(hours, policy._overtime_tiers(day.kind, per_week, shortest))
        hourly = self.overtime_base(day, allowance_total) / policy.hourly_divisor
        return {'overtime_hours': hours, 'overtime_weighted': weighted, 'overtime_amount': self.currency.round(weighted * hourly)}

    # ---- hasil
    def _number(self, value):
        return formatLang(self.env, value, digits=2).rstrip('0').rstrip(',.') if value else '0'

    def _values(self, rows, allowances, first, last, until):
        _ = self.env._
        rows = [row for row in rows.values() if row['arrival'] or row['absence_days'] or row['overtime_hours'] or row['allowance_amount'] or row.get('overtime_request_ids') or row['note']]
        total = lambda key: sum(row[key] for row in rows)
        absence = min(total('absence_amount'), self.slip_base_cap(rows))
        inputs = [
            ('overtime', _('%(hours)s jam, dihitung %(weighted)s jam upah', hours=self._number(total('overtime_hours')), weighted=self._number(total('overtime_weighted'))), total('overtime_amount')),
            *(('daily', _('%(name)s, %(count)s hari', name=name, count=count), amount) for name, (count, amount) in allowances.items()),
            ('late', _('%(count)s kali, %(minutes)s menit', count=sum(1 for r in rows if r['late_amount']), minutes=sum(r['late_minutes'] for r in rows if r['late_amount'])), total('late_amount')),
            ('absence', _('%s hari', self._number(sum(r['absence_days'] for r in rows if r['absence_amount']))), absence)]
        commands = []
        for key, description, amount in inputs:
            if not amount:
                continue
            rule = self.slip.struct_id.rule_ids.filtered(lambda r: r.code == RULE_CODES[key] and r.active)[:1]
            if not rule:
                self.warnings.append(_('Struktur gaji “%(struct)s” belum punya aturan berkode %(code)s, jadi %(what)s tidak masuk slip.',
                                       struct=self.slip.struct_id.name, code=RULE_CODES[key], what=description))
                continue
            commands.append(Command.create({'salary_rule_id': rule.id, 'amount': amount, 'description': description, 'from_policy': True}))
        present = sum(1 for r in rows if r['arrival'] and not r.get('late_claim'))
        parts = [_('Absensi %(a)s sampai %(b)s: hadir %(n)s hari', a=format_date(self.env, first), b=format_date(self.env, max(until, first)), n=present)]
        if total('overtime_hours'):
            parts.append(_('lembur %s', inputs[0][1]))
        late_count = sum(1 for r in rows if r['late_minutes'])
        if late_count:
            parts.append(_('terlambat %(count)s kali (%(minutes)s menit)', count=late_count, minutes=total('late_minutes')))
        if total('absence_days'):
            parts.append(_('tanpa absensi %s hari', self._number(total('absence_days'))))
        note = ', '.join(parts) + '.'
        if until < last:
            note += ' ' + _('Hari sesudahnya belum lewat, jadi ikut slip berikutnya.')
        return {
            'policy_until': until if until >= first else first - timedelta(days=1), 'policy_id': self.main.id, 'policy_day_ids': [Command.create(row) for row in rows], 'input_line_ids': commands,
            'policy_note': note, 'policy_warning': '\n'.join(self.warnings) or False}

    def slip_base_cap(self, rows):
        """Potongan tidak hadir tidak pernah melebihi upah periode ini."""
        return sum(self.slip.worked_days_line_ids.mapped('amount')) + self._extra(self.main.base_rule_ids)
