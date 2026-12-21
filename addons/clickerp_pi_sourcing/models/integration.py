"""Titik sambung ke modul standar: jenis keputusan baru dan peringatan pembelian dengan kutipan kedaluwarsa (DK-05)."""
from odoo import fields, models


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[
        ('supplier_approval', 'Persetujuan Pemasok'), ('cost_approval', 'Persetujuan Biaya'), ('quotation', 'Kutipan Pemasok'),
        ('discovery', 'Discovery')], ondelete={'supplier_approval': 'cascade', 'cost_approval': 'cascade', 'quotation': 'cascade', 'discovery': 'cascade'})


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def button_confirm(self):
        """DK-05: kutipan pemasok kedaluwarsa adalah PERINGATAN, bukan blokir. Dicatat di pesan pesanan beli."""
        warnings = {}
        for order in self:
            notes = order._pi_quotation_warnings()
            if notes:
                warnings[order] = notes
        res = super().button_confirm()
        for order, notes in warnings.items():
            order.message_post(body=self.env._('Peringatan Product Intelligence: %s', '; '.join(notes)))
        return res

    def _pi_quotation_warnings(self):
        self.ensure_one()
        Line = self.env['pi.supplier.quotation.line'].sudo()
        at = self.date_order or self.env.cr.now()
        notes = []
        for line in self.order_line.filtered('product_id'):
            template = line.product_id.product_tmpl_id
            quotes = Line.search([('product_tmpl_id', '=', template.id), ('partner_id', '=', self.partner_id.commercial_partner_id.id),
                                  ('quotation_id.state', 'in', ('verified', 'valid', 'expiring', 'expired', 'superseded'))])
            if not quotes:
                continue
            if not any(q.quotation_id.valid_from <= at < q.quotation_id.valid_until and q.quotation_id.state not in ('superseded', 'withdrawn') for q in quotes):
                notes.append(self.env._('%s tidak punya kutipan %s yang berlaku pada tanggal pesanan', template.display_name, self.partner_id.display_name))
        return notes
