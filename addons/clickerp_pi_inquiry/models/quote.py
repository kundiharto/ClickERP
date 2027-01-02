"""Penawaran Cepat: hanya dari baris yang layak; penawaran tetap melewati kait sale.order.line."""
from datetime import timedelta

from markupsafe import Markup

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
        held = self._held_lines(ready)
        if len(held) < len(ready):   # semua tertahan: biarkan pemeriksaan di bawah yang menyebut alasannya
            ready = ready.filtered(lambda l: l not in held)
        else:
            held = {}
        items = [{'product': l.product_tmpl_id, 'variant': l._chosen_variant(), 'qty': l.qty, 'inquiry_line': l} for l in ready]
        partner = inquiry.partner_id or inquiry.lead_id.partner_id or inquiry._create_contact()
        order = self._create_order(inquiry.lead_id, partner, items, inquiry.company_id)
        self._tell_left_behind(order, [(l, held.get(l) or l.next_action or dict(
            l._fields['match_status']._description_selection(self.env))[l.match_status]) for l in lines - ready])
        return order

    @api.model
    def _held_lines(self, lines):
        """{baris: alasan} yang siap menurut kelayakan tetapi belum boleh ditawarkan, mis. harganya menunggu persetujuan."""
        return {}

    @api.model
    def _tell_left_behind(self, order, rows):
        """Baris yang belum ikut disebut di penawaran dan sebagai pemberitahuan, supaya tidak dikira sudah ditawarkan."""
        if not rows:
            return
        title = self.env._('%s kebutuhan belum ikut di penawaran ini', len(rows))
        order.message_post(subtype_xmlid='mail.mt_note', body=Markup('<p>%s:</p><ul>%s</ul>') % (
            title, Markup('').join(Markup('<li>%s — %s</li>') % (line.name, reason) for line, reason in rows)))
        self.env.user._bus_send('simple_notification', {
            'type': 'warning', 'sticky': True, 'title': title, 'message': '\n'.join(f'{line.name}: {reason}' for line, reason in rows[:5])})

    @api.model
    def _create_order(self, lead, partner, items, company):
        """items: [{'product': template, 'variant': opsional bila variannya cuma satu, 'qty': float, 'inquiry_line': opsional}]. Semua harus layak."""
        if not self.env.user.has_group('clickerp_pi_core.group_pi_sales'):
            raise AccessError(self.env._('Hanya peran Penjualan & Pemasaran yang dapat membuat penawaran.'))
        if not partner:
            raise UserError(self.env._('Pilih pelanggan lebih dulu (pada lead atau inquiry).'))
        if not items:
            raise UserError(self.env._('Tidak ada produk untuk ditawarkan.'))
        self._check_items(items)
        Service = self.env['pi.commercial.service'].with_company(company)
        now = self.env.cr.now()
        pricelist = partner.with_company(company).property_product_pricelist
        order_currency = pricelist.currency_id or company.currency_id
        order_lines, limits, rejected, clauses, uom_notes = [], [], [], [], []
        for item in items:
            product, qty = item['product'], item['qty']
            asked = item['inquiry_line'].uom_id if item.get('inquiry_line') else self.env['uom.uom']
            uom = product.uom_id
            if asked and asked != uom:
                if asked._has_common_reference(uom):
                    uom = asked
                else:
                    uom_notes.append(self.env._('Satuan diminta "%(a)s" tidak bisa dikonversi ke satuan produk %(p)s (%(u)s). '
                                                'Periksa jumlahnya.', a=asked.name, p=product.name, u=product.uom_id.name))
            line_qty = qty
            qty = uom._compute_quantity(line_qty, product.uom_id) if uom != product.uom_id else line_qty
            result = Service.check_offer_eligibility(product, context='quotation', qty=qty)[product.id]
            catalog = result['status'] == 'no_offer' and product._catalog_price_ready()
            if result['status'] not in ALLOWED and not catalog:
                rejected.append(f"{product.name}: " + ' '.join(r['message'] for r in result['reasons']))
                continue
            variants = product.product_variant_ids
            variant = item.get('variant') or (variants if len(variants) == 1 else variants.browse())
            if not variant or variant.product_tmpl_id != product:
                rejected.append(self.env._('%s: pilih variannya dulu.', product.name) if variants else
                                self.env._('%s belum punya varian; tambahkan lewat penawaran biasa.', product.name))
                continue
            if catalog:
                price = product.currency_id._convert(product.list_price, order_currency, company, now.date())
            else:
                version = Service.get_offer_version(product)
                price = version.sudo()._unit_price_for(qty)
                if version.currency_id != order_currency:
                    price = version.currency_id._convert(price, order_currency, company, now.date())
            if result['customer_quotation_max_valid_until']:
                limits.append(result['customer_quotation_max_valid_until'])
            clauses += result['clauses']
            # tambahan harga varian ada di data produk, sedangkan harga penawaran disetujui untuk produknya
            item['variant_extra'] = product.uom_id._compute_price(
                product.currency_id._convert(variant.price_extra, order_currency, company, now.date()), uom) if variant.price_extra else 0.0
            if uom != product.uom_id:
                price = product.uom_id._compute_price(price, uom)
            price += item['variant_extra']
            values = {'product_id': variant.id, 'product_uom_qty': line_qty, 'product_uom_id': uom.id, 'price_unit': price}
            values.update(self._item_values(item, uom, order_currency, company))
            order_lines.append((item, values))
        if rejected:
            raise UserError(self.env._('Penawaran tidak dibuat karena ada produk yang tidak layak:\n%s', '\n'.join(rejected)))
        values = {'partner_id': partner.id, 'company_id': company.id, 'opportunity_id': lead.id if lead else False,
                  'order_line': [(0, 0, v) for _i, v in order_lines]}
        if limits:
            tz = pi_timezone(self.env, company)
            values['validity_date'] = utc_to_local(min(limits) - timedelta(seconds=1), tz).date()
        inquiries = self.env['pi.inquiry']
        for item, _values in order_lines:
            if item.get('inquiry_line'):
                inquiries |= item['inquiry_line'].inquiry_id
        if inquiries:
            values['origin'] = ', '.join(inquiries.mapped('name'))
        values.update(self._order_values(inquiries))
        order = self.env['sale.order'].with_company(company).create(values)
        self._carry_inquiry_info(order, inquiries, [i['inquiry_line'] for i, _v in order_lines if i.get('inquiry_line')], uom_notes)
        if clauses:
            order.message_post(body=self.env._('Syarat penawaran: %s', '; '.join(dict.fromkeys(clauses))))
        for (item, _v), line in zip(order_lines, order.order_line.sorted('id')):
            if item.get('inquiry_line'):
                item['inquiry_line'].sudo().sale_line_id = line.id
        return order

    # ------------------------------------------------------------------ titik sambung (modul harga)
    @api.model
    def _check_items(self, items):
        """Pemeriksaan sebelum penawaran dibuat; tolak dengan UserError yang menyebut baris bermasalah."""

    @api.model
    def _item_values(self, item, uom, currency, company):
        """Nilai tambahan/pengganti baris penawaran, mis. harga pilihan pada baris inquiry."""
        return {}

    @api.model
    def _order_values(self, inquiries):
        """Nilai tambahan kepala penawaran."""
        return {}

    @api.model
    def _carry_inquiry_info(self, order, inquiries, lines, warnings):
        """Catatan INTERNAL (bukan `note` yang tercetak ke pelanggan) dan lampiran inquiry ikut ke penawaran."""
        rows = list(warnings)
        for line in lines:
            info = line._pi_context_lines()
            if info:
                rows.append(f'{line.name} — ' + '; '.join(info))
        if rows:
            order.message_post(subtype_xmlid='mail.mt_note', body=Markup('<p>%s</p><ul>%s</ul>') % (
                self.env._('Dibawa dari inquiry (tidak tercetak di penawaran):'),
                Markup('').join(Markup('<li>%s</li>') % row for row in rows)))
        for inquiry in inquiries:
            self.env['clickerp.smartfill.service'].copy_attachments(inquiry, order)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def write(self, vals):
        sold = self.filtered(lambda o: o.state == 'sale') if vals.get('state') == 'cancel' else self.browse()
        res = super().write(vals)
        if vals.get('state') in ('sent', 'sale'):
            self._pi_mark_inquiries(vals['state'])
        sold._pi_take_back_win()
        return res

    def _pi_take_back_win(self):
        """Pesanan dibatalkan: Inquiry yang menang karenanya kembali ke status sebelumnya, kecuali masih ada pesanan lain yang berjalan."""
        inquiries = self.env['pi.inquiry.line'].sudo().search([('sale_line_id', 'in', self.sudo().order_line.ids)]).inquiry_id if self else self.env['pi.inquiry']
        for inquiry in inquiries.filtered(lambda i: i.state == 'won' and 'sale' not in i.sale_order_ids.mapped('state')):
            inquiry._set_state(inquiry.state_before_won or 'quoted')
            inquiry.message_post(body=self.env._('Pesanannya dibatalkan, jadi Inquiry ini tidak lagi berstatus Menang.'))

    def _pi_mark_inquiries(self, state):
        """`quoted` hanya bila baris penawaran yang terbit lolos kelayakan; `won` saat dikonfirmasi."""
        InquiryLine = self.env['pi.inquiry.line'].sudo()
        for order in self.sudo():
            lines = InquiryLine.search([('sale_line_id', 'in', order.order_line.ids)])
            if not lines:
                continue
            for line in lines:
                if line.sale_line_id._pi_evaluate('confirm')['status'] in ALLOWED or line.product_tmpl_id._catalog_price_ready():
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
