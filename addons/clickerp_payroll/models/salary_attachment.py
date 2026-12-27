from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date, formatLang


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
        """Penyesuaian berulang yang menurut tanggalnya harus ada (atau tidak ada) di slip yang sudah divalidasi. Jumlah yang diubah
        dianggap berlaku mulai sekarang, jadi slip bulan yang sudah lewat tidak ditandai hanya karena jumlahnya berbeda.
        Yang satu kali tidak perlu ditandai: ia, atau sisanya, ikut slip berikutnya."""
        today = fields.Date.context_today(self)
        for att in self:
            source = f'attachment:{att.id}'
            slips = self.env['hr.payslip'].sudo().search([('employee_id', '=', att.employee_id.id), ('state', 'in', ('validated', 'paid')), ('refund_of_id', '=', False)])._not_reversed()
            for slip in slips.filtered(lambda s: s.struct_id == att.salary_rule_id.struct_id or att in s.input_line_ids.attachment_id):
                inputs = slip.input_line_ids.filtered(lambda i: i.attachment_id == att)
                if not (att.is_recurring and (att.state == 'open' or inputs)):
                    slip._forget_change(source)
                    continue
                due = att.date_start <= slip.date_to and (not att.date_end or att.date_end >= slip.date_from) and slip.struct_id == att.salary_rule_id.struct_id
                old, new = sum(inputs.mapped('amount')), att.amount if due else 0.0
                if due == bool(inputs) and (slip.date_to < today or slip.currency_id.is_zero(new - old)):
                    slip._forget_change(source)
                    continue
                money = lambda value: formatLang(self.env, value, currency_obj=slip.currency_id)
                slip._note_change(source, self.env._('Penyesuaian “%(name)s” berubah: untuk periode ini sekarang %(new)s, sedangkan di slip %(old)s.',
                                                     name=att.description or att.salary_rule_id.name, new=money(new), old=money(old)))

    def unlink(self):
        """Isi slip draf yang berasal dari penyesuaian ini ikut dibuang; bila tidak, ia tertinggal seperti input yang diketik orang dan tetap dibayar."""
        inputs = self.env['hr.payslip.input'].sudo().search([('attachment_id', 'in', self.ids)])
        if used := inputs.filtered(lambda i: i.payslip_id.state in ('validated', 'paid')):
            raise UserError(self.env._('Penyesuaian “%(name)s” sudah dipakai di slip %(slip)s, jadi tidak bisa dihapus. Klik “Selesai” supaya tidak ikut slip berikutnya.',
                                       name=used[0].attachment_id.description or used[0].attachment_id.salary_rule_id.name, slip=used[0].payslip_id.name))
        gone = [(att.employee_id, self.env._('Dihapus manual: Penyesuaian %(name)s (%(amount)s, mulai %(date)s)', name=' - '.join(filter(None, [att.salary_rule_id.name, att.description])),
                                             amount=formatLang(self.env, att.amount, currency_obj=att.currency_id), date=format_date(self.env, att.date_start))) for att in self.sudo()]
        for slip, rows in inputs.grouped('payslip_id').items():
            names = ', '.join(rows.salary_rule_id.mapped('name'))
            rows.unlink()       # tercatat di riwayat slipnya
            if slip.state == 'draft' and slip.line_ids:
                slip._note_change('deleted', self.env._('Penyesuaian %s sudah dihapus.', names))
        result = super().unlink()
        for employee, body in gone:                         # catatan milik penyesuaiannya ikut terhapus, jadi jejaknya disimpan di karyawannya
            employee._message_log(body=body)
        return result
