"""Batas di produk: minimum pesanan, harga terendah, dan sampai kapan harganya berlaku."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.product import BLOCKED_STATES

EXTENDABLE = Domain('pi_state', 'not in', BLOCKED_STATES) & Domain('pi_blocked', '=', False) & Domain('active', '=', True)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    sale_moq = fields.Float('Minimum Pesanan', digits='Product Unit', tracking=True,
                            help='Jumlah paling sedikit per pesanan, dalam satuan dasar produk. 0 berarti tidak ada minimum. '
                                 'Produk yang punya varian: berlaku untuk tiap varian.')
    sale_price_floor = fields.Float('Harga Terendah', digits='Product Price', tracking=True,
                                    help='Harga bersih paling rendah tanpa persetujuan, dalam rupiah perusahaan per satuan dasar. Dipakai hanya selama batas dari biayanya '
                                         'belum bisa dihitung. 0 berarti mengikuti harga jual.')
    price_valid_until = fields.Date('Harga Berlaku Sampai', tracking=True, index='btree_not_null', help='Kosong berarti tidak dibatasi.')
    price_expired = fields.Boolean('Harga Lewat Masa Berlaku', compute='_compute_price_expired', search='_search_price_expired')

    _sale_moq_positive = models.Constraint('CHECK(sale_moq >= 0)', 'Minimum Pesanan tidak boleh minus.')
    _sale_price_floor_positive = models.Constraint('CHECK(sale_price_floor >= 0)', 'Harga Terendah tidak boleh minus.')

    @api.depends('price_valid_until')
    def _compute_price_expired(self):
        today = self.env.company._clickerp_local_day()
        for rec in self:
            rec.price_expired = bool(rec.price_valid_until and rec.price_valid_until < today)

    def _search_price_expired(self, operator, value):
        if operator != 'in':
            return NotImplemented
        past = Domain('price_valid_until', '<', self.env.company._clickerp_local_day())
        return Domain.OR(past if wanted else ~past for wanted in value)

    def _catalog_price_ready(self):
        """Produk tanpa versi penawaran tetap bisa ditawarkan dengan harga katalog, selama masa berlakunya diisi dan belum lewat."""
        self.ensure_one()
        return bool(self.price_valid_until and not self.price_expired and self.sale_ok and self.list_price and self.pi_state == 'active' and not self.pi_blocked
                    and self.env['pi.commercial.service']._enforcement_mode() != 'enforce')

    def _no_longer_supplied(self):
        """Barang yang tidak bisa dibeli lagi, tidak dibuat sendiri, dan stoknya habis. Jasa tidak termasuk."""
        goods = self.filtered(lambda product: product.type == 'consu' and not product.purchase_ok)
        if not goods:
            return goods
        stock = self.env['stock.quant'].sudo()._read_group([('product_id.product_tmpl_id', 'in', goods.ids), ('location_id.usage', '=', 'internal'), ('company_id', 'in', self.env.companies.ids)], ['product_id'], ['quantity:sum'])
        kept = self.browse({product.product_tmpl_id.id for product, quantity in stock if quantity > 0})
        if 'mrp.bom' in self.env:
            kept |= self.env['mrp.bom'].sudo().search([('product_tmpl_id', 'in', goods.ids)]).product_tmpl_id
        return goods - kept

    def _clickerp_guide(self):
        if not self._no_longer_supplied():
            return []
        return [{'code': 'guide_product_not_purchasable', 'level': 'warning', 'title': self.env._('Barang ini tidak bisa dibeli lagi'),
                 'body': self.env._('“Pembelian” tidak dicentang dan stoknya habis. Pastikan dulu ke pemasoknya sebelum ditawarkan.')}]

    def action_extend_price(self):
        """Perpanjang masa berlaku harga, untuk satu produk atau semua yang dipilih di daftar."""
        self.check_access('write')
        if not self:
            raise UserError(self.env._('Pilih produknya dulu.'))
        wizard = self.env['clickerp.price.extend'].create({'product_ids': [(6, 0, self.ids)]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perpanjang Masa Berlaku Harga'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    @api.model
    def _cron_price_expiry(self):
        """Hanya bila perusahaannya memilih begitu. Produk bersama mengikuti perusahaan mana pun yang memilihnya."""
        for control in self.env['clickerp.sale.control'].sudo().search([('price_expiry', '=', True)]):
            company = control.company_id
            self.sudo().search([('price_valid_until', '<', company._clickerp_local_day()), ('sale_ok', '=', True), ('company_id', 'in', (False, company.id))]).write({'sale_ok': False})


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def action_extend_price(self):
        return self.product_tmpl_id.action_extend_price()


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    price_expiry = fields.Boolean('Berhenti Dijual Saat Masa Berlaku Harga Habis', tracking=True,
                                  help='Menyala: setiap malam, produk yang harganya lewat masa berlaku tidak bisa ditawarkan lagi sampai diperpanjang. Mati: hanya ditandai.')
    price_days = fields.Integer('Lama Perpanjangan (hari)', default=90, tracking=True, help='Usulan saat harga diperpanjang. Tanggalnya tetap bisa diganti.')

    _price_days_range = models.Constraint('CHECK(price_days > 0)', 'Lama perpanjangan paling sedikit 1 hari.')


class PriceExtend(models.TransientModel):
    _name = 'clickerp.price.extend'
    _description = 'Perpanjang Masa Berlaku Harga'

    product_ids = fields.Many2many('product.template', string='Produk', required=True, context={'active_test': False})
    valid_until = fields.Date('Berlaku Sampai', required=True, default=lambda self: self._default_until())
    count = fields.Integer('Produk', compute='_compute_counts')
    stopped = fields.Integer('Dijual Lagi', compute='_compute_counts')
    refused = fields.Integer('Dilewati', compute='_compute_counts')
    unsupplied = fields.Integer('Tidak Bisa Dibeli Lagi', compute='_compute_counts')
    with_unsupplied = fields.Boolean('Ikutkan yang tidak bisa dibeli lagi')

    @api.model
    def _default_until(self):
        company = self.env.company
        return company._clickerp_local_day() + timedelta(days=self.env['clickerp.sale.control']._for(company).price_days or 90)

    def _allowed(self):
        """(yang diperpanjang, yang tidak bisa dibeli lagi)"""
        allowed = self.product_ids._origin.filtered_domain(EXTENDABLE)
        gone = allowed._no_longer_supplied()
        return allowed if self.with_unsupplied else allowed - gone, gone

    @api.depends('product_ids', 'with_unsupplied')
    def _compute_counts(self):
        for rec in self:
            allowed, gone = rec._allowed()
            rec.count, rec.stopped, rec.unsupplied = len(allowed), len(allowed.filtered(lambda p: not p.sale_ok)), len(gone)
            rec.refused = len(rec.product_ids - allowed - gone)

    def action_apply(self):
        self.ensure_one()
        products, gone = self._allowed()
        products.check_access('write')
        if self.valid_until < self.env.company._clickerp_local_day():
            raise UserError(self.env._('Tanggalnya sudah lewat. Pilih hari ini atau sesudahnya.'))
        if not products and gone:
            raise UserError(self.env._('Barangnya tidak bisa dibeli lagi dan stoknya habis. Centang “Ikutkan yang tidak bisa dibeli lagi” bila memang tetap ditawarkan.'))
        if not products:
            raise UserError(self.env._('Tidak ada yang bisa diperpanjang: produknya diarsipkan, diblokir, atau masih ditinjau.'))
        products.write({'price_valid_until': self.valid_until, 'sale_ok': True})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('%(n)s produk bisa ditawarkan sampai %(d)s.', n=len(products), d=format_date(self.env, self.valid_until)), 'next': {'type': 'ir.actions.act_window_close'}}}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _quote_check_hold(self, states=('draft', 'sent')):
        """Barang yang dihentikan karena harganya lewat masa berlaku bisa kembali lewat dokumen lama yang digandakan. Yang sudah terkirim tidak ditahan."""
        if 'draft' in states and not self.env.su and self.env.user._is_internal():
            for order in self.filtered(lambda order: order.state == 'draft'):
                stopped = order.order_line.product_id.product_tmpl_id.filtered(lambda product: product.price_expired and not product.sale_ok)
                if stopped:
                    names = ', '.join(stopped[:5].mapped('name'))
                    raise guide_error(self.env, self.env._('Harga %s sudah lewat masa berlakunya. Klik “Cek Harga” di penawaran ini, atau ganti barangnya.', names), 'clickerp_sale_control.action_products_expired',
                                      self.env._('Perpanjang Harganya'), domain=[('id', 'in', stopped.ids)], record=order)
        return super()._quote_check_hold(states=states)


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _domain_product_id(self):
        """Yang berhenti dijual karena harganya lewat tetap bisa dipilih di draf; pengirimannya yang menunggu harganya dicek."""
        return Domain(super()._domain_product_id()) | Domain('price_expired', '=', True)

    def _quote_limit(self, price=None, qty=None):
        """Batas dari biaya selalu didahulukan. Selama itu belum ada, Harga Terendah di produk menggantikan harga jual."""
        res = super()._quote_limit(price=price, qty=qty)
        floor = 0.0 if res['known'] else self.sudo().product_id.sale_price_floor
        if not floor:
            return res
        line, company = self.sudo(), self.company_id or self.env.company
        limit = line.product_id.uom_id._compute_price(company.currency_id._convert(floor, line.currency_id, company, fields.Date.context_today(self), round=False), line.product_uom_id)
        limit = min(line.currency_id.round(limit), res['limit'] or limit)
        price = line._quote_net_price() if price is None else price
        below = line.currency_id.compare_amounts(price, limit) < 0
        return {**res, 'limit': limit, 'below': below, 'gap': max(limit - price, 0.0) if below else 0.0, 'gap_pct': (limit - price) / limit * 100 if below and limit else 0.0, 'tier': 'l2' if below else False}
