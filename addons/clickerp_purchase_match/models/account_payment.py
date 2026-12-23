from odoo import models


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def action_post(self):
        self.filtered(lambda p: p.payment_type == 'outbound').invoice_ids._match_check_hold()
        return super().action_post()


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def _create_payments(self):
        self.line_ids.move_id._match_check_hold()
        return super()._create_payments()
