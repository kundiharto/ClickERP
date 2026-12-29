from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class HcmCommissionSplit(models.Model):
    """Hanya dibuat bila sebuah faktur dikerjakan lebih dari satu orang. Tanpa ini komisinya penuh untuk penjual di fakturnya."""
    _name = 'hcm.commission.split'
    _description = 'Pembagian Komisi'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'invoice_id'

    invoice_id = fields.Many2one('account.move', 'Faktur', required=True, index=True, ondelete='cascade', domain="[('move_type', '=', 'out_invoice'), ('state', '=', 'posted')]")
    company_id = fields.Many2one(related='invoice_id.company_id', store=True, index=True)
    partner_id = fields.Many2one(related='invoice_id.commercial_partner_id', string='Pelanggan')
    line_ids = fields.One2many('hcm.commission.split.line', 'split_id', 'Pembagian', copy=True)
    total = fields.Float('Jumlah (%)', compute='_compute_total')
    is_locked = fields.Boolean('Sudah Terkunci', compute='_compute_is_locked')

    _one = models.Constraint('unique(invoice_id)', 'Faktur ini sudah punya pembagian komisi.')

    @api.depends('line_ids.percent')
    def _compute_total(self):
        for split in self:
            split.total = sum(split.line_ids.mapped('percent'))

    def _compute_is_locked(self):
        used = self.env['hcm.commission.entry'].sudo().search([('source_invoice_id', 'in', self.invoice_id.ids), ('period_id.state', '!=', 'draft')]).source_invoice_id
        for split in self:
            split.is_locked = split.invoice_id in used

    @api.onchange('invoice_id')
    def _onchange_invoice_id(self):
        if self.invoice_id and not self.line_ids:
            seller = self.env['hcm.commission.period']._seller(self.invoice_id.sold_by_user_id or self.invoice_id.invoice_user_id, self.invoice_id.company_id)
            if seller:
                self.line_ids = [(0, 0, {'employee_id': seller.id, 'percent': 100})]

    @api.constrains('line_ids')
    def _check_total(self):
        for split in self:
            if float_compare(split.total, 100, precision_digits=2) != 0:
                raise ValidationError(self.env._('Pembagiannya harus berjumlah 100%%. Sekarang %g%%.', split.total))

    def write(self, vals):
        if {'invoice_id', 'line_ids'} & set(vals):
            self._check_open()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_open(self):
        self._check_open()

    def _check_open(self):
        if self.filtered('is_locked'):
            raise UserError(self.env._('Komisi faktur ini sudah diperiksa atau terkunci, jadi pembagiannya tidak bisa diubah. Selisihnya dicatat sebagai penyesuaian di periode berikutnya.'))


class HcmCommissionSplitLine(models.Model):
    _name = 'hcm.commission.split.line'
    _description = 'Bagian Komisi'

    split_id = fields.Many2one('hcm.commission.split', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True)
    percent = fields.Float('Bagian (%)', required=True)

    _once = models.Constraint('unique(split_id, employee_id)', 'Karyawan yang sama cukup satu baris.')
    _percent = models.Constraint('CHECK(percent > 0 AND percent <= 100)', 'Bagian antara 0 dan 100 persen.')

    def write(self, vals):
        self.split_id._check_open()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_open(self):
        self.split_id._check_open()
