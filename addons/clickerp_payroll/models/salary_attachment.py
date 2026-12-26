from odoo import api, fields, models
from odoo.exceptions import UserError


class HrSalaryAttachment(models.Model):
    _name = 'hr.salary.attachment'
    _description = 'Penyesuaian Slip Gaji'
    _inherit = ['mail.thread']
    _order = 'date_start desc, id desc'

    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', default=lambda s: s.env.company, required=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    salary_rule_id = fields.Many2one(
        'hr.salary.rule', string='Aturan Gaji', required=True,
        domain="[('input_usage', 'in', ('employee', 'both'))]", tracking=True)
    description = fields.Char('Deskripsi Slip Gaji', help='Alasan atau referensi, misalnya nomor putusan pengadilan.')
    amount = fields.Monetary('Jumlah', required=True, tracking=True)
    date_start = fields.Date('Tanggal Mulai', required=True, default=fields.Date.context_today, tracking=True)
    is_recurring = fields.Boolean('Berulang', tracking=True,
                                  help='Kosong: satu kali, diterapkan pada slip gaji berikutnya saja.')
    date_end = fields.Date('Sampai', tracking=True,
                           help='Untuk penyesuaian berulang; kosong berarti sampai kontrak berakhir.')
    paid_amount = fields.Monetary('Jumlah Dibayar', readonly=True, default=0.0)
    remaining_amount = fields.Monetary('Sisa', compute='_compute_remaining', store=True)
    state = fields.Selection([('open', 'Berjalan'), ('close', 'Selesai')], string='Status', default='open', required=True, tracking=True)
    payslip_ids = fields.Many2many('hr.payslip', compute='_compute_payslips', string='Slip Gaji')
    payslip_count = fields.Integer(compute='_compute_payslips')

    @api.depends('amount', 'paid_amount')
    def _compute_remaining(self):
        for att in self:
            att.remaining_amount = max(att.amount - att.paid_amount, 0.0)

    def _compute_payslips(self):
        for att in self:
            slips = self.env['hr.payslip.input'].search([('attachment_id', '=', att.id)]).payslip_id
            att.payslip_ids = slips
            att.payslip_count = len(slips)

    @api.model
    def _get_applicable(self, employee, date_from, date_to):
        atts = self.search([('employee_id', '=', employee.id), ('state', '=', 'open'), ('date_start', '<=', date_to)])
        return atts.filtered(lambda a: not a.is_recurring or not a.date_end or a.date_end >= date_from)

    def _mark_paid(self, slip):
        for att in self:
            if not att.is_recurring:
                inp = slip.input_line_ids.filtered(lambda i: i.attachment_id == att)
                att.paid_amount += sum(inp.mapped('amount'))
                if att.remaining_amount <= 0:
                    att.state = 'close'
            elif att.date_end and att.date_end <= slip.date_to:
                att.state = 'close'

    def _give_back(self, slip):
        """Kebalikan _mark_paid: penyesuaian yang selesai lewat slip ini berjalan lagi, supaya terhitung di slip penggantinya."""
        for att in self:
            if not att.is_recurring:
                inp = slip.input_line_ids.filtered(lambda i: i.attachment_id == att)
                att.paid_amount = max(att.paid_amount - sum(inp.mapped('amount')), 0.0)
                if att.remaining_amount > 0:
                    att.state = 'open'
            elif att.date_end and att.date_end <= slip.date_to:
                att.state = 'open'

    def action_done(self):
        self.state = 'close'

    def action_running(self):
        self.state = 'open'

    def action_open_payslips(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Slip Gaji'), 'res_model': 'hr.payslip',
                'view_mode': 'list,form', 'domain': [('id', 'in', self.payslip_ids.ids)]}

    def write(self, vals):
        res = super().write(vals)
        if {'amount', 'state', 'date_start', 'date_end', 'is_recurring', 'salary_rule_id'} & set(vals):
            self._flag_draft_payslips()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._flag_draft_payslips()
        return recs

    def _flag_draft_payslips(self):
        for att in self:
            slips = self.env['hr.payslip'].sudo().search([
                ('employee_id', '=', att.employee_id.id), ('state', 'in', ('validated', 'paid')),
                ('date_from', '<=', att.date_end or att.date_start), ('date_to', '>=', att.date_start)])
            for s in slips:
                s.message_post(body=self.env._('Penyesuaian "%s" berubah setelah slip gaji ini divalidasi.', att.salary_rule_id.name))
