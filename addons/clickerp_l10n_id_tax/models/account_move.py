from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .res_partner import digits


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    clickerp_tax_object_id = fields.Many2one(
        'clickerp.tax.object', 'Objek Pajak PPh', index='btree_not_null', copy=True,
        help='Pilih bila baris tagihan vendor ini dipotong PPh (21/22/23/4(2)). Saat tagihan diposting, utang pajak dan bukti potong dibuat otomatis.')


class AccountMove(models.Model):
    _inherit = 'account.move'

    clickerp_fp_number = fields.Char('No. Seri Faktur Pajak', copy=False, index='btree_not_null',
                                     help='Nomor Faktur Pajak (keluaran: dari Coretax; masukan: dari faktur penjual). Tanda baca diabaikan.')
    clickerp_fp_date = fields.Date('Tanggal Faktur Pajak', copy=False,
                                   help='Menentukan Masa PPN. Kosong = tanggal pencatatan tagihan.')
    clickerp_credit_status = fields.Selection(
        [('creditable', 'Dapat dikreditkan'), ('not_creditable', 'Tidak dapat dikreditkan')], 'Kredit Pajak Masukan',
        default='creditable', copy=False, tracking=True,
        help='Hanya berlaku untuk PPN masukan. Tidak dapat dikreditkan mis. faktur tanpa/cacat, perolehan untuk kegiatan tidak kena pajak, '
             'atau pengeluaran pasal 9 ayat (8) UU PPN. Tidak ikut mengurangi PPN keluaran.')
    clickerp_credit_reason = fields.Char('Alasan Tidak Dikreditkan', copy=False)
    clickerp_withholding_ids = fields.One2many('clickerp.tax.withholding', 'move_id', 'Bukti Potong')
    clickerp_withholding_count = fields.Integer(compute='_compute_clickerp_withholding_count')

    @api.depends('clickerp_withholding_ids.state')
    def _compute_clickerp_withholding_count(self):
        for m in self:
            m.clickerp_withholding_count = len(m.clickerp_withholding_ids.filtered(lambda w: w.state != 'cancel'))

    @api.constrains('clickerp_fp_number')
    def _check_clickerp_fp_number(self):
        for m in self:
            if m.clickerp_fp_number and not 13 <= len(digits(m.clickerp_fp_number)) <= 17:
                raise ValidationError(self.env._('Nomor seri Faktur Pajak harus 13–17 digit (diisi: %s).', m.clickerp_fp_number))

    def action_view_withholdings(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bukti Potong'), 'res_model': 'clickerp.tax.withholding',
                'view_mode': 'list,form', 'domain': [('move_id', '=', self.id)]}

    # ------------------------------------------------------------------ pemotongan otomatis
    def _post(self, soft=True):
        posted = super()._post(soft)
        for move in posted.filtered(lambda m: m.move_type == 'in_invoice'):
            move._clickerp_create_withholdings()
        return posted

    def _clickerp_create_withholdings(self):
        """Buat bukti potong (draf) + jurnal utang pajak per objek pajak. Idempoten: lewati bila sudah ada yang aktif."""
        self.ensure_one()
        lines = self.line_ids.filtered(lambda l: l.display_type == 'product' and l.clickerp_tax_object_id)
        if not lines:
            return
        existing = self.clickerp_withholding_ids.filtered(lambda w: w.state != 'cancel')
        if existing:
            return
        Withholding = self.env['clickerp.tax.withholding']
        for obj in lines.clickerp_tax_object_id:
            gross = sum(lines.filtered(lambda l: l.clickerp_tax_object_id == obj).mapped('balance'))
            Withholding._create_from_bill(self, obj, gross)

    def button_draft(self):
        for move in self:
            issued = move.clickerp_withholding_ids.filtered(lambda w: w.state == 'issued')
            if issued:
                raise UserError(self.env._('Tagihan %(m)s punya bukti potong yang sudah diterbitkan (%(n)s). Batalkan bukti potong lebih dulu.',
                                           m=move.display_name, n=', '.join(issued.mapped('name'))))
            move.clickerp_withholding_ids.filtered(lambda w: w.state == 'draft').action_cancel()
        return super().button_draft()
