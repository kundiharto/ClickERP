"""Rekap Setoran: BPJS Kesehatan, BPJS Ketenagakerjaan, dan PPh 21 yang harus disetor perusahaan tiap bulan.

Satu baris untuk satu bulan, satu perusahaan, dan satu jenis setoran, karena begitulah tagihannya: pay run tambahan dan slip koreksi di bulan yang sama ikut setoran yang sama.
Angkanya dari baris slip yang sudah divalidasi, sama dengan utang di jurnal gajinya. Pembayaran yang dibukukan ke akun utang itu menutup setorannya sendiri."""
import io
from calendar import monthrange
from collections import defaultdict
from datetime import date
from urllib.parse import quote as url_quote

import xlsxwriter
from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date, formatLang
from odoo.tools.binary import BinaryBytes

KINDS = [('health', 'BPJS Kesehatan'), ('labor', 'BPJS Ketenagakerjaan'), ('tax', 'PPh 21')]
# kode baris slip → (setoran, siapa yang menanggung). Potongan karyawan bertanda minus di slip, iuran perusahaan bertanda plus.
CODES = {
    'BPJS_KES_CO': ('health', 'company'), 'BPJS_KES_EMP': ('health', 'employee'),
    'JKK': ('labor', 'company'), 'JKM': ('labor', 'company'), 'JHT_CO': ('labor', 'company'), 'JP_CO': ('labor', 'company'),
    'JHT_EMP': ('labor', 'employee'), 'JP_EMP': ('labor', 'employee'), 'PPH21': ('tax', 'employee')}
TAX_BORNE = 'PPH21_DTP'      # pajak yang ditanggung perusahaan: jumlah setorannya tetap, hanya penanggungnya yang berpindah
STATES = [('todo', 'Belum Disetor'), ('done', 'Sudah Disetor'), ('none', 'Tidak Perlu Disetor')]
TASK = ['mail.mail_activity_data_todo']
OWN = {'proof_number', 'paid_date'}     # satu-satunya yang diisi orang; angka dan statusnya bergerak sendiri
FIGURES = {'company_id', 'month', 'kind', 'date_due', 'company_amount', 'employee_amount', 'amount', 'journal_amount', 'booked_amount', 'booked_ref', 'booked_date', 'manual_amount',
           'state', 'user_id', 'account_ids', 'line_ids'}


class HcmDeposit(models.Model):
    _name = 'hcm.deposit'
    _description = 'Setoran BPJS dan PPh 21'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'month desc, date_due, kind'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date('Bulan Gaji', required=True, readonly=True, index=True)
    kind = fields.Selection(KINDS, 'Setoran', required=True, readonly=True)
    date_due = fields.Date('Tenggat', readonly=True, tracking=True, help='Mengikuti tanggal di Kebijakan SDM. Bila jatuh di hari libur, tanggalnya ditampilkan apa adanya.')
    company_amount = fields.Monetary('Bagian Perusahaan', readonly=True)
    employee_amount = fields.Monetary('Bagian Karyawan', readonly=True)
    amount = fields.Monetary('Jumlah Setoran', readonly=True, tracking=True)
    journal_amount = fields.Monetary('Utang di Jurnal Gaji', readonly=True)
    booked_amount = fields.Monetary('Sudah Dibukukan', readonly=True, help='Pembayaran yang sudah diposting ke akun utangnya.')
    booked_ref = fields.Char('Dibukukan di', readonly=True)
    booked_date = fields.Date(readonly=True)
    manual_amount = fields.Monetary(readonly=True, help='Jumlah saat ditandai sendiri. Bila setorannya kemudian bertambah karena koreksi, kekurangannya terbuka lagi.')
    remaining = fields.Monetary('Belum Disetor', compute='_compute_remaining')
    state = fields.Selection(STATES, 'Status', default='todo', required=True, readonly=True, index=True, tracking=True)
    proof_number = fields.Char('Nomor Bukti', tracking=True, copy=False, help='Misalnya NTPN untuk PPh 21, atau nomor pembayaran BPJS.')
    paid_date = fields.Date('Tanggal Setor', tracking=True, copy=False)
    user_id = fields.Many2one('res.users', 'Penerima Tugas', readonly=True)
    account_ids = fields.Many2many('account.account', 'hcm_deposit_account_rel', string='Akun Utang', readonly=True, groups='account.group_account_readonly,clickerp_payroll.group_payroll_user')
    line_ids = fields.One2many('hcm.deposit.line', 'deposit_id', 'Rincian per Karyawan', readonly=True, groups='clickerp_payroll.group_payroll_user')
    note = fields.Char(compute='_compute_note', compute_sudo=True)

    _one_per_month = models.Constraint('unique(company_id, month, kind)', 'Rekap setoran untuk bulan ini sudah ada.')

    # ------------------------------------------------------------------ tampilan
    @api.depends('month', 'kind')
    def _compute_display_name(self):
        for deposit in self:
            deposit.display_name = f'{deposit._kind_label()} {deposit._month_label()}'

    def _kind_label(self):
        return dict(KINDS).get(self.kind, '')

    def _month_label(self):
        return format_date(self.env, self.month, lang_code='id_ID', date_format='MMMM y') if self.month else ''

    def _covered(self):
        return max(self.booked_amount, self.manual_amount)

    @api.depends('amount', 'booked_amount', 'manual_amount', 'state')
    def _compute_remaining(self):
        for deposit in self:
            deposit.remaining = max(deposit.amount - deposit._covered(), 0.0) if deposit.state == 'todo' else 0.0

    @api.depends('amount', 'journal_amount', 'booked_amount', 'manual_amount', 'account_ids', 'state')
    def _compute_note(self):
        _, tolerance = self.env._, {company: self.env['hcm.policy']._for(company).deposit_tolerance for company in self.company_id}
        for deposit in self:
            limit, money = tolerance.get(deposit.company_id, 0.0), lambda value, d=deposit: formatLang(self.env, value, currency_obj=d.currency_id)
            if deposit.state != 'none' and deposit._covered() > deposit.amount + limit:
                deposit.note = _('Sudah disetor %s lebih banyak dari slipnya sekarang. Perhitungkan di setoran berikutnya.', money(deposit._covered() - deposit.amount))
            elif deposit.state != 'todo':
                deposit.note = False
            elif not deposit.account_ids:
                deposit.note = _('Aturan gajinya belum punya akun utang, jadi pembayarannya tidak bisa dikenali sendiri. Setelah menyetor, isi Nomor Bukti lalu klik “Sudah Disetor”.')
            elif abs(deposit.journal_amount - deposit.amount) > limit:
                deposit.note = _('Jurnal gaji mencatat utang %(entry)s, berbeda dari slip. Periksa Akun Debit dan Akun Kredit di aturan gajinya.', entry=money(deposit.journal_amount))
            else:
                deposit.note = False

    # ------------------------------------------------------------------ penjagaan
    def write(self, vals):
        if not self.env.su and FIGURES & set(vals):
            raise UserError(self.env._('Angka dan status setoran mengikuti slip dan pembukuannya. Yang bisa diisi hanya Tanggal Setor dan Nomor Bukti.'))
        return super().write(vals)

    # ------------------------------------------------------------------ angka dari slip
    @api.model
    def _due_date(self, month, day, same_month=False):
        """Tanggal `day` di bulan sesudah bulan gajinya, atau di bulan gajinya sendiri; tanggal 31 di bulan pendek berarti hari terakhirnya."""
        after = month if same_month else month + relativedelta(months=1)
        return after.replace(day=min(day, monthrange(after.year, after.month)[1]))

    @api.model
    def _slip_parts(self, slips):
        """{karyawan: {kode: jumlah yang disetor}}. Slip pembalik mengurangi, sehingga koreksi terhitung selisihnya saja."""
        parts = defaultdict(lambda: defaultdict(float))
        for line in slips.line_ids:
            if line.code in CODES:
                parts[line.employee_id][line.code] += line.total if CODES[line.code][1] == 'company' else -line.total
            elif line.code == TAX_BORNE:
                parts[line.employee_id][line.code] += line.total
        return parts

    @api.model
    def _month_slips(self, company, month):
        return self.env['hr.payslip'].search([('company_id', '=', company.id), ('state', 'in', ('validated', 'paid')), ('date_to', '>=', month), ('date_to', '<', month + relativedelta(months=1))])

    @api.model
    def _get(self, company, month, kind):
        """Setoran bulan itu, dibuat bila belum ada. Tiap kolom jumlahnya diisi `_sync`."""
        found = self.search([('company_id', '=', company.id), ('month', '=', month), ('kind', '=', kind)], limit=1)
        return found or self.create({'company_id': company.id, 'month': month, 'kind': kind})

    @api.model
    def _sync(self, company, months, quiet=False):
        """Hitung ulang dari slipnya. `quiet`: untuk data lama, yang tenggatnya sudah lewat tidak menjadi tugas baru."""
        self = self.sudo().with_company(company)
        rounded = company.currency_id.round
        for month in sorted(set(months)):
            rows = defaultdict(list)
            for employee, codes in self._slip_parts(self._month_slips(company, month)).items():
                for kind, _label in KINDS:
                    share = {who: sum(value for code, value in codes.items() if CODES.get(code) == (kind, who)) for who in ('company', 'employee')}
                    if kind == 'tax' and codes.get(TAX_BORNE):
                        share = {'company': codes[TAX_BORNE], 'employee': share['employee'] - codes[TAX_BORNE]}
                    share = {who: rounded(value) for who, value in share.items()}
                    if any(share.values()):
                        rows[kind].append({'employee_id': employee.id, 'company_amount': share['company'], 'employee_amount': share['employee'], 'amount': rounded(sum(share.values()))})
            existing = self.search([('company_id', '=', company.id), ('month', '=', month)]).grouped('kind')
            for kind, _label in KINDS:
                people, deposit = rows.get(kind, []), existing.get(kind)
                if not people and (not deposit or not (deposit.manual_amount or deposit.booked_amount or deposit.proof_number)):
                    if deposit:
                        deposit.unlink()
                    continue
                deposit = deposit or self._get(company, month, kind)
                deposit.write({'line_ids': [Command.clear(), *map(Command.create, sorted(people, key=lambda row: self.env['hr.employee'].browse(row['employee_id']).name or ''))],
                               **{name: rounded(sum(row[name] for row in people)) for name in ('company_amount', 'employee_amount', 'amount')}})
        self._settle(company, quiet=quiet)

    # ------------------------------------------------------------------ pembayaran yang sudah dibukukan
    @api.model
    def _settle(self, company, quiet=False):
        """Bagikan pembayaran di akun utangnya ke setoran yang mana. Selalu dihitung dari awal, jadi pembayaran yang dibatalkan ikut terbuka lagi.

        1. Yang dicocokkan dengan entri gajinya pasti milik bulan itu.
        2. Selebihnya: jumlah yang persis lebih dulu, lalu dari bulan terlama. Akun yang dipakai bersama dua jenis setoran hanya dikenali bila jumlahnya persis.
        Pembayaran sebelum gajinya dihitung tidak ikut, karena itu milik bulan sebelumnya."""
        self = self.sudo().with_company(company)
        policy, Line = self.env['hcm.policy']._for(company), self.env['account.move.line']
        deposits = self.search([('company_id', '=', company.id)], order='month, date_due, kind')
        entries = Line.search([('hcm_deposit_id', 'in', deposits.ids), ('parent_state', '!=', 'cancel')]).grouped('hcm_deposit_id')
        owed, found, users = {}, defaultdict(lambda: [0.0, Line]), defaultdict(set)
        for deposit in deposits:
            mine = entries.get(deposit, Line)
            deposit.account_ids = mine.account_id
            deposit.journal_amount = -sum(mine.mapped('balance'))
            matched = mine.filtered(lambda l: l.account_id.reconcile)
            found[deposit] = [sum(matched.mapped('amount_residual')) - sum(matched.mapped('balance')), (matched.matched_debit_ids.debit_move_id - mine)]
            owed[deposit] = deposit.amount - found[deposit][0]
            for account in deposit.account_ids:
                users[account].add(deposit.kind)
        free = self._free_payments(company, users)

        def take(deposit, line, amount):
            free[line] -= amount
            owed[deposit] -= amount
            found[deposit][0] += amount
            found[deposit][1] |= line

        since = {d: min(fields.Date.context_today(d, d.create_date), d.month + relativedelta(months=1, days=-1)) for d in deposits}
        if policy.deposit_health_same_month:       # iuran bulan berjalan dibayar sebelum gajinya dihitung
            since.update({d: d.month for d in deposits if d.kind == 'health'})
        fits = lambda deposit, line: line.account_id in deposit.account_ids and line.date >= since[deposit]
        for deposit in deposits:
            exact = next((l for l, left in free.items() if owed[deposit] > policy.deposit_tolerance and left > 0 and fits(deposit, l) and abs(left - owed[deposit]) <= policy.deposit_tolerance), None)
            if exact:
                take(deposit, exact, free[exact])
        for deposit in deposits:
            for line, left in free.items():
                if owed[deposit] > policy.deposit_tolerance and left > 0 and fits(deposit, line) and len(users[line.account_id]) == 1:
                    take(deposit, line, min(left, owed[deposit]))
        for deposit in deposits:
            deposit._conclude(policy, *found[deposit], quiet=quiet)

    @api.model
    def _free_payments(self, company, accounts):
        """{baris jurnal: rupiah yang belum jelas bulannya}: pengurang utang yang sudah diposting, di luar entri gaji dan yang dibalik lagi."""
        if not accounts:
            return {}
        lines = self.env['account.move.line'].search([
            ('company_id', '=', company.id), ('account_id', 'in', [a.id for a in accounts]), ('parent_state', '=', 'posted'), ('balance', '>', 0), ('hcm_deposit_id', '=', False),
            ('move_id.reversed_entry_id', '=', False)], order='date, id')
        lines = lines.filtered(lambda l: not l.move_id.reversal_move_ids.filtered(lambda m: m.state == 'posted'))
        return {line: line.amount_residual if line.account_id.reconcile else line.balance for line in lines}

    def _conclude(self, policy, booked, lines, quiet=False):
        self.ensure_one()
        booked = self.currency_id.round(booked)
        covered = max(booked, self.manual_amount)
        state = 'none' if self.amount <= 0 else 'done' if covered > 0 and self.amount - covered <= policy.deposit_tolerance else 'todo'
        when = max(lines.mapped('date'), default=False) if booked else False
        vals = {'booked_amount': booked, 'booked_ref': ', '.join(lines.move_id.mapped('name')) or False, 'booked_date': when, 'state': state}
        if state == 'done' and not self.manual_amount:
            vals['paid_date'] = when
        elif self.state == 'done' and not self.manual_amount:
            vals['paid_date'] = False       # tanggalnya tadi dari pembukuan yang kini tidak berlaku lagi
        if not self.date_due or self.state == 'todo':
            vals['date_due'] = self._due_date(self.month, policy[f'deposit_{self.kind}_day'], self.kind == 'health' and policy.deposit_health_same_month)
            vals['user_id'] = policy._deposit_receiver().id
        self.write({name: value for name, value in vals.items() if (self[name].id if name == 'user_id' else self[name]) != value})
        self._follow_task(policy, quiet)

    def _follow_task(self, policy, quiet=False):
        """Satu tugas selama belum disetor. Penerima dan tenggatnya mengikuti kebijakan."""
        self.ensure_one()
        open_task = self.activity_search(TASK)
        if self.state != 'todo' or not policy.deposit_task or not self.user_id:
            if open_task and self.state == 'done':
                self.activity_feedback(TASK, feedback=self.env._('Sudah disetor.'))
            elif open_task:
                self.activity_unlink(TASK)
            return
        if open_task:
            if (open_task.user_id, open_task[:1].date_deadline) != (self.user_id, self.date_due):
                open_task.write({'user_id': self.user_id.id, 'date_deadline': self.date_due})
        elif not (quiet and self.date_due < fields.Date.context_today(self)):
            self.activity_schedule(TASK[0], user_id=self.user_id.id, date_deadline=self.date_due, summary=self.env._('Setor %s', self.display_name))

    # ------------------------------------------------------------------ tombol
    def _check_may_mark(self):
        self.check_access('write')
        self.ensure_one()

    def action_mark_deposited(self):
        """Jalan lain bila pembayarannya tidak dibukukan ke akun utangnya."""
        self._check_may_mark()
        if self.state != 'todo':
            raise UserError(self.env._('Setoran ini sudah selesai.'))
        if not (self.proof_number or '').strip():
            raise UserError(self.env._('Isi Nomor Bukti dulu, misalnya NTPN atau nomor pembayaran BPJS, lalu klik “Sudah Disetor”.'))
        today = fields.Date.context_today(self)
        self.sudo().write({'manual_amount': self.amount, 'paid_date': self.paid_date or today})
        self._settle(self.company_id)
        return True

    def action_unmark(self):
        self._check_may_mark()
        self.sudo().write({'manual_amount': 0.0, 'paid_date': False})
        self._settle(self.company_id)
        return True

    def action_export(self):
        """Tiga jumlahnya untuk semua yang boleh membuka rekap; rinciannya hanya bagi yang berhak atas slip gaji."""
        self.check_access('read')
        if not self:
            raise UserError(self.env._('Pilih dulu setoran yang mau diunduh.'))
        detailed = self.env.user.has_group('clickerp_payroll.group_payroll_user')
        out = io.BytesIO()
        book = xlsxwriter.Workbook(out, {'in_memory': True})
        bold, money, day = book.add_format({'bold': True, 'bg_color': '#E8EEF4', 'border': 1, 'text_wrap': True}), book.add_format({'num_format': '#,##0.00'}), book.add_format({'num_format': 'dd/mm/yyyy'})

        def fill(title, columns, rows):
            sheet = book.add_worksheet(title)
            for c, name in enumerate(columns):
                sheet.write_string(0, c, name, bold)
                sheet.set_column(c, c, 24)
            for r, row in enumerate(rows, start=1):
                for c, value in enumerate(row):
                    if isinstance(value, date):
                        sheet.write_datetime(r, c, value, day)
                    elif isinstance(value, float):
                        sheet.write_number(r, c, value, money)
                    else:       # nama dan nomor bukti tetap teks, supaya tidak dibaca sebagai rumus
                        sheet.write_string(r, c, value or '')
            sheet.freeze_panes(1, 0)

        states, deposits = dict(STATES), self.sorted(lambda d: (d.company_id.id, d.month, d.date_due, d.kind))
        fill('Setoran', ['Perusahaan', 'Bulan Gaji', 'Setoran', 'Bagian Perusahaan', 'Bagian Karyawan', 'Jumlah Setoran', 'Belum Disetor', 'Tenggat', 'Status', 'Tanggal Setor', 'Nomor Bukti'],
             [[d.company_id.name, d._month_label(), d._kind_label(), d.company_amount, d.employee_amount, d.amount, d.remaining, d.date_due, states[d.state], d.paid_date, d.proof_number] for d in deposits])
        if detailed:
            rows, people = [], self.env['hr.employee']
            for (company, month), group in deposits.grouped(lambda d: (d.company_id, d.month)).items():
                kinds = set(group.mapped('kind'))
                parts = self._slip_parts(self._month_slips(company, month))
                for employee, codes in sorted(parts.items(), key=lambda item: item[0].name or ''):
                    values = [codes.get(code, 0.0) if CODES[code][0] in kinds else 0.0 for code in CODES]
                    if any(values):
                        people |= employee
                        rows.append([group[0]._month_label(), employee.name, *values, sum(values)])
            names = {rule.code: rule.name for rule in self.env['hr.salary.rule'].search([('code', 'in', list(CODES))])}
            fill('Rincian per Karyawan', ['Bulan Gaji', 'Karyawan', *(names.get(code, code) for code in CODES), 'Jumlah'], rows)
            self.env['hcm.audit.log']._record('export_payroll', people, note=self.env._('Rekap Setoran %s', ', '.join(dict.fromkeys(d._month_label() for d in deposits)))[:200])
        book.close()
        name = f"Rekap Setoran {deposits[0]._month_label() if len(set(deposits.mapped('month'))) == 1 else ''}".strip() + '.xlsx'
        # Berkasnya milik pengunduhnya saja, bukan lampiran di setorannya: penerima tugas tidak boleh membaca rincian karyawan dari sana.
        file = self.env['hcm.deposit.export'].create({'file': BinaryBytes(out.getvalue(), name), 'file_name': name})
        return {'type': 'ir.actions.act_url', 'url': f'/web/content/hcm.deposit.export/{file.id}/file/{url_quote(name)}?download=true', 'target': 'self'}

    # ------------------------------------------------------------------ data sebelum fitur ini ada
    @api.model
    def _backfill(self):
        """Slip bulan ini dan bulan lalu yang sudah divalidasi. Yang lebih lama dianggap sudah diurus."""
        this = fields.Date.context_today(self).replace(day=1)
        months = [this - relativedelta(months=1), this]
        for company in self.env['res.company'].sudo().search([]):
            slips = self.env['hr.payslip'].browse()
            for month in months:
                slips |= self.sudo()._month_slips(company, month)
            if slips:
                slips._tag_entries()
                self._sync(company, months, quiet=True)


class HcmDepositLine(models.Model):
    _name = 'hcm.deposit.line'
    _description = 'Setoran per Karyawan'
    _order = 'deposit_id, id'

    deposit_id = fields.Many2one('hcm.deposit', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='deposit_id.company_id', store=True)
    currency_id = fields.Many2one(related='deposit_id.currency_id')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True)
    company_amount = fields.Monetary('Bagian Perusahaan')
    employee_amount = fields.Monetary('Bagian Karyawan')
    amount = fields.Monetary('Jumlah')


class HcmDepositExport(models.TransientModel):
    _name = 'hcm.deposit.export'
    _description = 'Unduhan Rekap Setoran'

    file = fields.Binary(attachment=False, required=True)
    file_name = fields.Char()


# ---------------------------------------------------------------------- slip dan jurnalnya
class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    def _deposit_months(self):
        return {slip.date_to.replace(day=1) for slip in self if slip.date_to}

    def _sync_deposits(self):
        for company, slips in self.sudo().grouped('company_id').items():
            self.env['hcm.deposit']._sync(company, slips._deposit_months())

    def action_validate(self):
        drafts = self.filtered(lambda s: s.state == 'draft')
        res = super().action_validate()
        drafts.filtered(lambda s: s.state == 'validated')._sync_deposits()
        return res

    def action_payslip_draft(self):
        res = super().action_payslip_draft()
        self._sync_deposits()
        return res

    def action_payslip_cancel(self):
        res = super().action_payslip_cancel()
        self._sync_deposits()
        return res

    def _payable_account(self, line):
        """Akun utang setoran untuk satu baris slip: iuran perusahaan di Akun Kredit, potongan karyawan (minus) di Akun Debit."""
        rule = line.salary_rule_id.with_company(self.company_id)
        return rule.account_credit_id if CODES[line.code][1] == 'company' else rule.account_debit_id

    def _move_line_vals(self, line, account, side, amount):
        vals = super()._move_line_vals(line, account, side, amount)
        if line.code in CODES and account == self._payable_account(line):
            vals['hcm_deposit_id'] = self.env['hcm.deposit'].sudo()._get(self.company_id, self.date_to.replace(day=1), CODES[line.code][0]).id
        return vals

    def _tag_entries(self):
        """Jurnal gaji yang dibuat sebelum rekapnya ada dikenali dari akun dan keterangannya."""
        for slip in self.filtered('move_id'):
            for line in slip.line_ids.filtered(lambda l: l.code in CODES and l.total):
                account = slip._payable_account(line)
                entry = slip.move_id.line_ids.filtered(lambda m, line=line, account=account: account and m.account_id == account and (m.name or '').startswith(f'{line.name} - '))
                entry.hcm_deposit_id = self.env['hcm.deposit'].sudo()._get(slip.company_id, slip.date_to.replace(day=1), CODES[line.code][0]) if entry else False


class HrPayslipRun(models.Model):
    _inherit = 'hr.payslip.run'

    deposit_count = fields.Integer('Setoran', compute='_compute_deposit_count')

    def _deposit_domain(self):
        months = self.slip_ids.filtered(lambda s: s.state in ('validated', 'paid'))._deposit_months()
        return [('company_id', 'in', self.company_id.ids), ('month', 'in', sorted(months))]

    @api.depends('slip_ids.state', 'slip_ids.date_to')
    def _compute_deposit_count(self):
        for run in self:
            run.deposit_count = self.env['hcm.deposit'].sudo().search_count(run._deposit_domain())

    def action_open_deposits(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_hcm_payroll.action_deposit'), 'domain': self._deposit_domain(), 'context': {}}


# ---------------------------------------------------------------------- pembukuan yang menutup setoran
class AccountMove(models.Model):
    _inherit = 'account.move'

    def _post(self, soft=True):
        posted = super()._post(soft)
        posted.line_ids._touch_deposits()
        return posted

    def button_draft(self):
        res = super().button_draft()
        self.line_ids._touch_deposits()
        return res

    def button_cancel(self):
        res = super().button_cancel()
        self.line_ids._touch_deposits()
        return res


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    hcm_deposit_id = fields.Many2one('hcm.deposit', 'Rekap Setoran', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _touch_deposits(self, accounts=None):
        """Hitung ulang setoran perusahaan yang akun utangnya tersentuh. Bagi semua entri lain ini hanya satu pencarian kecil."""
        accounts = accounts or self.sudo().account_id
        if accounts:
            for company in self.env['hcm.deposit'].sudo().search([('account_ids', 'in', accounts.ids)]).company_id:
                self.env['hcm.deposit']._settle(company)

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if posted := lines.filtered(lambda l: l.parent_state == 'posted'):
            posted._touch_deposits()
        return lines

    def write(self, vals):
        moved = self.filtered(lambda l: l.parent_state == 'posted') if {'account_id', 'balance', 'debit', 'credit', 'amount_currency'} & set(vals) else self.browse()
        before = moved.sudo().account_id
        res = super().write(vals)
        if moved:
            moved._touch_deposits(before | moved.sudo().account_id)
        return res

    def unlink(self):
        accounts = self.sudo().filtered(lambda l: l.parent_state == 'posted').account_id
        res = super().unlink()
        if accounts:
            self.browse()._touch_deposits(accounts)
        return res


class AccountPartialReconcile(models.Model):
    _inherit = 'account.partial.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        partials = super().create(vals_list)
        (partials.debit_move_id | partials.credit_move_id)._touch_deposits()
        return partials

    def unlink(self):
        accounts = (self.debit_move_id | self.credit_move_id).sudo().account_id
        res = super().unlink()
        if accounts:
            self.env['account.move.line']._touch_deposits(accounts)
        return res


# ---------------------------------------------------------------------- pengaturan
class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    deposit_health_day = fields.Integer('BPJS Kesehatan Paling Lambat Tanggal', default=10, required=True, tracking=True, help='Tanggal di bulan sesudah bulan gajinya, atau di bulan gajinya sendiri bila isian di bawahnya dinyalakan.')
    deposit_health_same_month = fields.Boolean('BPJS Kesehatan Dibayar di Bulan yang Sama', tracking=True,
                                               help='Nyalakan bila iuran bulan berjalan dibayar di bulan gajinya sendiri, misalnya iuran Juni paling lambat 10 Juni. Bila mati, tenggatnya di bulan berikutnya.')
    deposit_labor_day = fields.Integer('BPJS Ketenagakerjaan Paling Lambat Tanggal', default=15, required=True, tracking=True, help='Tanggal di bulan sesudah bulan gajinya.')
    deposit_tax_day = fields.Integer('PPh 21 Paling Lambat Tanggal', default=15, required=True, tracking=True, help='Tanggal di bulan sesudah bulan gajinya.')
    deposit_task = fields.Boolean('Beri Tugas Menyetor', default=True, tracking=True, help='Tugasnya muncul saat gaji divalidasi atau dikunci, dan selesai sendiri saat pembayarannya dibukukan.')
    deposit_user_id = fields.Many2one('res.users', 'Penerima Tugas Setoran', domain="[('share', '=', False)]", tracking=True,
                                      help='Kosong berarti seorang Akuntan di perusahaan ini. Ia melihat ketiga jumlahnya; rincian per karyawan hanya terbuka bagi petugas gaji.')
    deposit_now = fields.Char('Yang Sekarang Menerima Tugas', compute='_compute_deposit_now', compute_sudo=True)
    deposit_tolerance = fields.Monetary('Selisih Pembulatan yang Dianggap Lunas', default=1000, tracking=True, currency_field='company_currency_id')

    _deposit_numbers = models.Constraint('CHECK(deposit_health_day BETWEEN 1 AND 31 AND deposit_labor_day BETWEEN 1 AND 31 AND deposit_tax_day BETWEEN 1 AND 31 AND deposit_tolerance >= 0)',
                                         'Periksa tenggat setoran: tanggalnya antara 1 dan 31, dan selisih pembulatannya tidak boleh negatif.')

    def _deposit_receiver(self):
        """Orang yang dipilih, atau Akuntan yang bukan atasannya, atau Manajer SDM. Administrator sistem ditaruh terakhir."""
        self.ensure_one()
        policy = self.sudo()
        if policy._can_be_told(policy.deposit_user_id):
            return policy.deposit_user_id
        people = self.env.ref('account.group_account_user').sudo().all_user_ids.filtered(lambda u: policy._can_be_told(u) and policy.company_id in u.company_ids)
        return people.sorted(lambda u: (u.has_group('base.group_system'), u.has_group('account.group_account_manager'), u.id))[:1] or policy._hr_managers()[:1]

    @api.depends('deposit_user_id', 'company_id')
    def _compute_deposit_now(self):
        for policy in self:
            policy.deposit_now = policy._deposit_receiver().name or self.env._('Belum ada Akuntan atau Manajer SDM')

    def _summary_lines(self):
        _ = self.env._
        return super()._summary_lines() + [(_('Setoran BPJS dan PPh 21'), _(
            'BPJS Kesehatan tanggal %(health)s %(when)s, BPJS Ketenagakerjaan tanggal %(labor)s dan PPh 21 tanggal %(tax)s bulan berikutnya; %(who)s', health=self.deposit_health_day,
            when=_('bulan yang sama') if self.deposit_health_same_month else _('bulan berikutnya'), labor=self.deposit_labor_day,
            tax=self.deposit_tax_day, who=_('tugasnya ke %s', self.deposit_now) if self.deposit_task else _('tanpa tugas')))]

    def write(self, vals):
        res = super().write(vals)
        if any(name.startswith('deposit_') for name in vals):
            for policy in self:
                self.env['hcm.deposit']._settle(policy.company_id)
        return res
