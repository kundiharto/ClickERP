from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _protection_sync(self):
        for company, moves in self.filtered(lambda m: m.move_type in ('out_invoice', 'out_refund') and m.partner_id).grouped('company_id').items():
            self.env['clickerp.customer.protection']._sync(moves.partner_id, company)

    def _post(self, soft=True):
        posted = super()._post(soft)
        posted._protection_sync()
        return posted

    def button_draft(self):
        res = super().button_draft()
        self._protection_sync()
        return res
