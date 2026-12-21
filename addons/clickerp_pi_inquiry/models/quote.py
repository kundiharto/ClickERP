"""Penawaran Cepat: hanya dari baris yang layak; penawaran tetap melewati kait sale.order.line."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local

ALLOWED = ('eligible', 'conditional')


class QuoteBuilder(models.AbstractModel):
    _name = 'pi.quote.builder'
    _description = 'Penyusun Penawaran Cepat'

    @api.model
    def _from_inquiry(self, inquiry):
        inquiry.check_access('write')
        if inquiry.origin != 'customer':
            raise UserError(self.env._('Inquiry internal tidak menghasilkan penawaran pelanggan. Gunakan "Bagikan Hasil".'))
        if inquiry.state in ('cancelled', 'lost'):
            raise UserError(self.env._('Buka kembali inquiry ini sebelum membuat penawaran.'))
        lines = inquiry.line_ids.filtered(lambda l: not l.sale_line_id)
        lines._classify()
        ready = lines.filtered(lambda l: l.match_status == 'ready')
        if not ready:
            raise UserError(self.env._('Belum ada baris yang siap ditawarkan. Cocokkan produk dan selesaikan alasan pada tiap baris.'))
        items = [{'product': l.product_tmpl_id, 'qty': l.qty, 'inquiry_line': l} for l in ready]
        partner = inquiry.partner_id or inquiry.lead_id.partner_id
        return self._create_order(inquiry.lead_id, partner, items, inquiry.company_id)

    @api.model
    def _create_order(self, lead, partner, items, company):
        """items: [{'product': template, 'qty': float, 'inquiry_line': opsional}]. Semua harus layak."""
        if not self.env.user.has_group('clickerp_pi_core.group_pi_sales'):
            raise AccessError(self.env._('Hanya peran Penjualan & Pemasaran yang dapat membuat penawaran.'))
        if not partner:
            raise UserError(self.env._('Pilih pelanggan lebih dulu (pada lead atau inquiry).'))
        if not items:
            raise UserError(self.env._('Tidak ada produk untuk ditawarkan.'))
        Service = self.env['pi.commercial.service'].with_company(company)
        now = self.env.cr.now()
        pricelist = partner.with_company(company).property_product_pricelist
        order_currency = pricelist.currency_id or company.currency_id
        order_lines, limits, rejected, clauses = [], [], [], []
        for item in items:
            product, qty = item['product'], item['qty']
            result = Service.check_offer_eligibility(product, context='quotation', qty=qty)[product.id]
            if result['status'] not in ALLOWED:
                rejected.append(f"{product.name}: " + ' '.join(r['message'] for r in result['reasons']))
                continue
            if len(product.product_variant_ids) != 1:
                rejected.append(self.env._('%s punya beberapa varian; tambahkan lewat penawaran biasa.', product.name))
                continue
            version = Service.get_offer_version(product)
            price = version.sudo()._unit_price_for(qty)
            if version.currency_id != order_currency:
                price = version.currency_id._convert(price, order_currency, company, now.date())
            if result['customer_quotation_max_valid_until']:
                limits.append(result['customer_quotation_max_valid_until'])
            clauses += result['clauses']
            order_lines.append((item, {'product_id': product.product_variant_id.id, 'product_uom_qty': qty, 'price_unit': price}))
        if rejected:
            raise UserError(self.env._('Penawaran tidak dibuat karena ada produk yang tidak layak:\n%s', '\n'.join(rejected)))
        values = {'partner_id': partner.id, 'company_id': company.id, 'opportunity_id': lead.id if lead else False,
                  'order_line': [(0, 0, v) for _i, v in order_lines]}
        if limits:
            tz = pi_timezone(self.env, company)
            values['validity_date'] = utc_to_local(min(limits) - timedelta(seconds=1), tz).date()
        order = self.env['sale.order'].with_company(company).create(values)
        if clauses:
            order.message_post(body=self.env._('Syarat penawaran: %s', '; '.join(dict.fromkeys(clauses))))
        for (item, _v), line in zip(order_lines, order.order_line.sorted('id')):
            if item.get('inquiry_line'):
                item['inquiry_line'].sudo().sale_line_id = line.id
        return order


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') in ('sent', 'sale'):
            self._pi_mark_inquiries(vals['state'])
        return res

    def _pi_mark_inquiries(self, state):
        """`quoted` hanya bila baris penawaran yang terbit lolos kelayakan; `won` saat dikonfirmasi."""
        InquiryLine = self.env['pi.inquiry.line'].sudo()
        for order in self.sudo():
            lines = InquiryLine.search([('sale_line_id', 'in', order.order_line.ids)])
            if not lines:
                continue
            Service = self.env['pi.commercial.service'].sudo().with_company(order.company_id)
            for line in lines:
                sale_line = line.sale_line_id
                product = sale_line.product_id.product_tmpl_id
                result = Service._evaluate(product, context_label='confirm', qty=sale_line.product_uom_qty,
                                           price=sale_line.price_unit * (1 - sale_line.discount / 100),
                                           currency=sale_line.currency_id)[product.id]
                if result['status'] in ALLOWED:
                    line.quoted = True
            for inquiry in lines.inquiry_id:
                if inquiry.state not in ('lost', 'cancelled', 'won') and lines.filtered(
                        lambda l: l.inquiry_id == inquiry and l.quoted):
                    inquiry._set_state('won' if state == 'sale' else 'quoted')


class InquiryEvents(models.AbstractModel):
    _inherit = 'pi.commercial.service'

    @on_event('pi.inquiry.line.unmatched')
    def _handle_line_unmatched(self, event, payload):
        line = self.env['pi.inquiry.line'].sudo().browse(event.res_id).exists()
        if line and line.match_status == 'unmatched' and line.inquiry_id.state not in ('lost', 'cancelled', 'won'):
            line._create_discovery_task()
            line.inquiry_id._update_state()

    @on_event('pi.offer.version.activated')
    def _handle_version_activated_for_inquiries(self, event, payload):
        lines = self.env['pi.inquiry.line'].sudo().search([
            ('product_tmpl_id', '=', payload.get('product_tmpl_id')), ('sale_line_id', '=', False),
            ('inquiry_id.state', 'not in', ('lost', 'cancelled', 'won'))])
        lines._classify()
