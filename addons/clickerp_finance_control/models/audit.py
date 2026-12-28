"""Dokumen pembayaran ikut dalam jejak audit bawaan, yang semula hanya memuat jurnalnya."""
from odoo import models

from odoo.addons.account.models.mail_message import DOMAINS

PAYMENT = 'account.payment'
DOMAINS[PAYMENT] = lambda rec, operator, value: [('move_id.posted_before', '=', True), ('company_id.restrictive_audit_trail', operator, value)]


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def action_cancel(self):
        """Inti menghapus jurnal yang sudah dikembalikan ke draf. Selama riwayatnya tidak boleh dihapus, jurnal itu dibatalkan saja."""
        kept = self.filtered(lambda payment: payment.move_id.state == 'draft' and payment.move_id.posted_before and payment.company_id.restrictive_audit_trail)
        if kept:
            kept._check_not_at_bank()
            kept.state = 'canceled'
            kept.move_id.button_cancel()
        return super(AccountPayment, self - kept).action_cancel() if self - kept else None
