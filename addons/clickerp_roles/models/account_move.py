from odoo import api, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.depends_context('uid')
    def _compute_show_invoice_vendor_bill(self):
        """Isi Otomatis versi order pembelian sudah memuat tagihan lama juga; jangan tampilkan dua isian yang sama."""
        super()._compute_show_invoice_vendor_bill()
        if self.env.user.has_group('account.group_account_invoice'):
            self.show_invoice_vendor_bill = False
