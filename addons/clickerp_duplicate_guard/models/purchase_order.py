from odoo import models
from odoo.exceptions import RedirectWarning
from odoo.tools import format_date
from odoo.tools.misc import formatLang


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _fully_billed(self):
        """Sudah punya tagihan dan tidak ada lagi yang bisa ditagih. Order yang belum pernah ditagih tetap boleh, mis. bayar di muka."""
        return self.filtered(lambda order: order.state == 'purchase' and order.sudo().invoice_ids.filtered(lambda bill: bill.state != 'cancel')
                             and all(line.uom_id.is_zero(line.qty_to_invoice) for line in order.order_line if not line.display_type))

    def action_create_invoice(self, attachment_ids=False):
        if attachment_ids:      # dokumen pemasok diunggah: tagihannya diisi dari berkasnya
            return super().action_create_invoice(attachment_ids=attachment_ids)
        billed = self._fully_billed()
        if billed and billed == self:
            bills = billed.sudo().invoice_ids.filtered(lambda bill: bill.state != 'cancel').sorted('id')
            names = ', '.join(self.env._('%(n)s (%(d)s)', n=bill.name or bill.ref or self.env._('draf'), d=' · '.join(filter(None, (
                format_date(self.env, bill.invoice_date), formatLang(self.env, bill.amount_total, currency_obj=bill.currency_id))))) for bill in bills[:5])
            raise RedirectWarning(self.env._('%(o)s sudah ditagih seluruhnya lewat %(b)s, jadi tidak dibuat tagihan baru.', o=', '.join(billed.mapped('name')), b=names),
                                  self.action_view_invoice(bills.sudo(False)), self.env._('Buka Tagihannya'))
        return super(PurchaseOrder, self - billed).action_create_invoice(attachment_ids=attachment_ids)
