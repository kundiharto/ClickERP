"""Batas harga di penawaran: baris di bawah batas ditahan saat dikirim atau dikonfirmasi sampai diskonnya disetujui.

Batasnya dihitung mesin harga yang sama dengan Inquiry. Harga yang sudah lolos saat dikirim tidak ditahan lagi saat dikonfirmasi,
meskipun biaya naik sesudahnya: pelanggan memegang penawaran yang sah."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.addons.clickerp_pi_pricing.lib.calculator import D, override_tier

LINE_TERMS = {'product_id', 'product_uom_qty', 'product_uom_id', 'price_unit', 'discount', 'tax_ids'}
ORDER_TERMS = {'partner_id', 'state', 'currency_id', 'pricelist_id', 'payment_term_id', 'order_line'}


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    quote_cleared_price = fields.Float('Harga yang Sudah Lolos', readonly=True, copy=False, help='Harga bersih saat penawaran terakhir dikirim.')

    def _quote_net_price(self):
        self.ensure_one()
        return self.currency_id.round(self.price_unit * (1 - (self.discount or 0.0) / 100))

    def _quote_price_checked(self):
        """Baris yang harganya diperiksa. Bagian paket, hadiah promo, ongkos kirim, dan uang muka diatur di tempat lain."""
        self.ensure_one()
        product = self.product_id
        return bool(product and not self.display_type and not self.is_downpayment and product.type != 'combo' and not self.combo_item_id
                    and not self._is_delivery() and not ('is_reward_line' in self._fields and self.is_reward_line)
                    and self.product_uom_qty > 0 and self.price_unit >= 0)

    def _quote_limit(self, price=None):
        """Nilai satu harga bersih (mata uang penawaran, dasar yang sama dengan Harga Satuan) terhadap batasnya.

        `tier` kosong = boleh langsung. Bila batas tidak dapat dihitung, pembandingnya daftar harga dan penyetujunya tingkat tertinggi."""
        self.ensure_one()
        line = self.sudo()
        order, company, currency = line.order_id, line.company_id or self.env.company, line.currency_id
        price = line._quote_net_price() if price is None else price
        Service = self.env['pi.pricing.service'].sudo()
        source = self.env['pi.inquiry.line'].sudo().search([('sale_line_id', '=', line.id)], limit=1) if line.id else self.env['pi.inquiry.line'].sudo()
        ctx = Service._context(
            line.product_id.product_tmpl_id, line.product_uom_qty, line.product_uom_id, company, partner=order.partner_id,
            payment_term=order.payment_term_id, priority=source.inquiry_id.priority or '0', inquiry=source.inquiry_id, addons=source.pricing_addon_ids)
        res = Service._calculate(ctx)
        # Batas dihitung sebelum PPN; Harga Satuan bisa sudah memuat pajak.
        before_tax = price
        if price and any(line.tax_ids.flatten_taxes_hierarchy().mapped('price_include')):
            before_tax = line.tax_ids.compute_all(price, currency=currency, quantity=1.0, product=line.product_id, partner=order.partner_id)['total_excluded']
        floor = company.currency_id._convert(float(res['floor_price']), currency, company, ctx['today'], round=False)
        if not floor:
            normal = line._get_pricelist_price()
            below = currency.compare_amounts(price, normal) < 0
            return {'known': False, 'limit': normal, 'below': below, 'gap': max(normal - price, 0.0), 'gap_pct': (normal - price) / normal * 100 if below else 0.0,
                    'tier': 'l2' if below else False, 'profit': None}
        own_price = currency._convert(before_tax, company.currency_id, company, ctx['today'], round=False)
        profit = Service._profit_at(res, own_price, ctx['qty'])
        below = currency.compare_amounts(before_tax, floor) < 0
        gap, gap_pct, tier = override_tier(D(before_tax), D(floor), profit['net_profit'] if profit else D(-1))
        limit = currency.round(floor * price / before_tax if before_tax else floor)
        return {'known': True, 'limit': limit, 'below': below, 'gap': max(limit - price, 0.0), 'gap_pct': float(gap_pct * 100) if below else 0.0,
                'tier': tier if below else False, 'profit': profit}

    def _quote_held(self):
        """Baris yang harganya di bawah batas, belum disetujui, dan belum pernah lolos pada harga ini."""
        held = self.browse()
        for line in self.filtered(lambda l: l._quote_price_checked()):
            cleared = line.sudo().quote_cleared_price
            if cleared and line.currency_id.compare_amounts(line._quote_net_price(), cleared) >= 0:
                continue
            if not line._pi_override_valid() and line._quote_limit()['below']:
                held |= line
        return held

    # ------------------------------------------------------------------ CRUD
    def _quote_guard_cleared(self, vals_list):
        if any(vals.get('quote_cleared_price') for vals in vals_list) and not is_internal(self.env):
            raise AccessError(self.env._('Tanda harga lolos hanya diisi oleh sistem saat penawaran dikirim.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._quote_guard_cleared(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self._quote_guard_cleared([vals])
        if {'product_id', 'product_uom_id', 'product_uom_qty'} & set(vals) and any(self.sudo().mapped('quote_cleared_price')):
            changed = self.filtered(lambda l: any(
                name in vals and (l[name].id if l._fields[name].type == 'many2one' else l[name]) != vals[name]
                for name in ('product_id', 'product_uom_id', 'product_uom_qty')))
            super(SaleOrderLine, changed.sudo()).write({'quote_cleared_price': 0.0})
        result = super().write(vals)
        if LINE_TERMS & set(vals):
            self.order_id._sync_discounts()
        return result

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        orders.exists()._sync_discounts()
        return result


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quote_revision = fields.Integer('Revisi', readonly=True, copy=False)
    quote_hold_note = fields.Char(compute='_compute_quote_hold_note', compute_sudo=False)
    discount_ids = fields.One2many('clickerp.quotation.discount', 'order_id', 'Pengajuan Diskon')
    discount_count = fields.Integer('Jumlah Pengajuan Diskon', compute='_compute_discount_state', compute_sudo=True)
    discount_pending = fields.Boolean('Diskon Menunggu Keputusan', compute='_compute_discount_state', search='_search_discount_pending', compute_sudo=True)

    @api.depends('discount_ids.state')
    def _compute_discount_state(self):
        for order in self:
            order.discount_count = len(order.discount_ids)
            order.discount_pending = 'pending' in order.discount_ids.mapped('state')

    @api.model
    def _search_discount_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        pending = self.env['clickerp.quotation.discount'].sudo().search([('state', '=', 'pending')]).order_id.ids
        return [('id', 'in' if True in value else 'not in', pending)]

    @api.depends('state')   # sengaja tidak mengikuti tiap ketikan: batas dihitung ulang saat layar dibuka atau disimpan
    def _compute_quote_hold_note(self):
        for order in self:
            order.quote_hold_note = order._quote_price_message() if order.id and order.state in ('draft', 'sent') else False

    # ------------------------------------------------------------------ penahan
    def _quote_held_lines(self):
        self.ensure_one()
        layout = self.env['clickerp.quotation.layout']._for(self.company_id)
        if self._quote_from_finished_work():
            return self.order_line.browse()
        return self.order_line._quote_held() if not layout or layout.hold_below_limit else self.order_line.browse()

    def _quote_from_finished_work(self):
        """Tagihan tugas layanan lapangan: pekerjaannya sudah selesai, jadi tidak ada penawaran yang perlu ditahan."""
        Task = self.env.get('project.task')
        return bool(self._origin) and Task is not None and 'fsm_sale_order_id' in Task._fields and bool(
            Task.sudo().search_count([('fsm_sale_order_id', '=', self._origin.id)], limit=1))

    def _quote_hold_message(self):
        """Semua alasan penawaran belum boleh dikirim atau dikonfirmasi. Titik sambung untuk pemeriksaan lain."""
        return self._quote_price_message()

    def _quote_price_message(self):
        lines = self._quote_held_lines()
        if not lines:
            return False
        return self.env._('Harga di bawah batas: %s. Klik “Ajukan Diskon”, atau naikkan harganya, sebelum penawaran dikirim atau dikonfirmasi.',
                          ', '.join(dict.fromkeys(lines.product_id.mapped('name'))))

    def _quote_check_hold(self, states=('draft', 'sent')):
        """Hanya untuk pengguna internal. Pelanggan di portal hanya bisa menyetujui penawaran yang sudah lolos dan terkirim."""
        if self.env.su or not self.env.user._is_internal():
            return
        for order in self.filtered(lambda o: o.state in states):
            message = order._quote_hold_message()
            if message:
                raise UserError(f'{order.name}: {message}' if len(self) > 1 else message)

    def action_quotation_send(self):
        self._quote_check_hold()
        return super().action_quotation_send()

    def action_confirm(self):
        self._quote_check_hold()
        return super().action_confirm()

    def write(self, vals):
        if vals.get('state') == 'sent':
            self._quote_check_hold(states=('draft', 'cancel'))
        elif vals.get('state') == 'sale':   # impor dan panggilan langsung tidak lewat `action_confirm`
            self._quote_check_hold()
        result = super().write(vals)
        if vals.get('state') == 'sent':
            for line in self.sudo().order_line.filtered(lambda l: l._quote_price_checked()):
                internal(line).write({'quote_cleared_price': line._quote_net_price()})
        if ORDER_TERMS & set(vals):
            self._sync_discounts()
        return result

    def _sync_discounts(self):
        """Pengajuan yang masih menunggu gugur bila isi penawarannya berubah, supaya penyetuju tidak memutuskan angka lama."""
        if self.env.context.get('discount_applying'):
            return
        pending = self.env['clickerp.quotation.discount'].sudo().search([('order_id', 'in', self.ids), ('state', '=', 'pending')])
        for request in pending:
            if request._mismatch():
                request._invalidate()

    # ------------------------------------------------------------------ mengajukan
    def action_request_discount(self):
        self.ensure_one()
        return self.env['clickerp.quotation.discount.wizard']._open(self)

    def action_view_discounts(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengajuan Diskon'), 'res_model': 'clickerp.quotation.discount',
                'view_mode': 'list,form', 'domain': [('order_id', '=', self.id)]}
