from odoo import models
from odoo.exceptions import UserError

from .payment import COVERED, FREE


class AccountBatchPayment(models.Model):
    _inherit = 'account.batch.payment'

    def _approval_required(self):
        return super()._approval_required() and not self._approved_one_by_one()

    def _approved_one_by_one(self):
        """Semua isinya sudah disetujui lewat jalurnya sendiri: pay run, pengembalian dana, kasbon, atau permintaan per pembayaran."""
        batch = self.sudo()
        if batch.batch_type != 'outbound' or not batch.payment_ids:
            return False
        return all(payment._approval_covered() or (payment._approval_gate() and payment._approval_covers(payment._approval_content())) for payment in batch.payment_ids)

    def validate_batch(self):
        """Draf yang ikut disetujui bersama batch-nya dibukukan di sini, tepat sebelum dikirim ke bank."""
        for batch in self.filtered(lambda b: b.batch_type == 'outbound' and b.state == 'draft'):
            waiting = batch.payment_ids.filtered(lambda payment: payment._approval_applicable())
            if waiting:
                batch._approval_check()
                waiting.action_post()
            lost = batch.payment_ids._controlled().filtered(lambda payment: payment.move_id.state != 'posted')
            if lost:
                raise UserError(self.env._('Pembayaran ini belum punya jurnal yang diposting: %s. Kembalikan ke draf, lalu konfirmasi lagi.', ', '.join(lost.mapped('display_name'))))
            batch._fill_bank_accounts() if batch.export_format else None
            batch.payment_ids._check_payee()
            for payment in batch.payment_ids:
                payment._check_journal(payment.move_id)
        return super().validate_batch()

    def _fill_bank_accounts(self):
        # Hanya mengisi yang kosong dengan satu-satunya rekening penerima
        return super(AccountBatchPayment, self.with_context(payment_free=FREE))._fill_bank_accounts()


class PayslipRun(models.Model):
    _inherit = 'hr.payslip.run'

    def _salary_approved(self):
        return bool(self._approval_gate()) and self._approval_state() == 'approved' and not self._approval_changes()

    def _post_salary_payment(self, payment):
        """Gaji yang pay run-nya sudah disetujui tidak diminta lagi. Selain itu pembayarannya tetap draf dan disetujui bersama batch gajinya."""
        if self._salary_approved():
            accounts = payment.commercial_partner_id.bank_ids.filtered(lambda bank: bank.company_id in (bank.company_id.browse(), payment.company_id))
            if not payment.partner_bank_id and len(accounts) == 1:
                payment.partner_bank_id = accounts
            payment.sudo().approval_seal = payment._seal()
            payment = payment.with_context(payment_covered=COVERED)
        elif payment._approval_required():
            return None
        return super()._post_salary_payment(payment)
