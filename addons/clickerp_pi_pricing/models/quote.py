"""Gerbang konversi: harga pilihan pada baris Inquiry menjadi harga penawaran, dan override yang sah melewati aturan R14."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import INTERNAL

from ..lib.calculator import D
from .inquiry import FIXED_SOURCES


class QuoteBuilder(models.AbstractModel):
    _inherit = 'pi.quote.builder'

    def _check_items(self, items):
        super()._check_items(items)
        lines = self.env['pi.inquiry.line'].browse([i['inquiry_line'].id for i in items if i.get('inquiry_line')])
        quantities = {i['inquiry_line'].id: i['qty'] for i in items if i.get('inquiry_line')}
        problems = lines._pricing_blockers(quantities)
        if problems:
            raise UserError(self.env._('Penawaran belum dapat dibuat. Selesaikan harga baris berikut:\n%s',
                                       '\n'.join(f"• {p['name']}: {p['message']}" for p in problems)))

    def _held_lines(self, lines):
        held = super()._held_lines(lines)
        by_id = {line.id: line for line in lines}
        for problem in lines._pricing_blockers():
            held.setdefault(by_id[problem['line_id']], problem['message'])
        return held

    def _item_values(self, item, uom, currency, company):
        values = super()._item_values(item, uom, currency, company)
        line = item.get('inquiry_line')
        if not line:
            return values
        rec = line.sudo()
        if not rec.selected_unit_price:
            raise UserError(self.env._('Baris "%s" belum punya harga.', rec.name))
        price, own = rec.selected_unit_price, rec.pricing_currency_id
        values['price_unit'] = price if own == currency else own._convert(price, currency, company, self.env['pi.pricing.service']._today(company))
        if rec.price_source not in FIXED_SOURCES:   # harga otomatis dihitung per produk; harga yang diketik atau disetujui sudah final
            values['price_unit'] += item.get('variant_extra') or 0.0
        if rec.pricing_status == 'approved_override':
            values['pi_price_override_id'] = rec.price_override_id.id
        return values

    def _order_values(self, inquiries):
        values = super()._order_values(inquiries)
        term = inquiries.payment_term_id
        if len(term) == 1:
            values['payment_term_id'] = term.id
        return values

    def _create_order(self, lead, partner, items, company):
        order = super(QuoteBuilder, self.with_context(pi_price_link=INTERNAL))._create_order(lead, partner, items, company).with_env(self.env)
        lines = self.env['pi.inquiry.line'].browse([i['inquiry_line'].id for i in items if i.get('inquiry_line')]).sudo()
        limit = min((d for d in lines.latest_recommendation_id.mapped('valid_until') if d), default=None)
        if limit and (not order.validity_date or order.validity_date > limit):
            order.validity_date = limit   # penawaran tidak berlaku lebih lama daripada harganya
        return order


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    pi_price_override_id = fields.Many2one('pi.price.override', 'Override Harga Disetujui', readonly=True, copy=False, ondelete='restrict')

    def _pi_check_override_field(self, vals_list):
        if any(vals.get('pi_price_override_id') for vals in vals_list) and self.env.context.get('pi_price_link') is not INTERNAL:
            raise AccessError(self.env._('Override harga hanya ditautkan oleh sistem saat penawaran dibuat dari Inquiry.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._pi_check_override_field(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self._pi_check_override_field([vals])
        return super().write(vals)

    def _pi_override_valid(self):
        """Override berlaku hanya untuk baris ini, produk, pelanggan, dan satuan yang sama, dalam jumlah dan pada harga yang disetujui atau lebih tinggi."""
        self.ensure_one()
        override = self.sudo().pi_price_override_id
        if override.state != 'approved' or override.line_id.sale_line_id not in (self.browse(), self):
            return False
        same = (override.product_tmpl_id == self.product_id.product_tmpl_id and override.partner_id == self.order_id.partner_id
                and override.uom_id == self.product_uom_id and override._allows_qty(self.product_uom_qty))
        requested = override.requested_price
        if override.currency_id != self.currency_id:
            requested = override.currency_id._convert(requested, self.currency_id, self.company_id, override.decided_at.date())
        return same and self.currency_id.compare_amounts(self.price_unit * (1 - (self.discount or 0.0) / 100), requested) >= 0

    def _pi_evaluate(self, context_label):
        if self._pi_override_valid():
            return super(SaleOrderLine, self.with_context(pi_price_exempt=INTERNAL))._pi_evaluate(context_label)
        return super()._pi_evaluate(context_label)


class CommercialService(models.AbstractModel):
    _inherit = 'pi.commercial.service'

    def _check_price(self, add, policies, version, price, qty, currency, company, now):
        """R14 tetap terkunci. Satu-satunya jalan melewatinya: override harga yang disetujui (keputusan pemilik, 22 Des 2026)."""
        if self.env.context.get('pi_price_exempt') is INTERNAL:
            return None
        return super()._check_price(add, policies, version, price, qty, currency, company, now)
