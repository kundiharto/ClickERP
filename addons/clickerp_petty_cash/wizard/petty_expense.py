from odoo import api, fields, models
from odoo.exceptions import UserError

EXPENSES = ('expense', 'expense_other', 'expense_direct_cost', 'expense_depreciation')


class PettyExpense(models.TransientModel):
    _name = 'clickerp.petty.expense'
    _description = 'Catat Pengeluaran Kas Kecil'

    journal_id = fields.Many2one('account.journal', 'Laci', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='journal_id.company_id')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    purpose = fields.Char('Untuk Apa')
    amount = fields.Monetary('Jumlah')
    account_id = fields.Many2one('account.account', 'Jenis Biaya', compute='_compute_account_id', store=True, readonly=False,
                                 domain="[('account_type', 'in', ('expense', 'expense_other', 'expense_direct_cost')), ('company_ids', 'in', company_id)]",
                                 help='Terisi sendiri dari pengeluaran sebelumnya dengan keperluan yang sama.')
    receipt_ids = fields.Many2many('ir.attachment', string='Foto Bon', help='Tidak ada bonnya? Tetap bisa disimpan. Layar Kas Kecil menandainya “Belum ada”.')
    balance_after = fields.Monetary('Sisa di Laci', compute='_compute_balance_after')

    @api.depends('journal_id')
    def _compute_currency_id(self):
        for wizard in self:
            wizard.currency_id = wizard.journal_id.currency_id or wizard.journal_id.company_id.currency_id

    @api.depends('purpose', 'journal_id')
    def _compute_account_id(self):
        """Keperluan yang sama biasanya biaya yang sama. Yang sudah dipilih orangnya tidak ditimpa."""
        for wizard in self:
            if wizard.account_id or not wizard.purpose:
                continue
            last = self.env['account.move.line'].search([
                ('journal_id', '=', wizard.journal_id.id), ('parent_state', '=', 'posted'), ('balance', '>', 0),
                ('account_id.account_type', 'in', EXPENSES), ('account_id.active', '=', True), ('name', '=ilike', wizard.purpose.strip())], order='date desc, id desc', limit=1)
            wizard.account_id = last.account_id

    @api.depends('amount', 'journal_id')
    def _compute_balance_after(self):
        for wizard in self:
            wizard.balance_after = (wizard.journal_id._petty_balance_now() if wizard.journal_id else 0) - wizard.amount

    def _save(self):
        self.ensure_one()
        purpose = (self.purpose or '').strip()
        if not purpose or not self.account_id:
            raise UserError(self.env._('Isi keperluan dan jenis biayanya dulu.'))
        if self.currency_id.compare_amounts(self.amount, 0) <= 0:
            raise UserError(self.env._('Isi jumlah uang yang keluar.'))
        balance = self.journal_id._petty_balance_now()
        if self.currency_id.compare_amounts(self.amount, balance) > 0:
            raise UserError(self.env._('Menurut pembukuan, uang di laci tinggal %(b)s. Bila lacinya sudah diisi lagi, catat dulu lewat “Isi Ulang”.', b=self.currency_id.format(balance)))
        line = self.journal_id._petty_record(self.date, purpose, -self.amount, self.account_id)
        if self.receipt_ids:
            self.receipt_ids.write({'res_model': 'account.move', 'res_id': line.move_id.id})
        return line

    def action_save(self):
        self._save()
        return {'type': 'ir.actions.act_window_close'}

    def action_save_new(self):
        self._save()
        action = self.journal_id.action_petty_expense()
        action['context']['default_date'] = self.date
        return action
