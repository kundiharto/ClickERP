from odoo import api, models


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    @api.depends('journal_id.petty_direct', 'journal_id.default_account_id')
    def _compute_outstanding_account_id(self):
        """Uang tunai tidak menunggu mutasi bank: pembayarannya langsung mengurangi atau menambah akun kas. Akun yang dipilih sendiri di jurnal tetap menang."""
        super()._compute_outstanding_account_id()
        for payment in self.filtered(lambda p: p.journal_id.type == 'cash' and p.journal_id.petty_direct and not p.outstanding_account_id):
            payment.outstanding_account_id = payment.journal_id.default_account_id
