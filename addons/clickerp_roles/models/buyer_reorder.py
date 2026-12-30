"""Pembelian memesan ulang stok sendiri: dari kartu Insights atau daftar "Perlu Dipesan Ulang".

Yang dibuat hanya draf dengan jumlah saran. Batas minimum, batas maksimum, dan pemasok bawaan tetap diatur pengelola stok."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error, settings_error

PARAMETER = 'clickerp_roles.buyer_reorder'


def buyers_reorder(env):
    """Menyala sampai perusahaan mematikannya."""
    return (env['ir.config_parameter'].sudo().get_str(PARAMETER) or '1') != '0'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_buyer_reorder = fields.Boolean('Pembelian Memesan Ulang Stok')

    @api.model
    def get_values(self):
        return {**super().get_values(), 'clickerp_buyer_reorder': buyers_reorder(self.env)}

    def set_values(self):
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_str(PARAMETER, '1' if self.clickerp_buyer_reorder else '0')


class StockWarehouseOrderpoint(models.Model):
    _inherit = 'stock.warehouse.orderpoint'

    can_buyer_reorder = fields.Boolean(compute='_compute_can_buyer_reorder')

    @api.depends_context('uid')
    @api.depends('route_id', 'product_id', 'location_id')
    def _compute_can_buyer_reorder(self):
        allowed = self._may_reorder()
        for point in self:
            point.can_buyer_reorder = allowed and point._is_bought()

    @api.model
    def _may_reorder(self):
        user = self.env.user
        return self.env.su or user.has_group('stock.group_stock_manager') or user.has_group('purchase.group_purchase_user') and buyers_reorder(self.env)

    def _is_bought(self):
        return 'buy' in self.sudo().rule_ids.mapped('action')

    def action_buyer_reorder(self):
        """Buat draf permintaan pembelian sejumlah saran. Barang dari pemasok yang sama masuk ke satu draf."""
        if not self._may_reorder():
            raise settings_error(self.env, self.env._('Memesan ulang stok diserahkan ke pengelola stok. Pengaturannya di Pengaturan ▸ Pembelian.'),
                                 'purchase', 'clickerp_buyer_reorder', self.env._('Buka Pengaturan'), kind=AccessError)
        self.check_access('read')
        bought = self.filtered(lambda point: point._is_bought())
        if not bought:
            raise UserError(self.env._('Barang ini dipenuhi dengan produksi atau transfer, bukan pembelian.'))
        points = bought.sudo().filtered(lambda point: point.qty_to_order > 0)
        if not points:
            raise UserError(self.env._('Stoknya sudah cukup, atau permintaan pembeliannya sudah dibuat.'))
        missing = points.filtered(lambda point: not point.effective_vendor_id)
        if missing:
            raise guide_error(self.env, self.env._('Pemasok belum diisi di data produk: %s.', ', '.join(missing.product_id.mapped('display_name'))),
                              'product.product_template_action_all', self.env._('Buka Produknya'), res_id=missing.product_id[:1].product_tmpl_id.id)
        # sudo: titik pesannya hanya dibaca Pembelian. Pemesannya tetap pengguna ini.
        self.env.flush_all()
        before, products = self.env.cr.now(), points.product_id        # titik buatan sistem dihapus sesudah dipesan, jadi ordernya dicari lewat barangnya
        for company, group in points.grouped('company_id').items():
            group.with_company(company).action_replenish()
        orders = self.env['purchase.order.line'].sudo().search([('product_id', 'in', products.ids), ('order_id.state', '=', 'draft'), ('write_date', '>=', before)]).order_id
        orders.filtered(lambda order: not order.user_id).user_id = self.env.user        # tanpa pembeli, pengingat barang terlambat tidak punya penerima
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Permintaan pembelian dibuat'), 'message': ', '.join(['%s'] * len(orders)), 'sticky': False,
            'links': [{'label': order.display_name, 'url': f'/odoo/action-purchase.action_rfq_form/{order.id}'} for order in orders],
            'next': {'type': 'ir.actions.act_window_close'}}}
