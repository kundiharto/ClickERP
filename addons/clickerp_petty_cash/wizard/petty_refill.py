from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import settings_error


class PettyRefill(models.TransientModel):
    _name = 'clickerp.petty.refill'
    _description = 'Isi Ulang Kas Kecil'

    journal_id = fields.Many2one('account.journal', 'Laci', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    amount = fields.Monetary('Uang yang Dimasukkan', compute='_compute_amount', store=True, readonly=False, help='Terisi sebesar yang sudah terpakai, menurut Isi Laci Penuh.')
    balance_after = fields.Monetary('Isi Laci Sesudahnya', compute='_compute_balance_after')

    @api.depends('journal_id')
    def _compute_currency_id(self):
        for wizard in self:
            wizard.currency_id = wizard.journal_id.currency_id or wizard.journal_id.company_id.currency_id

    @api.depends('journal_id')
    def _compute_amount(self):
        for wizard in self:
            limit = wizard.journal_id.petty_limit
            wizard.amount = max(limit - wizard.journal_id._petty_balance_now(), 0) if limit else 0

    @api.depends('amount', 'journal_id')
    def _compute_balance_after(self):
        for wizard in self:
            wizard.balance_after = (wizard.journal_id._petty_balance_now() if wizard.journal_id else 0) + wizard.amount

    def action_save(self):
        """Lawannya akun pemindahan uang, yang tertutup saat penarikannya muncul di mutasi bank."""
        self.ensure_one()
        if self.currency_id.compare_amounts(self.amount, 0) <= 0:
            raise UserError(self.env._('Isi jumlah uang yang dimasukkan ke laci.'))
        account = self.journal_id.company_id.transfer_account_id
        if not account:
            raise settings_error(self.env, self.env._('Akun Transfer Internal belum diisi. Isi di Pengaturan ▸ Penagihan ▸ Akun Bawaan.'),
                                 'account', button=self.env._('Buka Pengaturan'))
        self.journal_id._petty_record(self.date, self.env._('Isi ulang %s', self.journal_id.name), self.amount, account)
        return {'type': 'ir.actions.act_window_close'}
