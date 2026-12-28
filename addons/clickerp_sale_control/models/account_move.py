"""Pelunasan melepas penawaran yang ditahan karena tunggakan atau batas kredit, tanpa menunggu keputusan penyetuju."""
from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _invoice_paid_hook(self):
        result = super()._invoice_paid_hook()
        partners = self.filtered(lambda move: move.move_type == 'out_invoice').commercial_partner_id
        waiting = partners and self.env['clickerp.sale.exception'].sudo().search([
            ('state', '=', 'pending'), '|', ('overdue_needed', '=', True), ('credit_needed', '=', True), ('partner_id', 'child_of', partners.ids)])
        for request in waiting or []:
            if not request.order_id._control_issues()['open']:
                request._invalidate(self.env._('Pelanggan sudah membayar. Penawaran ini tidak perlu persetujuan lagi.'))
        return result
