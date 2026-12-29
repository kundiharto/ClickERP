"""Lokasi siap jual. Barang yang masih di penerimaan, pemeriksaan, retur, atau dipajang belum boleh dijanjikan Ready ke pelanggan.

Tandanya ada di lokasi stok. Status di penawaran, pengambilan barang untuk pengiriman, dan hitungan yang masih harus dibeli memakai
tanda yang sama lewat konteks `sale_ready_only`, supaya yang dijanjikan selalu yang benar-benar bisa dikirim. Kebutuhan lain, misalnya
bahan produksi dan mutasi antar lokasi, tidak berubah."""
from odoo import api, fields, models
from odoo.fields import Domain

FLAG = 'sale_ready_only'
# Lokasi perlintasan yang dibuat sendiri oleh gudang: isinya belum lolos diterima, atau sudah diambil untuk pesanan lain.
PASSING = ('wh_input_stock_loc_id', 'wh_qc_stock_loc_id', 'wh_output_stock_loc_id', 'wh_pack_stock_loc_id', 'pbm_loc_id', 'sam_loc_id')


class StockLocation(models.Model):
    _inherit = 'stock.location'

    sale_ready = fields.Boolean('Siap Jual', default=True,
                                help='Menyala: barang di sini dihitung Ready di penawaran dan boleh diambil untuk pesanan pelanggan. '
                                     'Matikan untuk penerimaan, pemeriksaan, retur, unit demo, atau barang rusak. Sublokasinya ikut mati.')

    @api.model
    def _sale_blocked_ids(self, passing=True):
        """Lokasi yang tidak siap jual beserta seluruh isinya. `passing=False`: tanpa lokasi perlintasan gudang, yang isinya memang akan masuk stok."""
        off = self.sudo().with_context(active_test=False).search([('sale_ready', '=', False)])
        if not passing:
            warehouses = self.env['stock.warehouse'].sudo().with_context(active_test=False).search([])
            for name in PASSING:
                if name in warehouses._fields:
                    off -= warehouses[name]
        return self.sudo().with_context(active_test=False).search([('id', 'child_of', off.ids)]).ids if off else []


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    sale_ready = fields.Boolean(related='view_location_id.sale_ready', readonly=False, string='Gudang Siap Jual',
                                help='Matikan untuk gudang yang isinya tidak dijual langsung, misalnya gudang retur atau gudang penerimaan awal.')

    def _get_locations_values(self, vals, code=False):
        values = super()._get_locations_values(vals, code=code)
        for name in PASSING:
            if name in values:
                values[name]['sale_ready'] = False
        return values

    @api.model
    def _sale_ready_setup(self):
        """Gudang yang sudah ada sebelum tanda ini tersedia."""
        warehouses = self.sudo().with_context(active_test=False).search([])
        for name in PASSING:
            if name in self._fields:
                warehouses[name].sale_ready = False
        if 'quality_quarantine_id' in self._fields:
            warehouses.quality_quarantine_id.sale_ready = False


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.depends_context(FLAG)
    def _compute_quantities(self):
        return super()._compute_quantities()

    def _get_domain_locations(self):
        domains = super()._get_domain_locations()
        blocked = self.env.context.get(FLAG) and self.env['stock.location']._sale_blocked_ids()
        return (Domain(domains[0]) & Domain('location_id', 'not in', blocked), *domains[1:]) if blocked else domains


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def _get_gather_domain(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None, strict=False):
        """Lokasi yang ditunjuk langsung (`strict`, atau memang sumber pengirimannya) tetap dituruti."""
        domain = super()._get_gather_domain(product_id, location_id, lot_id, package_id, owner_id, strict)
        if strict or not self.env.context.get(FLAG):
            return domain
        blocked = self.env['stock.location']._sale_blocked_ids()
        return domain if not blocked or location_id.id in blocked else Domain(domain) & Domain('location_id', 'not in', blocked)


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _for_customer(self):
        """Pengiriman pesanan pelanggan, termasuk tahap pengambilannya. Retur tidak termasuk."""
        return self.filtered(lambda m: m.sale_line_id and not m.origin_returned_move_id)

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        if not strict and self._for_customer():
            self = self.with_context(**{FLAG: True})  # noqa: PLW0642
        return super()._update_reserved_quantity_vals(need, location_id, lot_id=lot_id, package_id=package_id, owner_id=owner_id, strict=strict)

    @api.depends('sale_line_id')
    def _compute_forecast_information(self):
        """Barang di lokasi yang tidak siap jual tidak menutup kebutuhan pesanan, jadi Pembelian tetap tahu masih ada yang kurang."""
        sales = self._for_customer() if self.env['stock.location']._sale_blocked_ids(passing=False) else self.browse()
        if sales:
            super(StockMove, sales.with_context(**{FLAG: True}))._compute_forecast_information()
        if self - sales:
            super(StockMove, self - sales)._compute_forecast_information()


class ForecastReport(models.AbstractModel):
    _inherit = 'stock.forecasted_product_product'

    def _get_quant_domain(self, location_ids, products):
        """Barang yang masih di penerimaan tetap dihitung akan masuk; kalau tidak, Pembelian memesannya dua kali."""
        domain = super()._get_quant_domain(location_ids, products)
        blocked = self.env.context.get(FLAG) and self.env['stock.location']._sale_blocked_ids(passing=False)
        return [*domain, ('location_id', 'not in', blocked)] if blocked else domain
