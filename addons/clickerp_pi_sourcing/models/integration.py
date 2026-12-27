"""Titik sambung ke modul standar: jenis keputusan baru dan peringatan pembelian dengan kutipan kedaluwarsa (DK-05)."""
from odoo import api, fields, models
from odoo.tools.misc import formatLang


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[
        ('supplier_approval', 'Persetujuan Pemasok'), ('cost_approval', 'Persetujuan Biaya'), ('quotation', 'Kutipan Pemasok'),
        ('discovery', 'Discovery')], ondelete={'supplier_approval': 'cascade', 'cost_approval': 'cascade', 'quotation': 'cascade', 'discovery': 'cascade'})


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    moq_note = fields.Char(compute='_compute_moq_note')

    @api.depends('state', 'partner_id', 'company_id', 'date_order', 'order_line.product_id', 'order_line.product_qty', 'order_line.uom_id')
    def _compute_moq_note(self):
        for order in self:
            order.moq_note = ' '.join(order._pi_moq_notes()) if order.state in ('draft', 'sent', 'to approve') else False

    def _pi_moq_notes(self):
        """Barang yang jumlahnya di bawah minimal pesan di kutipan yang berlaku. Baris barang yang sama dijumlahkan dulu."""
        self.ensure_one()
        ordered = {}
        for line in self.order_line.filtered('product_id'):
            template = line.product_id.product_tmpl_id._origin
            ordered[template] = ordered.get(template, 0.0) + line.uom_id._compute_quantity(line.product_qty, line.product_id.uom_id)
        partner = self.partner_id.commercial_partner_id._origin
        if not ordered or not partner:
            return []
        at, minimum = self.date_order or self.env.cr.now(), {}
        for quote in self.env['pi.supplier.quotation.line'].sudo().search([
                ('product_tmpl_id', 'in', [t.id for t in ordered]), ('partner_id', '=', partner.id), ('moq', '>', 0), ('company_id', 'in', (False, self.company_id.id)),
                ('quotation_id.state', 'in', ('verified', 'valid', 'expiring')), ('quotation_id.valid_from', '<=', at), ('quotation_id.valid_until', '>', at)]):
            minimum[quote.product_tmpl_id] = min(quote.moq, minimum.get(quote.product_tmpl_id, quote.moq))
        return [self.env._('%(product)s dipesan %(qty)s %(uom)s, padahal minimal pesan dari %(vendor)s %(moq)s %(uom)s.', product=template.name, uom=template.uom_id.name, vendor=partner.name,
                           qty=formatLang(self.env, qty, digits=0 if qty == int(qty) else 2), moq=formatLang(self.env, minimum[template], digits=0 if minimum[template] == int(minimum[template]) else 2))
                for template, qty in ordered.items() if qty > 0 and template in minimum and template.uom_id.compare(qty, minimum[template]) < 0]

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
        return self._pi_expiry_notes() + [note.rstrip('.') for note in self._pi_moq_notes()]

    def _pi_expiry_notes(self):
        """Barang yang pernah dikutip pemasok ini, tetapi tidak punya kutipan yang masih berlaku. Draf lama dinilai menurut hari ini, bukan tanggal dibuatnya."""
        self.ensure_one()
        Line = self.env['pi.supplier.quotation.line'].sudo()
        now = self.env.cr.now()
        at = max(self.date_order or now, self.date_approve or now)
        notes = []
        for line in self.order_line.filtered('product_id'):
            template = line.product_id.product_tmpl_id._origin
            quotes = Line.search([('product_tmpl_id', '=', template.id), ('partner_id', '=', self.partner_id.commercial_partner_id._origin.id),
                                  ('quotation_id.state', 'in', ('verified', 'valid', 'expiring', 'expired', 'superseded'))])
            if not quotes:
                continue
            if not any(q.quotation_id.valid_from <= at < q.quotation_id.valid_until and q.quotation_id.state not in ('superseded', 'withdrawn') for q in quotes):
                notes.append(self.env._('%s tidak punya kutipan %s yang masih berlaku', template.display_name, self.partner_id.display_name))
        return notes
