from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError


class _Undo(Exception):
    """Membatalkan slip percobaan beserta semua yang ikut dibuatnya."""


class HrPayrollPolicyTrial(models.TransientModel):
    _name = 'hr.payroll.policy.trial'
    _description = 'Coba Hitung Kebijakan Penggajian'

    policy_id = fields.Many2one('hr.payroll.policy', string='Kebijakan', required=True, readonly=True)
    company_id = fields.Many2one(related='policy_id.company_id')
    currency_id = fields.Many2one(related='policy_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, domain="[('company_id', '=', company_id)]")
    month = fields.Date('Bulan', required=True, default=lambda s: fields.Date.context_today(s).replace(day=1) - relativedelta(months=1), help='Tanggal berapa pun di bulan yang dicoba.')
    done = fields.Boolean()
    summary = fields.Text('Kehadiran dan Lembur', readonly=True)
    warning = fields.Text('Perlu Diperiksa', readonly=True)
    net_now = fields.Monetary('Gaji Bersih Sekarang', readonly=True)
    net_trial = fields.Monetary('Dengan Kebijakan Ini', readonly=True)
    difference = fields.Monetary('Selisih', readonly=True)
    line_ids = fields.One2many('hr.payroll.policy.trial.line', 'trial_id', string='Perbandingan', readonly=True)
    day_ids = fields.One2many('hr.payroll.policy.trial.day', 'trial_id', string='Per Hari', readonly=True)

    @api.onchange('employee_id', 'month')
    def _onchange_inputs(self):
        self.done = False

    def _simulate(self, **context):
        """Hitung satu slip sungguhan lalu batalkan, supaya pajak dan BPJS-nya ikut benar dan tidak ada yang tersimpan."""
        first = self.month.replace(day=1)
        result = {}
        try:
            with self.env.cr.savepoint():
                Slip = self.env['hr.payslip'].with_context(clickerp_policy_ignore_counted=True, tracking_disable=True, mail_create_nolog=True, **context)
                slip = Slip.create({'employee_id': self.employee_id.id, 'company_id': self.company_id.id, 'date_from': first, 'date_to': first + relativedelta(months=1, days=-1)})
                slip._attach_default_inputs()
                slip.action_compute_sheet()
                result = {
                    'net': slip.net_wage, 'summary': slip.policy_note, 'warning': slip.policy_warning,
                    'lines': {line.code: (line.sequence, line.name, line.total) for line in slip.line_ids if line.appears_on_payslip != 'never'},
                    'days': [{name: day[name] for name in ('date', 'day_kind', 'arrival', 'attended_hours', 'overtime_hours', 'overtime_weighted', 'overtime_amount', 'late_minutes',
                                                          'late_amount', 'absence_days', 'absence_amount', 'allowance_amount', 'note')} for day in slip.policy_day_ids]}
                raise _Undo
        except _Undo:
            self.env.invalidate_all()
        return result

    def action_calculate(self):
        self.ensure_one()
        if self.month.replace(day=1) > fields.Date.context_today(self):
            raise UserError(self.env._('Pilih bulan yang sudah berjalan, supaya ada absensi yang bisa dihitung.'))
        # Kehadiran hanya dibaca. Perusahaan lain tidak ikut tersentuh karena slipnya dibuat di perusahaan kebijakan ini.
        now, trial = self._simulate(), self._simulate(clickerp_policy_trial=self.policy_id.id)
        lines = []
        for code in sorted(now['lines'].keys() | trial['lines'].keys(), key=lambda c: (trial['lines'].get(c) or now['lines'].get(c))[0]):
            before, after = now['lines'].get(code, (0, '', 0.0)), trial['lines'].get(code, (0, '', 0.0))
            lines.append(Command.create({'name': after[1] or before[1], 'amount_now': before[2], 'amount_trial': after[2], 'difference': after[2] - before[2], 'is_total': code in ('GROSS', 'NET')}))
        self.write({
            'done': True, 'summary': trial['summary'], 'warning': trial['warning'], 'net_now': now['net'], 'net_trial': trial['net'], 'difference': trial['net'] - now['net'],
            'line_ids': [Command.clear(), *lines], 'day_ids': [Command.clear(), *(Command.create(day) for day in trial['days'])]})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new', 'name': self.env._('Coba Hitung')}


class HrPayrollPolicyTrialLine(models.TransientModel):
    _name = 'hr.payroll.policy.trial.line'
    _description = 'Perbandingan Coba Hitung'

    trial_id = fields.Many2one('hr.payroll.policy.trial', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='trial_id.currency_id')
    name = fields.Char('Rincian')
    amount_now = fields.Monetary('Sekarang')
    amount_trial = fields.Monetary('Dengan Kebijakan Ini')
    difference = fields.Monetary('Selisih')
    is_total = fields.Boolean()


class HrPayrollPolicyTrialDay(models.TransientModel):
    _name = 'hr.payroll.policy.trial.day'
    _description = 'Hari pada Coba Hitung'
    _order = 'date'

    trial_id = fields.Many2one('hr.payroll.policy.trial', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='trial_id.currency_id')
    date = fields.Date('Tanggal')
    day_kind = fields.Selection([('workday', 'Hari Kerja'), ('rest', 'Hari Istirahat Mingguan'), ('holiday', 'Hari Libur')], string='Hari')
    arrival = fields.Char('Masuk')
    attended_hours = fields.Float('Jam Hadir')
    overtime_hours = fields.Float('Jam Lembur')
    overtime_weighted = fields.Float('Setelah Pengali')
    overtime_amount = fields.Monetary('Upah Lembur')
    late_minutes = fields.Integer('Menit Terlambat')
    late_amount = fields.Monetary('Potongan Terlambat')
    absence_days = fields.Float('Tidak Hadir')
    absence_amount = fields.Monetary('Potongan Tidak Hadir')
    allowance_amount = fields.Monetary('Uang Harian')
    note = fields.Char('Keterangan')
