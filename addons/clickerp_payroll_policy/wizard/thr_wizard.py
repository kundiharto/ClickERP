from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date

from ..models.thr import THR_CODE


class HrThrWizard(models.TransientModel):
    _name = 'hr.thr.wizard'
    _description = 'Siapkan THR'

    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    holiday_date = fields.Date('Tanggal Hari Raya', required=True, default=lambda s: s.env['hr.thr.policy']._for(s.env.company).next_holiday)
    date_start = fields.Date('Ikut Slip Gaji Mulai', compute='_compute_date_start', store=True, readonly=False,
                             help='THR masuk ke slip gaji pertama yang periodenya mencakup atau sesudah tanggal ini.')
    deadline = fields.Date('Dibayar Paling Lambat', compute='_compute_deadline')
    pay_note = fields.Text(compute='_compute_pay_note')
    line_ids = fields.One2many('hr.thr.wizard.line', 'wizard_id', string='Karyawan', compute='_compute_line_ids', store=True, readonly=False)
    total = fields.Monetary('Jumlah THR', compute='_compute_total')
    summary = fields.Char(compute='_compute_total')

    def _policy(self):
        return self.env['hr.thr.policy']._for(self.company_id or self.env.company)

    @api.depends('holiday_date')
    def _compute_deadline(self):
        for wizard in self:
            wizard.deadline = wizard.holiday_date and wizard.holiday_date - timedelta(days=wizard._policy().deadline_days)

    @api.depends('holiday_date')
    def _compute_date_start(self):
        """Gaji bulanan dibayar di akhir bulan, jadi yang dipilih adalah bulan terakhir yang gajiannya masih sebelum batas."""
        today = fields.Date.context_today(self)
        for wizard in self:
            if not wizard.deadline:
                wizard.date_start = False
                continue
            month = (wizard.deadline + timedelta(days=1)).replace(day=1) - relativedelta(months=1)
            wizard.date_start = max(month, today.replace(day=1)) if wizard.holiday_date >= today else month

    @api.depends('date_start', 'deadline')
    def _compute_pay_note(self):
        for wizard in self:
            wizard.pay_note = False
            if not wizard.date_start or not wizard.deadline:
                continue
            _, notes = self.env._, []
            first = wizard.date_start.replace(day=1)
            last = first + relativedelta(months=1, days=-1)
            month = format_date(self.env, last, date_format='MMMM yyyy')
            done = self.env['hr.payslip'].sudo().search([('company_id', '=', wizard.company_id.id), ('state', 'in', ('validated', 'paid')), ('refund_of_id', '=', False),
                                                         ('date_from', '<=', last), ('date_to', '>=', wizard.date_start)])._not_reversed().employee_id
            if done:
                notes.append(_('Slip gaji %(month)s sudah disahkan untuk %(count)s karyawan, jadi THR mereka baru ikut slip sesudahnya.', month=month, count=len(done)))
            if last > wizard.deadline:
                notes.append(_('Akhir bulan %(month)s sudah lewat dari batas pembayaran. Pastikan slip yang memuat THR dibayar paling lambat %(date)s.',
                               month=month, date=format_date(self.env, wizard.deadline)))
            wizard.pay_note = '\n'.join(notes) or False

    @api.depends('holiday_date', 'company_id')
    def _compute_line_ids(self):
        for wizard in self:
            rows = wizard._policy()._propose(wizard.holiday_date) if wizard.holiday_date else []
            wizard.line_ids = [fields.Command.clear(), *(fields.Command.create(row) for row in rows)]

    @api.depends('line_ids.included', 'line_ids.amount', 'line_ids.status')
    def _compute_total(self):
        for wizard in self:
            chosen = wizard.line_ids.filtered('included')
            wizard.total = sum(chosen.mapped('amount'))
            count = lambda status: len(wizard.line_ids.filtered(lambda l: l.status == status and not l.included))
            parts = [(len(chosen), self.env._('%s orang dibuatkan THR')), (count('check'), self.env._('%s perlu diperiksa')), (count('none'), self.env._('%s belum berhak')), (count('have'), self.env._('%s sudah punya'))]
            wizard.summary = ', '.join(text % number for number, text in parts if number) or self.env._('Belum ada karyawan yang kontraknya berlaku pada tanggal itu')

    def action_create(self):
        self.ensure_one()
        chosen = self.line_ids.filtered('included')
        if not chosen:
            raise UserError(self.env._('Belum ada karyawan yang dicentang.'))
        if empty := chosen.filtered(lambda l: l.amount <= 0):
            raise UserError(self.env._('Isi dulu jumlah THR untuk: %s.', ', '.join(empty.employee_id.mapped('name'))))
        if foreign := chosen.employee_id.sudo().filtered(lambda e: e.company_id != self.company_id):
            raise UserError(self.env._('Bukan karyawan perusahaan ini: %s.', ', '.join(foreign.mapped('name'))))
        if already := self.env['hr.thr.policy']._existing(chosen.employee_id, self.holiday_date):      # bisa saja baru dibuat orang lain sejak jendela ini dibuka
            raise UserError(self.env._('Sudah punya THR untuk tahun ini: %s.', ', '.join(employee.name for employee in already)))
        policy = self._policy()
        name = self.env._('THR %(name)s %(date)s', name=policy.holiday_name, date=format_date(self.env, self.holiday_date))
        rows = []
        for line in chosen:
            versions = line.employee_id.sudo()._get_versions_with_contract_overlap_with_period(self.holiday_date - timedelta(days=policy.leaver_days), self.holiday_date)
            rule = versions[-1:].structure_type_id.default_struct_id.rule_ids.filtered(lambda r: r.code == THR_CODE and r.active and r.input_usage in ('employee', 'both'))[:1]
            if not rule:
                raise UserError(self.env._('Struktur gaji %s belum punya aturan THR.', line.employee_id.name))
            rows.append({'employee_id': line.employee_id.id, 'company_id': self.company_id.id, 'salary_rule_id': rule.id, 'amount': line.amount, 'date_start': self.date_start, 'is_recurring': False,
                         'thr_date': self.holiday_date, 'description': f'{name}, {self.env._("masa kerja %s", line.service)}' if line.service else name})
        self.env['hr.salary.attachment'].create(rows)
        if policy._origin and not policy._waiting():
            policy._close_reminder()
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': 'hr.salary.attachment', 'view_mode': 'list,form', 'domain': [('thr_date', '=', self.holiday_date), ('company_id', '=', self.company_id.id)]}


class HrThrWizardLine(models.TransientModel):
    _name = 'hr.thr.wizard.line'
    _description = 'Usulan THR'

    wizard_id = fields.Many2one('hr.thr.wizard', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='wizard_id.currency_id')
    included = fields.Boolean('Buat')
    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True)
    status = fields.Selection([('ok', 'Berhak'), ('check', 'Perlu diperiksa'), ('none', 'Belum berhak'), ('have', 'Sudah punya')], string='Keadaan', default='ok', required=True)
    date_join = fields.Date('Mulai Bekerja')
    service = fields.Char('Masa Kerja')
    base = fields.Monetary('Upah Sebulan')
    amount = fields.Monetary('THR')
    note = fields.Char('Catatan')
