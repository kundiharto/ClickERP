"""Penyetuju pembayaran: menurunkan nominal satu pembayaran, atau menunda sebagian pembayaran dalam batch. Penerima dan rekeningnya tidak pernah berubah dari sini."""
from odoo import models
from odoo.exceptions import UserError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def _has_write_off(self):
        """Selisih yang dihapus membuat angka jurnalnya saling terikat, jadi pembayarannya hanya disetujui atau ditolak."""
        return bool(self.move_id and self._seek_for_lines()[2])

    def _approval_adjust_items(self, content):
        if self._has_write_off():
            return []
        return [{'kind': 'amount', 'name': self.env._('Dibayar'), 'currency_id': self.currency_id.id, 'asked_amount': self.amount, 'ok_amount': self.amount}]

    def _approval_adjust_apply(self, request):
        payment, item = self.sudo(), request.item_ids[:1]
        if payment.state != 'draft' or payment._has_write_off() or payment.currency_id != item.currency_id or payment.currency_id.compare_amounts(payment.amount, item.asked_amount):
            raise UserError(self.env._('Pembayaran ini sudah berubah sejak diajukan. Tolak permintaan ini, lalu minta diajukan ulang.'))
        if payment.currency_id.compare_amounts(item.ok_amount, 0) <= 0:
            raise UserError(self.env._('Nominalnya harus lebih dari nol. Untuk tidak membayarnya, klik “Tolak”.'))
        payment.amount = item.ok_amount      # tagihannya terbayar sebagian; sisanya tetap terbuka


class BatchPayment(models.Model):
    _inherit = 'account.batch.payment'

    def _approval_adjust_items(self, content):
        if self.batch_type != 'outbound' or self.state != 'draft':
            return []
        return [{'kind': 'pick', 'sequence': index, 'source_id': payment.id, 'name': ' · '.join(filter(None, [payment.partner_id.display_name, payment.memo])), 'currency_id': payment.currency_id.id,
                 'asked_amount': payment.amount} for index, payment in enumerate(self.payment_ids, start=1)]

    def _approval_adjust_apply(self, request):
        batch, dropped = self.sudo(), request.item_ids.filtered(lambda item: not item.keep)
        payments = batch.payment_ids.filtered(lambda payment: payment.id in dropped.mapped('source_id'))
        if batch.state != 'draft' or len(payments) != len(dropped):
            raise UserError(self.env._('Isi batch ini sudah berubah sejak diajukan. Tolak permintaan ini, lalu minta diajukan ulang.'))
        if payments == batch.payment_ids:
            raise UserError(self.env._('Semua pembayarannya Anda tunda. Untuk tidak membayar satu pun, klik “Tolak”.'))
        payments.batch_payment_id = False
        for payment in payments:
            payment.message_post(body=self.env._('Ditunda dari batch %(batch)s oleh %(user)s. Ajukan lagi saat akan dibayar.', batch=batch.name, user=self.env.user.name),
                                 author_id=self.env.user.partner_id.id, partner_ids=request.request_owner_id.partner_id.ids)
