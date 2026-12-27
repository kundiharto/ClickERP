"""Kutipan pemasok yang masih berlaku → draf permintaan pembelian. Isinya disalin sistem; Pembelian memeriksa jumlahnya lalu mengirim atau mengonfirmasi."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from .quotation import PURCHASING

WAITING = ('draft', 'sent', 'to approve')


class SupplierQuotation(models.Model):
    _inherit = 'pi.supplier.quotation'

    order_ids = fields.One2many('purchase.order', 'pi_quotation_id', 'Order Pembelian')
    waiting_order_id = fields.Many2one('purchase.order', 'Permintaan yang Belum Dikonfirmasi', compute='_compute_waiting_order')

    @api.depends('order_ids.state')
    def _compute_waiting_order(self):
        for rec in self:
            rec.waiting_order_id = rec.sudo().order_ids.filtered(lambda o: o.state in WAITING).sorted('id')[-1:]

    def action_create_purchase_order(self):
        """Selama masih ada permintaan dari kutipan ini yang belum dikonfirmasi, yang dibuka permintaan itu, bukan yang baru."""
        self.ensure_one()
        if not self.env.user.has_group(PURCHASING):
            raise AccessError(self.env._('Hanya peran Purchasing yang dapat membuat permintaan pembelian dari kutipan.'))
        self.check_access('read')
        order = self.waiting_order_id
        if not order:
            if not self._is_usable():
                raise UserError(self.env._('Kutipan %s tidak sedang berlaku. Verifikasi dulu, atau minta harga terbaru lalu klik "Buat Revisi".', self.display_name))
            order = self._create_purchase_order()
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'res_id': order.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def _create_purchase_order(self):
        tiers = self._order_tiers()
        if not tiers:
            raise UserError(self.env._('Belum ada barang yang boleh dibeli di kutipan ini: %s. Selesaikan dulu tinjauan produknya.',
                                       ', '.join(self.line_ids.product_tmpl_id.mapped('name'))))
        order = self.env['purchase.order'].with_company(self.company_id).create({
            'partner_id': self.partner_id.id, 'company_id': self.company_id.id, 'currency_id': self.currency_id.id, 'user_id': self.env.uid,
            'pi_quotation_id': self.id, 'origin': ' '.join(filter(None, [self.name, self.supplier_reference and f'({self.supplier_reference})'])),
            'payment_term_id': (self.payment_term_id or self.partner_id.with_company(self.company_id).property_supplier_payment_term_id).id,
            **({'incoterm_id': self.incoterm_id.id} if self.incoterm_id else {}),
            'order_line': [(0, 0, {'product_id': tier.product_tmpl_id.product_variant_id.id, 'product_qty': qty}) for tier, qty in tiers]})
        order.order_line._compute_price_unit_and_date_planned_and_name()        # saat baris dibuat, harganya dihitung sebelum jumlahnya terbaca
        for line, (tier, _qty) in zip(order.order_line, tiers):
            # Harga bertingkat mengikuti daftar harga pemasok yang ditulis kutipan. Bila sistem memilih harga lain pemasok ini, harga kutipan yang dipakai.
            if line.selected_seller_id != tier.supplierinfo_id:
                line.write({'price_unit': tier.unit_price, 'date_planned': order.date_order + timedelta(days=tier.lead_time_days or 0)})
        return order

    def _order_tiers(self):
        """[(baris harga, jumlah)] satu per produk yang boleh dibeli. Jumlahnya yang terkecil yang diterima pemasok, dengan harga tingkat jumlah itu."""
        out = []
        for product, lines in self.line_ids.grouped('product_tmpl_id').items():
            if not product.purchase_ok or not product.product_variant_id:
                continue
            lines = lines.sorted('min_qty')
            qty = max(lines[0].min_qty, max(lines.mapped('moq')), 1.0)
            out.append((lines.filtered(lambda line: line.min_qty <= qty)[-1:], qty))
        return out


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    pi_quotation_id = fields.Many2one('pi.supplier.quotation', 'Kutipan Pemasok', readonly=True, copy=False, index='btree_not_null', ondelete='set null',
                                      help='Kutipan yang menjadi asal harga permintaan ini.')
    quote_note = fields.Char(compute='_compute_quote_note')

    @api.depends('state', 'partner_id', 'date_order', 'pi_quotation_id', 'order_line.product_id')
    def _compute_quote_note(self):
        for order in self:
            notes = [*order._pi_expiry_notes(), *order._pi_quotation_notes()] if order.state in WAITING else []
            order.quote_note = ' '.join(f'{note}.' for note in notes) or False

    def _pi_quotation_notes(self):
        """Yang perlu diperiksa pada order yang dibuat dari kutipan."""
        self.ensure_one()
        quoted, ordered = self.sudo().pi_quotation_id.line_ids.product_tmpl_id, self.order_line.product_id.product_tmpl_id
        left_out = quoted.filtered(lambda p: not p.purchase_ok) - ordered
        many = (quoted & ordered._origin).filtered(lambda p: p.product_variant_count > 1)
        return [*([self.env._('Tidak ikut karena belum boleh dibeli: %s', ', '.join(left_out.mapped('name')))] if left_out else []),
                *([self.env._('Pastikan variannya benar: %s', ', '.join(many.mapped('name')))] if many else [])]
