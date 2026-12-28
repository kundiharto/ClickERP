from odoo import models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def _create_payments(self):
        self._check_waiting_payment()
        self._check_write_off()
        return super()._create_payments()

    def _check_write_off(self):
        """Sisa faktur yang dihapus lewat selisih pembayaran sama dengan nota kredit."""
        if self.payment_type != 'inbound' or self.payment_difference_handling != 'reconcile' or self.writeoff_is_exchange_account or self.early_payment_discount_mode:
            return
        gate = self.env['account.move'].new({'move_type': 'out_refund', 'company_id': self.company_id.id})._approval_gate()
        gone = abs(self.currency_id._convert(self.payment_difference, self.company_id.currency_id, self.company_id, self.payment_date))
        if gate and gone and gone >= gate.min_amount:
            raise UserError(self.env._('Selisih %s mencapai batas yang perlu disetujui. Catat pembayarannya sebagian, lalu selesaikan sisanya dengan nota kredit atau “Hapus Piutang”.',
                                       formatLang(self.env, gone, currency_obj=self.company_id.currency_id)))

    def _check_waiting_payment(self):
        """Tagihan yang pembayarannya masih menunggu tidak dibayar lagi."""
        waiting = self.env['account.payment'].sudo().search([('approval_move_ids', 'in', self.line_ids.move_id.ids), ('state', '=', 'draft')])
        waiting = waiting.filtered(lambda payment: payment._approval_state() != 'refused')
        if waiting:
            raise UserError(self.env._('Tagihan %(bills)s sudah punya pembayaran yang menunggu persetujuan atau Konfirmasi. Buka tagihannya, lalu klik tombol Pembayaran. '
                                       'Bila tidak jadi, batalkan pembayaran itu dulu.', bills=', '.join((waiting.approval_move_ids & self.line_ids.move_id).mapped('name'))))

    def _post_payments(self, to_process, edit_mode=False):
        held = self.env['account.payment']
        for vals in to_process:
            payment = vals['payment']
            if payment._approval_required():
                payment._hold_for_approval(vals['to_reconcile'], vals.get('rate', 0.0))
                held |= payment
        ready = [vals for vals in to_process if vals['payment'] not in held]
        if ready:
            super()._post_payments(ready, edit_mode=edit_mode)
        held.with_env(self.env)._send_for_approval()

    def _reconcile_payments(self, to_process, edit_mode=False):
        # Yang masih draf melunasi tagihannya sendiri begitu dikonfirmasi
        return super()._reconcile_payments([vals for vals in to_process if not vals['payment'].sudo().approval_line_ids], edit_mode=edit_mode)

    def action_create_payments(self):
        action = super().action_create_payments()
        if isinstance(action, dict) and action.get('domain'):
            payments = self.env['account.payment'].browse(action['domain'][0][2])
            batch = payments.batch_payment_id
            if len(batch) == 1 and batch.state == 'draft' and batch.payment_ids == payments:     # langsung ke yang sedang diajukan
                return {'type': 'ir.actions.act_window', 'name': self.env._('Pembayaran Batch'), 'res_model': batch._name, 'res_id': batch.id, 'view_mode': 'form', 'views': [(False, 'form')]}
        return action
