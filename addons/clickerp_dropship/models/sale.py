from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

ROUTE = 'stock_dropshipping.route_drop_shipping'


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    direct_ship = fields.Boolean('Kirim Langsung', compute='_compute_direct_ship', inverse='_inverse_direct_ship', help='Pemasok mengirimnya langsung ke pelanggan, tanpa lewat gudang. PO-nya disiapkan sendiri saat pesanan dikonfirmasi.')

    direct_ship_shown = fields.Boolean('Kirim Langsung', related='direct_ship', readonly=False)     # kolom yang tampil setelah dipakai; pilihannya tetap satu

    @api.depends('route_ids')
    def _compute_direct_ship(self):
        route = self.env.ref(ROUTE, raise_if_not_found=False)
        for line in self:
            line.direct_ship = bool(route and route in line.route_ids)

    def _inverse_direct_ship(self):
        route = self.env.ref(ROUTE)
        for line in self:
            if line.order_id.state not in ('draft', 'sent'):
                raise UserError(self.env._('Cara kirimnya ditentukan sebelum pesanan dikonfirmasi.'))
            line.route_ids = [Command.link(route.id) if line.direct_ship else Command.unlink(route.id)]

    # ------------------------------------------------------------------ yang tertulis di penawaran
    @api.depends('route_ids')
    def _compute_quote_stock_status(self):
        super()._compute_quote_stock_status()

    def _quote_ready_qty(self):
        """Stok gudang tidak dipakai untuk barang yang dikirim langsung."""
        return 0.0 if self.direct_ship else super()._quote_ready_qty()

    def _direct_sellers(self):
        company = self.order_id.company_id
        return self.product_id.sudo().with_company(company).seller_ids.filtered(lambda s: not s.company_id or s.company_id == company)

    def _direct_fits(self):
        """Berpemasok, dan stok gudangnya tidak cukup."""
        return self.product_id.is_storable and bool(self._direct_sellers()) and self._quote_ready_qty() < self.product_uom_qty

    # ------------------------------------------------------------------ status pasokan
    def _direct_moves(self):
        return self.move_ids.filtered(lambda m: m.state != 'cancel' and m.location_id.usage == 'supplier' and m.location_dest_id.usage == 'customer')

    def _supply_values(self, parts=None):
        """Barang kirim langsung tidak punya pengiriman gudang, jadi posisinya dibaca dari PO dan kirimannya."""
        self.ensure_one()
        purchases, moves = self.purchase_line_ids.filtered(lambda l: l.state != 'cancel'), self._direct_moves()
        if self.state != 'sale' or not self.product_id.is_storable or not (self.direct_ship or moves):
            return super()._supply_values(parts)
        total, dates, unit = {}, [], self.product_id.uom_id
        add = lambda stage, qty: total.__setitem__(stage, total.get(stage, 0) + qty)
        for move in moves:
            if move.state == 'done':
                add('done', move.product_qty)
                continue
            add('shipped' if move.picking_id.expedition_ref else 'ordered', move.product_qty)
            if move.date:
                dates.append(self.company_id._clickerp_local_day(move.date))
        waiting = purchases.filtered(lambda l: l.state not in ('purchase', 'done'))
        prepared = sum(line.uom_id._compute_quantity(line.product_qty, unit) for line in waiting)
        if prepared:
            add('preparing', prepared)
        needed = self.product_uom_id._compute_quantity(self.product_uom_qty, unit)
        missing = max(needed - sum(total.values()), 0)
        if unit.compare(missing, 0) > 0:
            add('open', missing)
        state = next((stage for stage in ('open', 'preparing', 'ordered', 'shipped', 'done') if total.get(stage)), False)
        day = max(dates, default=False)
        return {'supply_state': state, 'supply_date': day, 'supply_text': self._supply_label(state, total, day), 'supply_open_qty': total.get('open', 0)}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    direct_offer = fields.Boolean(compute='_compute_direct', compute_sudo=True)
    direct_used = fields.Boolean(compute='_compute_direct', compute_sudo=True)

    @api.depends('state', 'warehouse_id', 'order_line.route_ids', 'order_line.product_id', 'order_line.product_uom_qty', 'order_line.product_uom_id')
    def _compute_direct(self):
        """Kolomnya hanya tampil setelah dipakai, supaya kolom Jumlah tidak terdorong keluar layar di penawaran lain."""
        for order in self:
            order.direct_used = any(order.order_line.mapped('direct_ship'))
            order.direct_offer = bool(order._direct_candidates())

    def _direct_candidates(self):
        return self.order_line.filtered(lambda l: l.product_id and not l.is_downpayment and not l.direct_ship and l._direct_fits()) if self.state in ('draft', 'sent') else self.env['sale.order.line']

    def action_direct_ship(self):
        """Tandai semua barang yang stoknya kurang dan punya pemasok. Yang tidak perlu dilepas lagi dari kolomnya."""
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            raise UserError(self.env._('Cara kirimnya ditentukan sebelum pesanan dikonfirmasi.'))
        self._direct_candidates().direct_ship = True

    def action_confirm(self):
        for order in self:
            lines = order.order_line.filtered(lambda l: l.direct_ship and l.product_id)
            blank = lines.filtered(lambda l: not l._direct_sellers())
            if blank:
                raise guide_error(self.env, self.env._('%s belum punya pemasok, jadi belum bisa dikirim langsung. Isi pemasoknya di produk itu.', blank[0].product_id.display_name),
                                  'product.product_template_action_all', self.env._('Buka Produknya'), res_id=blank[0].product_id.product_tmpl_id.id, record=order)
        res = super().action_confirm()
        self.sudo().order_line.filtered('direct_ship')._sync_supply()       # PO-nya baru saja disiapkan
        return res
