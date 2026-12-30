"""Aturan THR perusahaan dan hitungannya. Nilai awalnya mengikuti ketentuan pemerintah (Permenaker 6/2016) dan semuanya bisa diubah."""
from datetime import datetime, time, timedelta
from math import ceil

from dateutil.relativedelta import relativedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_note

THR_CODE = 'THR'
SAME_YEAR = 330     # hari. Setahun hijriah 354 hari, jadi THR yang jaraknya lebih dekat dari ini adalah THR untuk tahun yang sama
UNKNOWN_AFTER = 300     # hari sejak hari raya terakhir yang tercatat; sesudah ini tanggal berikutnya perlu diisi


class HrThrPolicy(models.Model):
    _name = 'hr.thr.policy'
    _description = 'Aturan THR'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, default=lambda s: s.env.company, index=True, ondelete='cascade')
    # ---- siapa dan berapa
    min_months = fields.Integer('Masa Kerja Paling Sedikit (Bulan)', default=1, tracking=True, help='Yang masa kerjanya kurang dari ini belum berhak. Ketentuan pemerintah: 1 bulan.')
    full_months = fields.Integer('THR Penuh Setelah (Bulan)', default=12, required=True, tracking=True,
                                 help='Sebelum ini THR-nya sebanding masa kerja, misalnya 5 bulan dari 12 bulan. Ketentuan pemerintah: 12 bulan.')
    month_count = fields.Selection([('full', 'Bulan yang sudah genap'), ('day', 'Sampai ke harinya')], string='Masa Kerja Dihitung', default='full', required=True, tracking=True,
                                   help='Contoh masa kerja 5 bulan 15 hari: dihitung 5 bulan, atau 5,5 bulan bila sampai ke harinya.')
    base_rule_ids = fields.Many2many('hr.salary.rule', 'hr_thr_policy_base_rule_rel', string='Tunjangan yang Ikut Dihitung', domain="[('input_usage', '!=', 'none')]",
                                     default=lambda s: s.env['hr.salary.rule'].search([('code', '=', 'TUNJ_TETAP'), ('input_usage', '!=', 'none')]),
                                     help='Ditambahkan ke gaji pokok sebagai upah sebulan. Biasanya tunjangan tetap.')
    tier_ids = fields.One2many('hr.thr.policy.tier', 'policy_id', string='Kelipatan Menurut Masa Kerja', copy=True, help='Kosong: semua orang 1 kali upah sebulan.')
    rounding = fields.Integer('Pembulatan ke Atas (Rp)', default=0, tracking=True, help='Contoh 1000: Rp3.333.334 menjadi Rp3.334.000. 0 = tanpa pembulatan.')
    leaver_days = fields.Integer('Karyawan Keluar Diperiksa (Hari)', default=30, tracking=True,
                                 help='Yang keluar paling lama sekian hari sebelum hari raya ditampilkan untuk diputuskan. Ketentuan pemerintah: karyawan tetap yang diberhentikan dalam 30 hari sebelumnya tetap berhak.')
    # ---- kapan
    holiday_name = fields.Char('Nama Hari Raya', default='Idulfitri', required=True, tracking=True, help='Dipakai mencari tanggalnya di Hari Libur Perusahaan.')
    holiday_date = fields.Date('Tanggal Hari Raya', tracking=True, help='Boleh dikosongkan bila tanggalnya sudah ada di Hari Libur Perusahaan.')
    deadline_days = fields.Integer('Dibayar Paling Lambat (Hari Sebelumnya)', default=7, tracking=True, help='Ketentuan pemerintah: 7 hari sebelum hari raya.')
    remind_days = fields.Integer('Diingatkan (Hari Kerja Sebelum Batas)', default=7, tracking=True, help='0 = tidak diingatkan.')
    reminded_for = fields.Date(readonly=True, copy=False)
    next_holiday = fields.Date('Hari Raya Berikutnya', compute='_compute_next')
    deadline = fields.Date('Batas Pembayaran', compute='_compute_next')
    remind_from = fields.Date('Mulai Diingatkan', compute='_compute_next')
    compliance_note = fields.Text('Perlu Diperiksa', compute='_compute_compliance_note')

    _company_unique = models.Constraint('unique(company_id)', 'Aturan THR perusahaan ini sudah ada.')
    _sane = models.Constraint('CHECK(min_months >= 0 AND full_months >= 1 AND rounding >= 0 AND leaver_days >= 0 AND deadline_days >= 0 AND remind_days >= 0 AND remind_days <= 60)',
                              'Angka di aturan THR tidak boleh minus, THR penuh paling cepat setelah 1 bulan, dan pengingat paling lama 60 hari kerja.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for policy in self:
            policy.display_name = self.env._('Aturan THR %s', policy.company_id.name or '')

    # ------------------------------------------------------------------ tanggal
    def _holidays(self):
        """Tanggal hari raya yang tercatat di Hari Libur Perusahaan, tanpa cuti bersamanya."""
        self.ensure_one()
        tz = ZoneInfo(self.company_id.tz or 'UTC')
        rows = self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('company_id', 'in', [False, self.company_id.id]), ('name', 'ilike', (self.holiday_name or '').strip() or '-')])
        return sorted({row.date_from.replace(tzinfo=ZoneInfo('UTC')).astimezone(tz).date() for row in rows if 'cuti bersama' not in (row.name or '').lower()})

    @api.depends('holiday_name', 'holiday_date', 'deadline_days', 'remind_days', 'company_id')
    def _compute_next(self):
        today = fields.Date.context_today(self)
        for policy in self:
            dates = [policy.holiday_date] if policy.holiday_date and policy.holiday_date >= today else [day for day in policy._holidays() if day >= today]
            policy.next_holiday = dates[0] if dates else False
            policy.deadline = policy.next_holiday and policy.next_holiday - timedelta(days=policy.deadline_days)
            policy.remind_from = policy.deadline and policy._workdays_before(policy.deadline, policy.remind_days)

    def _workdays_before(self, day, count):
        calendar = self.company_id.resource_calendar_id
        for _step in range(120):
            if count <= 0:
                break
            day -= timedelta(days=1)
            if calendar and calendar.get_work_hours_count(day, day, compute_leaves=True) or not calendar and day.weekday() < 5:
                count -= 1
        return day

    def _date_unknown(self):
        """Tahun depan belum diisi, padahal waktunya sudah dekat. Tanpa ini pengingatnya diam saja."""
        self.ensure_one()
        if self.next_holiday or not self.remind_days:
            return False
        known = [day for day in [*self._holidays(), self.holiday_date] if day]
        return not known or (fields.Date.context_today(self) - max(known)).days > UNKNOWN_AFTER

    @api.depends('min_months', 'full_months', 'base_rule_ids', 'tier_ids.multiplier', 'deadline_days')
    def _compute_compliance_note(self):
        """Yang di bawah ketentuan umum. Hanya memberi tahu; keputusannya milik perusahaan."""
        for policy in self:
            notes, _ = [], self.env._
            if policy.min_months > 1:
                notes.append(_('Ketentuan pemerintah: karyawan sudah berhak THR sejak masa kerja 1 bulan.'))
            if policy.full_months > 12:
                notes.append(_('Ketentuan pemerintah: THR penuh sejak masa kerja 12 bulan.'))
            if policy.deadline_days < 7:
                notes.append(_('Ketentuan pemerintah: THR dibayar paling lambat 7 hari sebelum hari raya.'))
            if 'TUNJ_TETAP' not in policy.base_rule_ids.mapped('code'):
                notes.append(_('Tunjangan tetap tidak ikut dihitung. Menurut ketentuan pemerintah, upah sebulan termasuk tunjangan tetap bila perusahaan memberikannya.'))
            if policy.tier_ids.filtered(lambda t: t.multiplier < 1):
                notes.append(_('Ada kelipatan yang kurang dari 1 kali upah sebulan.'))
            policy.compliance_note = '\n'.join(f'• {note}' for note in notes) or False

    # ------------------------------------------------------------------ membuka
    @api.model
    def _for(self, company):
        """Aturan perusahaan ini. Yang belum pernah dibuka memakai nilai awal, tanpa menyimpan apa pun."""
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        return policy or self.sudo().new({**self.sudo().default_get(list(self._fields)), 'company_id': company.id})

    @api.model
    def action_open_rule(self):
        policy = self.search([('company_id', '=', self.env.company.id)], limit=1) or self.create({'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan THR'), 'res_model': self._name, 'res_id': policy.id, 'view_mode': 'form'}

    # ------------------------------------------------------------------ hitungan
    def _service(self, start, day):
        """(bulan untuk hitungan, tulisannya)"""
        gap = relativedelta(day, start)
        months = gap.years * 12 + gap.months
        parts = [self.env._('%s tahun', gap.years) if gap.years else '', self.env._('%s bulan', gap.months) if gap.months else '', self.env._('%s hari', gap.days) if gap.days and not gap.years else '']
        exact = months + gap.days / 30.0 if self.month_count == 'day' else months
        return exact, ' '.join(filter(None, parts)) or self.env._('0 hari')

    def _multiplier(self, years):
        return self.tier_ids.filtered(lambda t: t.years_from <= years).sorted('years_from')[-1:].multiplier or 1.0

    def _amount(self, base, months, currency):
        """Upah sebulan × kelipatannya, sebanding masa kerja bila belum penuh."""
        self.ensure_one()
        amount = currency.round(base * self._multiplier(months / 12) * min(months / self.full_months, 1.0))
        return ceil(round(amount / self.rounding, 6)) * self.rounding if self.rounding else amount

    def _monthly_wage(self, employee, version, day):
        """(gaji pokok dan tunjangan tetap sebulan, catatan)"""
        note = False
        struct = version.structure_type_id.default_struct_id
        if version.wage_type == 'hourly':
            slips = self.env['hr.payslip'].sudo().search([('employee_id', '=', employee.id), ('state', 'in', ('validated', 'paid')), ('refund_of_id', '=', False),
                                                          ('date_to', '<', day), ('date_to', '>=', day - relativedelta(years=1))])._not_reversed()
            months = {(slip.date_to.year, slip.date_to.month) for slip in slips}
            wage = sum(slips.mapped('basic_wage')) / len(months) if months else 0.0
            note = self.env._('Upah per jam: rata-rata gaji pokok %s bulan terakhir.', len(months)) if months else self.env._('Upah per jam dan belum punya slip gaji. Isi jumlahnya sendiri.')
        else:
            wage = (version._get_contract_wage() or 0.0) * version._get_salary_costs_factor() / 12
        codes = set(self.base_rule_ids.mapped('code'))
        attachments = self.env['hr.salary.attachment'].sudo()._get_applicable(employee, day, day).filtered(lambda a: a.is_recurring and a.salary_rule_id.code in codes)
        used = set(attachments.salary_rule_id.mapped('code'))
        usual = struct.rule_ids.filtered(lambda r: r.active and r.input_default and r.code in codes - used)
        return wage + sum(attachments.mapped('amount')) + sum(usual.mapped('input_default_value')), note

    @api.model
    def _existing(self, employees, day):
        """{karyawan: (tanggal, jumlah)}: THR tahun yang sama, dari Penyesuaian atau yang diketik langsung di slip."""
        near = lambda ref: abs((ref - day).days) < SAME_YEAR
        found = {}
        for row in self.env['hr.salary.attachment'].sudo().search([('employee_id', 'in', employees.ids), ('salary_rule_id.code', '=', THR_CODE)]):
            if near(row.thr_date or row.date_start):
                found[row.employee_id] = (row.thr_date or row.date_start, row.amount)
        for row in self.env['hr.payslip.input'].sudo().search([('employee_id', 'in', employees.ids), ('salary_rule_id.code', '=', THR_CODE), ('attachment_id', '=', False), ('amount', '>', 0),
                                                               ('payslip_id.state', '!=', 'cancel')]):
            if near(row.payslip_id.date_to) and row.payslip_id._not_reversed():
                found.setdefault(row.employee_id, (row.payslip_id.date_to, row.amount))
        return found

    def _propose(self, day):
        """Usulan THR setiap karyawan untuk hari raya itu."""
        self.ensure_one()
        _, currency, rows = self.env._, self.company_id.currency_id, []
        employees = self.env['hr.employee'].sudo().with_context(active_test=False).search([('company_id', '=', self.company_id.id)])
        existing = self._existing(employees, day)
        for employee in employees:
            version, left = employee._get_versions_with_contract_overlap_with_period(day, day)[-1:], False
            if version and not employee.active and not version.contract_date_end:
                continue        # diarsipkan tanpa tanggal keluar: sudah ada peringatannya sendiri di dashboard
            if not version:
                version = employee._get_versions_with_contract_overlap_with_period(day - timedelta(days=self.leaver_days), day)[-1:] if self.leaver_days else version
                left = version.contract_date_end
                if not left:
                    continue
            start = employee._get_first_contract_date(day) or version.contract_date_start
            months, service = self._service(start, left or day)
            base, note = self._monthly_wage(employee, version, left or day)
            rule = version.structure_type_id.default_struct_id.rule_ids.filtered(lambda r: r.code == THR_CODE and r.active and r.input_usage in ('employee', 'both'))[:1]
            row = {'employee_id': employee.id, 'date_join': start, 'service': service, 'base': base, 'amount': self._amount(base, months, currency), 'status': 'ok', 'included': True, 'note': note}
            if employee in existing:
                when, amount = existing[employee]
                row.update(status='have', included=False, amount=0.0, note=_('Sudah ada THR %(date)s sebesar %(amount)s.', date=format_date(self.env, when), amount=formatLang(self.env, amount, currency_obj=currency)))
            elif months < self.min_months:
                row.update(status='none', included=False, amount=0.0, note=_('Masa kerjanya belum %s bulan.', self.min_months))
            elif not rule:
                row.update(status='check', included=False, note=_('Struktur gajinya belum punya aturan THR.'))
            elif left:
                row.update(status='check', included=False, note=_('Keluar %s. Karyawan tetap yang diberhentikan tetap berhak; kontrak yang habis waktunya tidak. Centang bila berhak.', format_date(self.env, left)))
            elif not row['amount']:
                row.update(status='check', included=False, note=note or _('Gajinya belum diisi.'))
            rows.append(row)
        order = {'check': 0, 'ok': 1, 'none': 2, 'have': 3}
        return sorted(rows, key=lambda row: (order[row['status']], employees.browse(row['employee_id']).name or ''))

    # ------------------------------------------------------------------ pengingat
    def _waiting(self):
        """Karyawan yang berhak tetapi THR-nya belum disiapkan, bila waktunya sudah dekat."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        if not (self.remind_days and self.next_holiday and self.remind_from <= today <= self.next_holiday):
            return self.env['hr.employee']
        return self.env['hr.employee'].sudo().browse([row['employee_id'] for row in self._propose(self.next_holiday) if row['status'] == 'ok'])

    @api.model
    def _cron_remind(self):
        managers = self.env.ref('clickerp_payroll.group_payroll_manager').all_user_ids.filtered(lambda u: u.active and not u.share and u.id != self.env.ref('base.user_root').id)
        for policy in self.search([]):
            waiting = policy._waiting()
            if waiting and policy.reminded_for != policy.next_holiday:
                policy.reminded_for = policy.next_holiday
                for user in managers.filtered(lambda u: policy.company_id in u.company_ids):
                    policy.with_context(mail_activity_quick_update=True).activity_schedule(      # cukup di layar, tanpa email
                        'mail.mail_activity_data_todo', date_deadline=policy.deadline, user_id=user.id,
                        summary=self.env._('Siapkan THR %(name)s %(date)s', name=policy.holiday_name, date=format_date(self.env, policy.next_holiday)),
                        note=guide_note(self.env, self.env._('%(count)s karyawan belum disiapkan THR-nya. Batas pembayarannya %(date)s.', count=len(waiting), date=format_date(self.env, policy.deadline)),
                                        'clickerp_payroll_policy.action_thr_wizard', self.env._('Siapkan THR'), user))
            elif not waiting:
                policy._close_reminder()

    def _close_reminder(self):
        self.sudo().activity_unlink(['mail.mail_activity_data_todo'])


class HrThrPolicyTier(models.Model):
    _name = 'hr.thr.policy.tier'
    _description = 'Kelipatan THR'
    _order = 'years_from'

    policy_id = fields.Many2one('hr.thr.policy', required=True, ondelete='cascade', index=True)
    years_from = fields.Integer('Mulai Masa Kerja (Tahun)', required=True, default=1)
    multiplier = fields.Float('Kali Upah Sebulan', required=True, default=1.0)

    _unique_start = models.Constraint('unique(policy_id, years_from)', 'Masa kerja ini sudah punya kelipatan.')
    _positive = models.Constraint('CHECK(years_from >= 0 AND multiplier > 0)', 'Masa kerja tidak boleh minus dan kelipatannya harus lebih dari 0.')


class HrSalaryAttachment(models.Model):
    _inherit = 'hr.salary.attachment'

    thr_date = fields.Date('THR untuk Hari Raya', readonly=True, copy=False)

    _thr_once = models.UniqueIndex('(employee_id, thr_date) WHERE thr_date IS NOT NULL', 'THR karyawan ini untuk hari raya tersebut sudah dibuat.')
