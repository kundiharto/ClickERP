from collections import defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytz

from odoo import api, fields, models, Command
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero, format_date
from odoo.tools.misc import formatLang

from .audit import ENGINE


class _Zero(float):
    """Angka 0 yang tetap bisa diakses atributnya (total/amount/quantity/rate/days/hours)."""
    total = amount = quantity = rate = days = hours = 0.0


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, item):
        return 0.0


class _Registry(dict):
    """Kamus kode → objek; kode yang tidak ada mengembalikan objek nol (bukan error). `touched` mencatat kode yang dibaca sebuah aturan,
    supaya hasilnya bisa dijelaskan."""
    touched = None

    def _touch(self, *keys):
        if self.touched is not None:
            self.touched.update(k for k in keys if dict.__contains__(self, k))

    def __getitem__(self, key):
        self._touch(key)
        return super().__getitem__(key)

    def get(self, key, default=None):
        self._touch(key)
        return super().get(key, default)

    def values(self):
        self._touch(*self)
        return super().values()

    def __missing__(self, key):
        return _Obj(total=0.0, amount=0.0, quantity=0.0, rate=0.0, days=0.0, hours=0.0, name=key)

    def __getattr__(self, item):
        return self[item]


class _Categories(_Registry):
    def __missing__(self, key):
        return 0.0


class _PayslipProxy:
    def __init__(self, payslip):
        self._p = payslip
        self.date_from = payslip.date_from
        self.date_to = payslip.date_to
        self.id = payslip.id
        self.worked_days = {}
        self.parameters = set()     # kode parameter yang dibaca aturan yang sedang dihitung

    def rule_parameter(self, code):
        self.parameters.add(code)
        return self._p.env['hr.rule.parameter']._get_parameter_from_code(code, self._p.date_to)

    def ytd(self, code, include_current=False):
        """Jumlah nilai aturan `code` pada slip karyawan ini di tahun yang sama sebelum periode ini
        (hanya slip Divalidasi/Dibayar; slip pembalik ikut mengurangi)."""
        p = self._p
        year_start = p.date_to.replace(month=1, day=1)
        lines = p.env['hr.payslip.line'].sudo().search([
            ('employee_id', '=', p.employee_id.id), ('code', '=', code), ('state', 'in', ('validated', 'paid')),
            ('date_to', '>=', year_start), ('date_to', '<', p.date_from), ('slip_id', '!=', p.id)])
        return sum(lines.mapped('total'))

    def __getattr__(self, item):
        return getattr(self._p, item)


class _Undo(Exception):
    pass


class HrPayslip(models.Model):
    _name = 'hr.payslip'
    _description = 'Slip Gaji'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_to desc, id desc'

    name = fields.Char('Nama Slip', compute='_compute_name', store=True, readonly=False)
    number = fields.Char('Referensi', readonly=True, copy=False)
    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    department_id = fields.Many2one('hr.department', related='employee_id.department_id', store=True)
    job_id = fields.Many2one('hr.job', related='employee_id.job_id', store=True)
    date_from = fields.Date('Dari', required=True, default=lambda s: fields.Date.today().replace(day=1), tracking=True)
    date_to = fields.Date(
        'Sampai', required=True, tracking=True,
        default=lambda s: (fields.Date.today().replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1))
    state = fields.Selection(
        [('draft', 'Draf'), ('validated', 'Divalidasi'), ('paid', 'Dibayar'), ('cancel', 'Dibatalkan')],
        string='Status', default='draft', required=True, tracking=True, copy=False, index=True)
    payslip_run_id = fields.Many2one('hr.payslip.run', string='Pay Run', ondelete='cascade', copy=False,
                                     help='Kosong untuk slip gaji di luar siklus (off-cycle).')
    struct_id = fields.Many2one('hr.payroll.structure', string='Struktur Gaji', tracking=True)
    version_id = fields.Many2one('hr.version', string='Versi Kontrak', readonly=True, copy=False)
    note = fields.Text('Catatan')
    line_ids = fields.One2many('hr.payslip.line', 'slip_id', string='Perhitungan Gaji', copy=False)
    worked_days_line_ids = fields.One2many('hr.payslip.worked.days', 'payslip_id', string='Hari Kerja', copy=False)
    input_line_ids = fields.One2many('hr.payslip.input', 'payslip_id', string='Input Gaji', copy=True)
    paid_date = fields.Date('Tanggal Pembayaran', copy=False, readonly=True)
    move_id = fields.Many2one('account.move', string='Entri Jurnal', readonly=True, copy=False)
    journal_id = fields.Many2one('account.journal', string='Jurnal Gaji', compute='_compute_journal_id', store=True, readonly=False)
    date = fields.Date('Tanggal Akuntansi', help='Tanggal entri jurnal.')
    refund_of_id = fields.Many2one('hr.payslip', string='Koreksi Dari', readonly=True, copy=False)
    paid_with_id = fields.Many2one('hr.payslip', string='Dibayar Bersama', readonly=True, copy=False, index='btree_not_null',
                                   help='Slip yang jumlah bersihnya ditransfer untuk slip ini, karena keduanya bagian dari koreksi yang sama.')
    leave_modified = fields.Boolean('Perlu Dikoreksi', readonly=True, copy=False,
                                    help='Ada cuti, gaji, atau penyesuaian yang berubah setelah slip gaji ini divalidasi.')
    change_causes = fields.Json(readonly=True, copy=False)      # {sumber: kalimatnya}; satu sumber satu kalimat, yang terbaru yang dipakai
    change_note = fields.Text('Yang Berubah', compute='_compute_change_note')
    warning_text = fields.Text('Peringatan', compute='_compute_warning_text')
    basis_note = fields.Char('Dasar Hitungan', readonly=True, copy=False, help='Dicatat saat slip dihitung: gaji yang berubah di tengah periode dan karyawan yang keluar.')
    basic_wage = fields.Monetary('Gaji Pokok', compute='_compute_totals', store=True)
    gross_wage = fields.Monetary('Gaji Kotor', compute='_compute_totals', store=True)
    net_wage = fields.Monetary('Gaji Bersih', compute='_compute_totals', store=True)
    employer_cost = fields.Monetary('Biaya Perusahaan', compute='_compute_totals', store=True)
    worked_days_total = fields.Float('Hari Dibayar', compute='_compute_totals', store=True)
    worked_hours_total = fields.Float('Jam Dibayar', compute='_compute_totals', store=True)
    bank_account_id = fields.Many2one('res.partner.bank', string='Rekening Bank', compute='_compute_bank_account', store=True, readonly=False)

    # ------------------------------------------------------------------ compute
    @api.depends('employee_id', 'date_from', 'date_to', 'struct_id')
    def _compute_name(self):
        for slip in self:
            if not slip.employee_id:
                slip.name = False
                continue
            label = slip.struct_id.payslip_name or self.env._('Slip Gaji')
            slip.name = '%s - %s - %s' % (label, slip.employee_id.name, slip.date_to.strftime('%m/%Y') if slip.date_to else '')

    @api.depends('struct_id')
    def _compute_journal_id(self):
        for slip in self:
            slip.journal_id = slip.struct_id.with_company(slip.company_id).journal_id

    @api.depends('employee_id')
    def _compute_bank_account(self):
        for slip in self:
            slip.bank_account_id = slip.employee_id.sudo().primary_bank_account_id

    @api.depends('line_ids.total', 'line_ids.category_id', 'worked_days_line_ids.amount',
                 'worked_days_line_ids.is_paid', 'worked_days_line_ids.number_of_days',
                 'worked_days_line_ids.number_of_hours', 'line_ids.salary_rule_id.appears_on_employee_cost')
    def _compute_totals(self):
        for slip in self:
            by_code = {l.code: l.total for l in slip.line_ids}
            cats = defaultdict(float)
            for l in slip.line_ids:
                cats[l.category_id.code] += l.total
            slip.basic_wage = by_code.get('BASIC', 0.0)
            slip.gross_wage = by_code.get('GROSS', cats.get('GROSS', 0.0))
            slip.net_wage = by_code.get('NET', 0.0)
            slip.employer_cost = sum(l.total for l in slip.line_ids if l.salary_rule_id.appears_on_employee_cost) + slip.gross_wage
            paid = slip.worked_days_line_ids.filtered('is_paid')
            slip.worked_days_total = sum(paid.mapped('number_of_days'))
            slip.worked_hours_total = sum(paid.mapped('number_of_hours'))

    @api.depends('change_causes')
    def _compute_change_note(self):
        for slip in self:
            slip.change_note = '\n'.join((slip.change_causes or {}).values()) or False

    @api.depends('employee_id', 'date_from', 'date_to', 'state', 'leave_modified', 'change_causes', 'version_id', 'struct_id')
    def _compute_warning_text(self):
        for slip in self:
            msgs = []
            if slip.employee_id and slip.state == 'draft':
                if not slip.version_id and slip.employee_id:
                    msgs.append(self.env._('Karyawan tidak memiliki kontrak berjalan pada periode ini.'))
                if not slip.employee_id.sudo().primary_bank_account_id:
                    msgs.append(self.env._('Rekening bank karyawan belum diisi.'))
                if slip.date_from and slip.date_to and slip._twins():
                    msgs.append(self.env._('Ada slip gaji lain untuk karyawan ini pada periode yang tumpang tindih.'))
                if slip.change_causes:
                    msgs.append(self.env._('%s Klik “Hitung” supaya slip ini ikut.', slip.change_note))
            if slip.leave_modified:
                msgs.append(self.env._('Ada yang berubah setelah slip gaji ini divalidasi. Klik “Perbarui Slip Gaji”.') + '\n' + (slip.change_note or ''))
            slip.warning_text = '\n'.join(msgs) or False

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for slip in self:
            if slip.date_from > slip.date_to:
                raise ValidationError(self.env._('Tanggal mulai harus sebelum tanggal akhir.'))

    # ------------------------------------------------------------------ onchange / defaults
    @api.onchange('employee_id', 'date_from', 'date_to')
    def _onchange_employee(self):
        for slip in self:
            if not slip.employee_id or not slip.date_from or not slip.date_to:
                continue
            versions = slip._get_versions()
            slip.version_id = versions[-1:] if versions else False
            if slip.version_id:
                slip.struct_id = slip.version_id.sudo().structure_type_id.default_struct_id
            slip.input_line_ids = [Command.clear()] + [Command.create(v) for v in slip._get_input_vals()]

    # ------------------------------------------------------------------ slip lain di periode yang sama
    def _not_reversed(self):
        """Tanpa slip pembalik dan tanpa slip yang sudah dibalik: tinggal slip yang gajinya benar-benar berlaku."""
        slips = self.filtered(lambda s: not s.refund_of_id)
        return slips - self.sudo().search([('refund_of_id', 'in', slips.ids), ('state', '!=', 'cancel')]).refund_of_id.with_env(self.env)

    @api.model
    def _in_period(self, employees, date_from, date_to):
        """Slip yang berlaku milik karyawan ini dan beririsan dengan periodenya."""
        return self.search([('employee_id', 'in', employees.ids), ('state', '!=', 'cancel'), ('refund_of_id', '=', False),
                            ('date_from', '<=', date_to), ('date_to', '>=', date_from)])._not_reversed()

    def _pays_same(self, struct):
        """Slip ini membayar hal yang sama dengan struktur itu. Struktur yang tidak memakai hari kerja, misalnya khusus bonus, tidak dianggap mengulang gaji bulanan."""
        self.ensure_one()
        return not struct or self.struct_id == struct or bool(self.struct_id.use_worked_day_lines and struct.use_worked_day_lines)

    def _twins(self):
        """Slip lain yang membayar gaji yang sama. Slip tambahan yang sengaja dibuat dengan alasan tidak dihitung."""
        self.ensure_one()
        if self.refund_of_id or self.payslip_run_id.extra_reason:
            return self.browse()
        others = self._in_period(self.employee_id, self.date_from, self.date_to) - self._origin
        return others.filtered(lambda s: s._pays_same(self.struct_id) and not s.payslip_run_id.extra_reason)

    # ------------------------------------------------------------------ data berubah setelah slip dibuat
    def _note_change(self, source, text):
        """Catat yang berubah. Slip draf cukup dihitung ulang; slip yang sudah divalidasi masuk daftar yang perlu dikoreksi."""
        for slip in self.sudo():
            causes = dict(slip.change_causes or {})
            if causes.get(source) == text:
                continue
            causes[source] = text
            done = slip.state in ('validated', 'paid')
            slip.write({'change_causes': causes, 'leave_modified': done})
            if done:
                slip._message_log(body=text)

    def _forget_change(self, source):
        """Perubahannya dikembalikan seperti semula, jadi slipnya sudah benar lagi."""
        for slip in self.sudo().filtered(lambda s: source in (s.change_causes or {})):
            causes = {key: text for key, text in slip.change_causes.items() if key != source}
            slip.write({'change_causes': causes or False, 'leave_modified': bool(causes) and slip.leave_modified})

    def _wage_basis(self):
        """{slip: [[mulai, sampai, gaji], …]}: gaji yang berlaku sepanjang periode slip menurut data karyawan saat ini."""
        basis = {}
        for slip in self.sudo():
            hourly, parts = slip.struct_id.type_id.wage_type == 'hourly', []
            for version in slip._get_versions().sorted('date_start'):
                start, stop = max(version.date_start, slip.date_from), min(version.date_end or slip.date_to, slip.date_to)
                wage = slip._hourly_wage(version) if hourly else version._get_contract_wage() or 0.0
                if start > stop:
                    continue
                if parts and parts[-1][2] == wage and parts[-1][1] + timedelta(days=1) == start:
                    parts[-1][1] = stop
                else:
                    parts.append([start, stop, wage])
            basis[slip] = parts
        return basis

    def _flag_wage_change(self, before):
        """Bandingkan dengan keadaan sebelum data karyawan diubah, lalu tandai slip yang gajinya jadi berbeda."""
        for slip, parts in self._wage_basis().items():
            if parts == before.get(slip) or not slip.line_ids:
                continue
            if slip.struct_id.use_worked_day_lines:
                old, new = sum(slip.worked_days_line_ids.mapped('amount')), sum(vals['amount'] for vals in slip._compute_worked_days_vals())
            elif slip.basic_wage:
                old, new = (before.get(slip) or [[0, 0, 0.0]])[-1][2], (parts or [[0, 0, 0.0]])[-1][2]
            else:
                continue
            gap = slip.currency_id.round(new - old)
            if abs(gap) <= slip.currency_id.rounding * (len(slip.worked_days_line_ids) + 1):     # sekadar pembulatan per baris
                slip._forget_change('wage')
                continue
            money = lambda value: formatLang(self.env, value, currency_obj=slip.currency_id)
            slip._note_change('wage', self.env._('Data gaji karyawan berubah: gaji pokok periode ini sekarang %(new)s, sedangkan di slip %(old)s (selisih %(gap)s).',
                                                 new=money(new), old=money(old), gap=('+' if gap > 0 else '') + money(gap)))

    def _preview_replacement(self):
        """Gaji bersih slip pengganti bila dikoreksi sekarang. Dihitung sungguhan lalu dibatalkan, supaya pajak dan iurannya ikut benar."""
        self.ensure_one()
        result = 0.0
        try:
            with self.env.cr.savepoint():
                slip = self.with_context(tracking_disable=True, mail_create_nolog=True)
                if slip.state == 'paid':
                    slip._counted_attachments()._give_back(slip)
                engine = slip._as_engine()
                engine.copy({'refund_of_id': slip.id})
                new = engine.copy({'refund_of_id': False})
                new.action_compute_sheet()
                result = new.net_wage
                raise _Undo
        except _Undo:
            self.env.invalidate_all()
        return result

    # ------------------------------------------------------------------ data helpers
    def _as_engine(self):
        """Untuk perhitungan sistem: isi slip yang diganti tidak dicatat sebagai perubahan manual."""
        return self.with_context(payslip_engine=ENGINE)

    def _get_versions(self):
        self.ensure_one()
        return self.employee_id.sudo()._get_versions_with_contract_overlap_with_period(self.date_from, self.date_to)

    def _version_on(self, day, versions):
        found = False
        for v in versions:
            if v.date_start <= day and (not v.date_end or day <= v.date_end):
                found = v
        return found

    def _get_input_vals(self):
        """Input dari penyesuaian slip gaji (running) dan input bawaan struktur."""
        self.ensure_one()
        vals = []
        attachments = self.env['hr.salary.attachment'].sudo()._get_applicable(self.employee_id, self.date_from, self.date_to)
        for att in attachments:
            if self.struct_id and att.salary_rule_id.struct_id != self.struct_id:
                continue
            vals.append({
                'salary_rule_id': att.salary_rule_id.id, 'amount': att.remaining_amount if not att.is_recurring else att.amount,
                'description': att.description or False, 'attachment_id': att.id,
            })
        used = {v['salary_rule_id'] for v in vals}
        if self.struct_id:
            for rule in self.struct_id.rule_ids.filtered(lambda r: r.input_default and r.id not in used):
                vals.append({'salary_rule_id': rule.id, 'amount': rule.input_default_value, 'description': False})
        return vals

    def _compute_worked_days_vals(self):
        """Hitung waktu kerja per tipe waktu dari jadwal kerja, libur umum, dan cuti disetujui.
        Jamnya dikelompokkan menurut gaji yang berlaku pada hari itu, sehingga kenaikan di tengah periode dihitung sejak tanggalnya."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        versions = self._get_versions()
        if not versions:
            return []
        tz = ZoneInfo(self.company_id.tz or 'UTC')
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', '=', employee.id), ('state', '=', 'validate'),
            ('date_from', '<=', datetime.combine(self.date_to + timedelta(days=1), time.min)),
            ('date_to', '>=', datetime.combine(self.date_from - timedelta(days=1), time.min)),
        ])
        attendance = self.struct_id.type_id.default_work_entry_type_id or self.env.ref(
            'hr_work_entry.generic_work_entry_type_attendance')
        holiday_type = self.env.ref('hr_work_entry.generic_work_entry_type_public_holiday')
        hourly = self.struct_id.type_id.wage_type == 'hourly'
        wages = {v: self._hourly_wage(v) if hourly else v._get_contract_wage() or 0.0 for v in versions}
        data = defaultdict(lambda: {'days': 0.0, 'hours': 0.0, 'by_wage': defaultdict(float)})

        def add(wet, hours, total, wage):
            data[wet.id]['days'] += hours / total
            data[wet.id]['hours'] += hours
            data[wet.id]['by_wage'][wage] += hours

        period_hours = 0.0
        last_cal = versions[-1].resource_calendar_id or self.company_id.resource_calendar_id
        day = self.date_from
        while day <= self.date_to:
            v = self._version_on(day, versions)
            cal = (v.resource_calendar_id if v else False) or last_cal
            total = cal.get_work_hours_count(day, day, compute_leaves=False)
            period_hours += total
            if v and total:
                start = datetime.combine(day, time.min, tzinfo=tz).astimezone(pytz.utc).replace(tzinfo=None)
                end = start + timedelta(days=1)
                remaining = cal.get_work_hours_count(day, day, compute_leaves=True)
                holiday_hours = max(total - remaining, 0.0)
                if holiday_hours:
                    add(holiday_type, holiday_hours, total, wages[v])
                leave_hours = 0.0
                for leave in leaves.filtered(lambda l: l.date_from < end and l.date_to > start):
                    h = cal.get_work_hours_count(max(leave.date_from, start), min(leave.date_to, end), compute_leaves=True)
                    h = min(h, remaining - leave_hours)
                    if h > 0:
                        add(leave.work_entry_type_id, h, total, wages[v])
                        leave_hours += h
                worked = max(remaining - leave_hours, 0.0)
                if worked:
                    add(attendance, worked, total, wages[v])
            day += timedelta(days=1)
        res = []
        for wet_id, d in data.items():
            wet = self.env['hr.work.entry.type'].browse(wet_id)
            rate = wet.amount_rate if wet.amount_rate is not None else 1.0
            if hourly:
                amount = sum(wage * hours * rate for wage, hours in d['by_wage'].items())
            else:
                amount = sum(wage * (hours / period_hours) * rate for wage, hours in d['by_wage'].items()) if period_hours else 0.0
            res.append({
                'work_entry_type_id': wet_id, 'number_of_days': d['days'], 'number_of_hours': d['hours'],
                'amount': amount,
            })
        return res

    def _get_basis_note(self):
        """Alasan gaji pokok bulan ini berbeda dari gaji di kontrak, supaya petugas dan karyawan bisa memeriksanya."""
        self.ensure_one()
        _, notes, versions = self.env._, [], self._get_versions()
        end = versions[-1:].contract_date_end
        if end and self.date_from <= end < self.date_to:
            notes.append(_('Keluar atau kontraknya berakhir pada %s; gaji dihitung sampai hari itu.', format_date(self.env, end)))
        if self.struct_id.use_worked_day_lines:
            hourly, parts, day = self.struct_id.type_id.wage_type == 'hourly', [], self.date_from
            while day <= self.date_to:
                v = self._version_on(day, versions)
                if v and (v.resource_calendar_id or self.company_id.resource_calendar_id).get_work_hours_count(day, day, compute_leaves=False):
                    wage = self._hourly_wage(v) if hourly else v._get_contract_wage() or 0.0
                    if not parts or parts[-1][0] != wage:
                        parts.append([wage, 0])
                    parts[-1][1] += 1
                day += timedelta(days=1)
            if len(parts) > 1:
                money = lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
                notes.append(_('Gaji berubah di tengah periode: %s.', _(', lalu ').join(
                    _('%(wage)s%(unit)s untuk %(days)s hari kerja', wage=money(wage), unit=_(' per jam') if hourly else '', days=days) for wage, days in parts)))
        return ' '.join(notes) or False

    def _hourly_wage(self, version):
        if 'hourly_wage' in version._fields and version.hourly_wage:
            return version.hourly_wage
        cal = version.resource_calendar_id
        hours = (cal.hours_per_week if cal else 40) or 40
        return (version._get_contract_wage() or 0.0) * 12 / 52 / hours

    # ------------------------------------------------------------------ engine
    def _get_localdict(self):
        self.ensure_one()
        worked = _Registry()
        for wd in self.worked_days_line_ids:
            code = wd.work_entry_type_id.code
            worked[code] = _Obj(name=wd.work_entry_type_id.name, code=code, days=wd.number_of_days,
                                hours=wd.number_of_hours, amount=wd.amount, total=wd.amount, quantity=wd.number_of_days, rate=100.0)
        inputs = _Registry()
        for inp in self.input_line_ids:
            code = inp.salary_rule_id.code
            prev = inputs.get(code)
            inputs[code] = _Obj(name=inp.salary_rule_id.name, code=code, amount=(prev.amount if prev else 0.0) + inp.amount,
                                total=inp.amount, quantity=1.0, rate=100.0)
        version = self.version_id.sudo()
        proxy = _PayslipProxy(self)
        proxy.worked_days = worked
        return {
            'payslip': proxy, 'employee': self.employee_id.sudo(), 'version': version,
            'contract': version, 'company': self.company_id,
            'categories': _Categories(), 'result_rules': _Registry(), 'rules': _Registry(),
            'worked_days': worked, 'inputs': inputs,
            'float_is_zero': float_is_zero, 'min': min, 'max': max, 'sum': sum, 'round': round, 'abs': abs,
        }

    def _get_payslip_lines(self, manual=None):
        self.ensure_one()
        manual = manual or {}
        localdict = self._get_localdict()
        registries, proxy = {name: localdict[name] for name in ('result_rules', 'inputs', 'worked_days', 'categories')}, localdict['payslip']
        lines = []
        for rule in self.struct_id.rule_ids.sorted(lambda r: (r.sequence, r.id)):
            if not rule.active or not rule._satisfy_condition(localdict):
                continue
            for registry in registries.values():
                registry.touched = set()
            proxy.parameters = set()
            amount, qty, rate, name = rule._compute_rule(localdict)
            total = amount * qty * rate / 100.0
            read = {**{name: registry.touched for name, registry in registries.items()}, 'parameters': proxy.parameters}
            for registry in registries.values():
                registry.touched = None
            is_manual = rule.code in manual
            if is_manual:
                total, amount, qty, rate = manual[rule.code], manual[rule.code], 1.0, 100.0
            localdict['result_rules'][rule.code] = _Obj(total=total, amount=amount, quantity=qty, rate=rate, name=rule.name)
            localdict['rules'][rule.code] = localdict['result_rules'][rule.code]
            cat = rule.category_id
            while cat:
                localdict['categories'][cat.code] += total
                cat = cat.parent_id
            lines.append({
                'salary_rule_id': rule.id, 'name': name or rule.name, 'code': rule.code,
                'category_id': rule.category_id.id, 'sequence': rule.sequence,
                'amount': amount, 'quantity': qty, 'rate': rate, 'total': total,
                'partner_id': rule.partner_id.id or False, 'manual': is_manual,
                **self._extra_line_vals(rule, localdict, read),
            })
        return lines

    def _extra_line_vals(self, rule, localdict, read):
        """Kolom tambahan untuk satu baris. `read`: kode yang dibaca aturan ini, per sumbernya."""
        return {}

    def action_compute_sheet(self):
        for slip in self._as_engine().filtered(lambda s: s.state == 'draft'):
            versions = slip._get_versions()
            if not versions:
                raise UserError(self.env._('%s tidak memiliki kontrak yang mencakup periode slip gaji.', slip.employee_id.name))
            slip.version_id = versions[-1]
            if not slip.struct_id:
                slip.struct_id = slip.version_id.sudo().structure_type_id.default_struct_id
            if not slip.struct_id:
                raise UserError(self.env._(
                    'Karyawan %s belum memiliki kategori gaji (tipe struktur) dengan struktur bawaan.', slip.employee_id.name))
            manual = {l.code: l.total for l in slip.line_ids if l.manual}
            slip.input_line_ids = [Command.delete(i.id) for i in slip.input_line_ids.filtered('attachment_id')] + \
                [Command.create(v) for v in slip._get_input_vals() if v.get('attachment_id')]
            if slip.struct_id.use_worked_day_lines:
                slip.worked_days_line_ids = [Command.clear()] + [Command.create(v) for v in slip._compute_worked_days_vals()]
            else:
                slip.worked_days_line_ids = [Command.clear()]
            slip._apply_extra_inputs()
            slip.line_ids = [Command.clear()] + [Command.create(v) for v in slip._get_payslip_lines(manual)]
            slip.basis_note = slip._get_basis_note()
            slip.write({'leave_modified': False, 'change_causes': False})
        return True

    def _apply_extra_inputs(self):
        """Input yang dihitung modul lain, misalnya lembur dan kehadiran. Dipanggil sesudah penyesuaian dan hari kerja siap, sebelum aturan dihitung."""
        self.ensure_one()

    # ------------------------------------------------------------------ workflow
    def action_validate(self):
        for slip in self:
            if slip.state != 'draft':
                continue
            if not slip.line_ids:
                slip.action_compute_sheet()
            if not slip.employee_id.sudo().primary_bank_account_id and not self.env.context.get('skip_bank_check'):
                pass  # hanya peringatan, tidak menghalangi
            slip.write({'state': 'validated', 'number': slip.number or self.env['ir.sequence'].next_by_code('hr.payslip') or '/',
                        'leave_modified': bool(slip.change_causes)})    # disahkan tanpa dihitung ulang: tetap perlu dikoreksi
            slip._create_account_move()
        return True

    def action_payslip_cancel(self):
        for slip in self:
            if slip.state == 'paid':
                raise UserError(self.env._('Slip gaji yang sudah dibayar tidak bisa dibatalkan. Tandai belum dibayar dahulu.'))
            slip._drop_draft_entry()
            slip.state = 'cancel'

    def action_payslip_draft(self):
        for slip in self:
            if slip.state == 'paid':
                raise UserError(self.env._('Tandai belum dibayar terlebih dahulu.'))
            slip._drop_draft_entry()
            slip.state = 'draft'

    def _drop_draft_entry(self):
        """Petugas gaji tidak membaca jurnal, jadi statusnya diperiksa di belakang layar."""
        self.ensure_one()
        move = self.sudo().move_id
        if move.state == 'posted':
            raise UserError(self.env._('Jurnal gaji %s sudah diposting Keuangan. Pakai Perbarui Slip Gaji untuk membuat koreksinya, atau minta Keuangan mengembalikan jurnalnya ke draf.', self.employee_id.name))
        if move.posted_before and move.company_id.restrictive_audit_trail:     # jejak auditnya menyala: dibatalkan, tidak dihapus
            self.sudo().move_id = False
            move.button_cancel()
        else:
            move.unlink()

    def action_payslip_done(self):
        """Bayar: tandai dibayar pada tanggal tertentu."""
        date = self.env.context.get('payment_date') or fields.Date.context_today(self)
        for slip in self:
            if slip.state != 'validated':
                raise UserError(self.env._('Hanya slip gaji berstatus Divalidasi yang bisa dibayar.'))
            slip.write({'state': 'paid', 'paid_date': date})
            slip._counted_attachments()._mark_paid(slip)

    def _counted_attachments(self):
        """Penyesuaian (bonus, potongan) yang benar-benar terpakai lewat slip ini. Slip yang sudah dibalik dan pembaliknya saling
        menutup, jadi yang terhitung hanya slip penggantinya."""
        self.ensure_one()
        if self.refund_of_id or self.search_count([('refund_of_id', '=', self.id), ('state', '!=', 'cancel')], limit=1):
            return self.env['hr.salary.attachment']
        return self.input_line_ids.attachment_id

    def action_mark_unpaid(self):
        # Slip yang jumlahnya digabung dalam satu transfer dibuka lagi bersama-sama.
        leads = self | self.paid_with_id
        for slip in leads | self.search([('paid_with_id', 'in', leads.ids)]):
            if slip.state == 'paid':
                slip._counted_attachments()._give_back(slip)
                slip.write({'state': 'validated', 'paid_date': False, 'paid_with_id': False})

    def _payment_reference(self):
        """Penanda pembayaran yang sudah dibuat untuk slip ini di luar status Dibayar; diisi modul yang membuat pembayarannya."""
        return False

    def _with_corrections(self):
        """Tambahkan slip lain yang belum dibayar dari koreksi yang sama: slip asal, pembaliknya, dan slip penggantinya."""
        slips = self
        while True:
            refunds = slips.filtered('refund_of_id') | self.search([('refund_of_id', 'in', slips.ids)])
            for refund in slips.payslip_run_id.slip_ids.filtered('refund_of_id') - refunds:
                if slips.filtered(lambda s: s.payslip_run_id == refund.payslip_run_id and s._same_period(refund)):
                    refunds |= refund
            linked = refunds | refunds.refund_of_id
            for refund in refunds:
                linked |= refund.payslip_run_id.slip_ids.filtered(refund._same_period)
            references = {False, *(slip._payment_reference() for slip in slips)}
            linked = linked.filtered(lambda s: s.state == 'validated' and s._payment_reference() in references)
            if linked <= slips:
                return slips
            slips |= linked

    def _same_period(self, other):
        return (self.employee_id, self.date_from, self.date_to) == (other.employee_id, other.date_from, other.date_to)

    def _payment_groups(self):
        """[(slip utama, semua slip, jumlah bersih, ditahan)]: satu kelompok untuk satu transfer.
        Slip biasa berdiri sendiri. Karyawan yang gajinya dikoreksi digabung, supaya yang ditransfer hanya selisihnya. `ditahan` berisi
        slip asal yang belum divalidasi: pembaliknya belum membalik apa pun."""
        slips, groups = self.filtered(lambda s: s.state == 'validated')._with_corrections(), []
        for same in slips.grouped(lambda s: (s.employee_id, s.company_id)).values():
            groups += [same] if same.refund_of_id else list(same)
        return [((group.filtered(lambda s: not s.refund_of_id) or group).sorted('id')[-1], group,
                 group.currency_id.round(sum(group.mapped('net_wage'))), group.refund_of_id.filtered(lambda s: s.state in ('draft', 'cancel')))
                for group in groups]

    def action_open_pay_wizard(self):
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Bayar'), 'res_model': 'hr.payslip.pay.wizard',
            'view_mode': 'form', 'target': 'new', 'context': {'default_payslip_ids': self.ids},
        }

    def action_open_correction(self):
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Koreksi Slip Gaji'),
            'res_model': 'hr.payslip.correction.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_payslip_ids': self.ids},
        }

    def action_open_worked_days(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Kalender / Cuti Karyawan'),
            'res_model': 'hr.leave', 'view_mode': 'list,form',
            'domain': [('employee_id', '=', self.employee_id.id), ('date_from', '<=', self.date_to),
                       ('date_to', '>=', self.date_from)],
            'context': {'default_employee_id': self.employee_id.id},
        }

    def action_open_move(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id,
                'view_mode': 'form', 'name': self.env._('Entri Jurnal')}

    def action_print_payslip(self):
        return self.env.ref('clickerp_payroll.action_report_payslip').report_action(self)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_validated(self):
        if any(s.state in ('validated', 'paid') for s in self):
            raise UserError(self.env._('Slip gaji yang sudah divalidasi atau dibayar tidak bisa dihapus.'))

    # ------------------------------------------------------------------ accounting
    def _create_account_move(self):
        Move = self.env['account.move'].sudo()
        for slip in self:
            if slip.move_id:
                continue
            lines = []
            debit_sum = credit_sum = 0.0
            company = slip.company_id
            rules = slip.line_ids.filtered(lambda l: l.total)
            for l in rules:
                rule = l.salary_rule_id.with_company(company)
                total = l.total
                if rule.account_debit_id:
                    side = 'debit' if total > 0 else 'credit'
                    lines.append(slip._move_line_vals(l, rule.account_debit_id, side, abs(total)))
                    debit_sum += total if total > 0 else 0
                    credit_sum += -total if total < 0 else 0
                if rule.account_credit_id:
                    side = 'credit' if total > 0 else 'debit'
                    lines.append(slip._move_line_vals(l, rule.account_credit_id, side, abs(total)))
                    credit_sum += total if total > 0 else 0
                    debit_sum += -total if total < 0 else 0
            if not lines:
                continue
            journal = slip.journal_id
            if not journal:
                raise UserError(self.env._('Struktur gaji "%s" belum memiliki Jurnal Gaji.', slip.struct_id.name))
            diff = credit_sum - debit_sum
            prec = company.currency_id.rounding
            if float_compare(diff, 0.0, precision_rounding=prec) != 0:
                acc = journal.default_account_id
                if not acc:
                    raise UserError(self.env._(
                        'Entri jurnal slip gaji %(slip)s tidak seimbang (selisih %(diff)s) dan jurnal %(journal)s tidak '
                        'punya akun bawaan untuk entri penyesuaian.', slip=slip.name, diff=diff, journal=journal.name))
                lines.append({
                    'name': self.env._('Entri Penyesuaian'), 'account_id': acc.id,
                    'debit': diff if diff > 0 else 0.0, 'credit': -diff if diff < 0 else 0.0,
                    'partner_id': slip.employee_id.work_contact_id.id or False,
                })
            slip.move_id = Move.create({
                'move_type': 'entry', 'journal_id': journal.id, 'company_id': company.id,
                'date': slip.date or slip.date_to, 'ref': slip.number or slip.name,
                'line_ids': [Command.create(v) for v in lines],
            })

    def _move_line_vals(self, line, account, side, amount):
        self.ensure_one()
        partner = line.partner_id or self.employee_id.work_contact_id
        vals = {'name': '%s - %s' % (line.name, self.employee_id.name), 'account_id': account.id,
                'partner_id': partner.id or False, 'debit': 0.0, 'credit': 0.0}
        vals[side] = amount
        return vals

    # ------------------------------------------------------------------ misc
    def _get_pay_period_label(self):
        self.ensure_one()
        return '%s – %s' % (self.date_from, self.date_to)


class HrPayslipLine(models.Model):
    _name = 'hr.payslip.line'
    _inherit = ['hr.payslip.part']
    _audit_slip = 'slip_id'
    _audit_values = ('total',)
    _description = 'Baris Slip Gaji'
    _order = 'slip_id, sequence, id'

    slip_id = fields.Many2one('hr.payslip', string='Slip Gaji', required=True, ondelete='cascade', index=True)
    salary_rule_id = fields.Many2one('hr.salary.rule', string='Aturan', required=True)
    name = fields.Char('Nama', required=True)
    code = fields.Char('Kode', required=True)
    category_id = fields.Many2one('hr.salary.rule.category', string='Kategori', required=True)
    sequence = fields.Integer('Urutan', default=5)
    quantity = fields.Float('Kuantitas', default=1.0)
    rate = fields.Float('Rasio (%)', default=100.0)
    amount = fields.Float('Dasar')
    total = fields.Monetary('Total', currency_field='currency_id')
    manual = fields.Boolean('Diubah Manual', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Penerima')
    currency_id = fields.Many2one(related='slip_id.currency_id')
    employee_id = fields.Many2one(related='slip_id.employee_id', store=True)
    department_id = fields.Many2one(related='slip_id.department_id', store=True)
    company_id = fields.Many2one(related='slip_id.company_id', store=True)
    date_from = fields.Date(related='slip_id.date_from', store=True)
    date_to = fields.Date(related='slip_id.date_to', store=True)
    state = fields.Selection(related='slip_id.state', store=True)
    payslip_run_id = fields.Many2one(related='slip_id.payslip_run_id', store=True)
    struct_id = fields.Many2one(related='slip_id.struct_id', store=True)
    appears_on_payslip = fields.Selection(related='salary_rule_id.appears_on_payslip')

    def write(self, vals):
        if 'total' in vals and not self._by_engine():
            for line in self:
                if line.slip_id.state != 'draft':
                    raise UserError(self.env._('Total hanya bisa diubah pada slip gaji berstatus Draf.'))
                if float_compare(line.quantity, 1.0, precision_digits=4) or float_compare(line.rate, 100.0, precision_digits=4):
                    raise UserError(self.env._('Total hanya bisa diubah manual bila kuantitas 1 dan rasio 100%.'))
            vals = dict(vals, manual=True)
        return super().write(vals)


class HrPayslipWorkedDays(models.Model):
    _name = 'hr.payslip.worked.days'
    _inherit = ['hr.payslip.part']
    _audit_values = ('number_of_days', 'number_of_hours', 'amount')
    _description = 'Hari Kerja Slip Gaji'
    _order = 'payslip_id, sequence'

    payslip_id = fields.Many2one('hr.payslip', string='Slip Gaji', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(related='work_entry_type_id.sequence', store=True)
    work_entry_type_id = fields.Many2one('hr.work.entry.type', string='Tipe Waktu', required=True)
    name = fields.Char(related='work_entry_type_id.name', string='Deskripsi')
    number_of_days = fields.Float('Jumlah Hari')
    number_of_hours = fields.Float('Jumlah Jam')
    amount = fields.Monetary('Jumlah', currency_field='currency_id')
    is_paid = fields.Boolean('Dibayar', compute='_compute_is_paid', store=True)
    currency_id = fields.Many2one(related='payslip_id.currency_id')
    employee_id = fields.Many2one(related='payslip_id.employee_id', store=True)
    department_id = fields.Many2one(related='payslip_id.department_id', store=True)
    state = fields.Selection(related='payslip_id.state', store=True)
    date_from = fields.Date(related='payslip_id.date_from', store=True)
    date_to = fields.Date(related='payslip_id.date_to', store=True)
    company_id = fields.Many2one(related='payslip_id.company_id', store=True)
    payslip_run_id = fields.Many2one(related='payslip_id.payslip_run_id', store=True)

    @api.depends('work_entry_type_id.amount_rate')
    def _compute_is_paid(self):
        for wd in self:
            rate = wd.work_entry_type_id.amount_rate
            wd.is_paid = bool(rate) if rate is not None else True


class HrPayslipInput(models.Model):
    _name = 'hr.payslip.input'
    _inherit = ['hr.payslip.part']
    _audit_values = ('amount', 'description')
    _description = 'Input Slip Gaji'
    _order = 'payslip_id, id'

    payslip_id = fields.Many2one('hr.payslip', string='Slip Gaji', required=True, ondelete='cascade', index=True)
    salary_rule_id = fields.Many2one('hr.salary.rule', string='Aturan Gaji', required=True,
                                     domain="[('input_usage', 'in', ('payslip', 'both'))]")
    name = fields.Char(related='salary_rule_id.name', string='Nama')
    amount = fields.Monetary('Nilai', currency_field='currency_id')
    description = fields.Char('Deskripsi')
    attachment_id = fields.Many2one('hr.salary.attachment', string='Penyesuaian', readonly=True, ondelete='set null')
    currency_id = fields.Many2one(related='payslip_id.currency_id')
    employee_id = fields.Many2one(related='payslip_id.employee_id', store=True)
    department_id = fields.Many2one(related='payslip_id.department_id', store=True)
    state = fields.Selection(related='payslip_id.state', store=True)
    date_from = fields.Date(related='payslip_id.date_from', store=True)
    date_to = fields.Date(related='payslip_id.date_to', store=True)
    company_id = fields.Many2one(related='payslip_id.company_id', store=True)
    payslip_run_id = fields.Many2one(related='payslip_id.payslip_run_id', store=True)
