from odoo import api, fields, models
from odoo.exceptions import UserError


class RentalStep(models.TransientModel):
    """Serahkan, terima kembali, atau tidak menagih hari tambahan."""
    _name = 'clickerp.rental.step'
    _description = 'Langkah Sewa'

    rental_id = fields.Many2one('clickerp.rental', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection([('out', 'Serahkan'), ('back', 'Terima kembali'), ('waive', 'Tidak ditagih')], required=True, readonly=True)
    day = fields.Date('Tanggal', default=lambda self: self.env.company._clickerp_local_day(), help='Ubah bila alatnya berpindah kemarin tetapi baru dicatat sekarang.')
    photo_ids = fields.Many2many('ir.attachment', string='Foto Alat')
    note = fields.Text('Catatan')
    damaged = fields.Boolean('Ada kerusakan')
    warning = fields.Char(compute='_compute_warning')

    @api.depends('rental_id', 'kind')
    def _compute_warning(self):
        for step in self:
            rental, texts = step.rental_id, []
            if step.kind == 'out':
                texts = [rental._deposit_missing(), rental.equipment_id._rental_calibration_text(rental.date_out, rental.date_back)]
            step.warning = ' '.join(text for text in texts if text) or False

    def action_confirm(self):
        self.ensure_one()
        _, rental, note = self.env._, self.rental_id, (self.note or '').strip()
        if self.kind == 'waive':
            if not note:
                raise UserError(_('Tulis alasan hari tambahannya tidak ditagih.'))
            rental._waive_late(note)
            return {'type': 'ir.actions.act_window_close'}
        company = rental.company_id
        if not self.day or self.day > company._clickerp_local_day():
            raise UserError(_('Isi tanggal penyerahannya. Tanggalnya tidak boleh di masa depan.'))
        if not self.photo_ids and self.env['clickerp.rental.rule']._for(company).photo_required:
            raise UserError(_('Lampirkan foto alatnya, supaya kondisinya bisa dibandingkan saat kembali.'))
        if self.kind == 'out':
            rental._hand_over(self.day, note, self.photo_ids)
        else:
            if self.day < rental.out_day:
                raise UserError(_('Alatnya baru diserahkan %s.', rental.out_day))
            if self.damaged and not note:
                raise UserError(_('Tulis kerusakannya di catatan.'))
            rental._take_back(self.day, note, self.photo_ids, self.damaged)
        return {'type': 'ir.actions.act_window_close'}


class RentalDeposit(models.TransientModel):
    _name = 'clickerp.rental.deposit'
    _description = 'Catat Deposit Masuk'

    rental_id = fields.Many2one('clickerp.rental', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='rental_id.company_id')
    currency_id = fields.Many2one(related='rental_id.currency_id')
    amount = fields.Monetary('Jumlah Diterima', compute='_compute_amount', store=True, readonly=False)
    day = fields.Date('Tanggal', default=lambda self: self.env.company._clickerp_local_day())
    journal_id = fields.Many2one('account.journal', 'Masuk ke', compute='_compute_journal_id', store=True, readonly=False, domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]")

    @api.depends('rental_id')
    def _compute_amount(self):
        for wizard in self:
            wizard.amount = wizard.rental_id.sudo().deposit

    @api.depends('rental_id')
    def _compute_journal_id(self):
        for wizard in self:
            wizard.journal_id = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', wizard.rental_id.company_id.id)], limit=1)

    def action_confirm(self):
        self.ensure_one()
        if not self.journal_id or not self.day:
            raise UserError(self.env._('Pilih rekening atau kas yang menerima depositnya, lalu isi tanggalnya.'))
        self.rental_id._receive_deposit(self.journal_id, self.day, self.amount)
        return {'type': 'ir.actions.act_window_close'}
