"""Pemasok yang menitipkan barangnya ke kita. Barangnya ditandai lewat pemilik stok bawaan, jadi tidak pernah masuk nilai persediaan kita."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_guide.navigation import settings_error

WRITE_DENIED_MODELS.update({'clickerp.consign.vendor', 'clickerp.consign.vendor.line', 'clickerp.consign.settlement', 'clickerp.consign.settlement.line', 'clickerp.consign.point', 'clickerp.consign.note', 'clickerp.consign.note.line'})
BUYER = 'purchase.group_purchase_user'


class ConsignVendor(models.Model):
    _name = 'clickerp.consign.vendor'
    _description = 'Pemasok Penitip'
    _inherit = ['mail.thread']
    _rec_name = 'partner_id'
    _order = 'partner_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, index=True)
    partner_id = fields.Many2one('res.partner', 'Pemasok', required=True, tracking=True, index=True, ondelete='restrict', domain="[('parent_id', '=', False)]")
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, default=lambda s: s.env.company.currency_id, tracking=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda s: s.env.user, tracking=True, domain="[('share', '=', False)]")
    active = fields.Boolean(default=True, tracking=True)
    note = fields.Text('Kesepakatan', help='Misalnya: ditagih tiap akhir bulan, barang lama boleh dikembalikan.')
    line_ids = fields.One2many('clickerp.consign.vendor.line', 'vendor_id', 'Harga Titip', copy=True)
    settlement_ids = fields.One2many('clickerp.consign.settlement', 'vendor_id', 'Riwayat Penagihan', readonly=True)
    stock_qty = fields.Float('Masih di Kita', compute='_compute_stock_qty', compute_sudo=True, digits='Product Unit')
    settle_no = fields.Integer(readonly=True, copy=False)        # dinaikkan tiap penagihan; dua proses bersamaan tidak bisa sama-sama lolos
    open_qty = fields.Float('Laku Belum Ditagihkan', compute='_compute_open', compute_sudo=True, digits='Product Unit')
    open_amount = fields.Monetary('Nilainya', compute='_compute_open', compute_sudo=True)
    unpriced = fields.Char('Belum Ada Harga', compute='_compute_open', compute_sudo=True)

    _partner_unique = models.Constraint('unique(company_id, partner_id)', 'Pemasok ini sudah terdaftar sebagai penitip.')

    @api.constrains('partner_id')
    def _check_partner(self):
        for rec in self:
            if rec.partner_id.commercial_partner_id != rec.partner_id:
                raise ValidationError(self.env._('Pilih perusahaannya, bukan kontak di dalamnya: %s.', rec.partner_id.commercial_partner_id.name))
            if rec.partner_id == rec.company_id.partner_id:
                raise ValidationError(self.env._('Barang milik perusahaan sendiri bukan barang titipan.'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if records.company_id.filtered(lambda c: not c.sudo().consign_in):
            raise settings_error(self.env, self.env._('Titipan pemasok belum dinyalakan di perusahaan ini. Nyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual.'),
                                 'stock', 'consign_in', self.env._('Buka Titip Jual'))
        return records

    def _stock_domain(self):
        return [('owner_id', 'child_of', self.partner_id.id), ('company_id', '=', self.company_id.id), ('location_id.usage', '=', 'internal')]

    def _compute_stock_qty(self):
        for rec in self:
            rec.stock_qty = sum(self.env['stock.quant'].search(rec._stock_domain()).mapped('quantity')) if rec.partner_id else 0

    def _open_rows(self):
        """Barang laku dan retur yang belum masuk penagihan mana pun."""
        return self.env['clickerp.consign.sold'].sudo().search([('vendor_id', 'in', self.ids), ('open_qty', '!=', 0)], order='date, id')

    @api.depends('line_ids.price', 'settlement_ids.cancelled')
    def _compute_open(self):
        rows = self._open_rows().grouped('vendor_id') if self.ids else {}
        for rec in self:
            mine = rows.get(rec._origin, self.env['clickerp.consign.sold'])
            rec.open_qty, rec.open_amount = sum(mine.mapped('open_qty')), sum(mine.mapped('amount'))
            rec.unpriced = ', '.join((mine.product_id - rec._priced()).mapped('display_name')) or False

    def _priced(self):
        return self.line_ids.filtered(lambda l: l.price > 0).product_id

    # ------------------------------------------------------------------ tombol
    def _need_buyer(self):
        if not self.env.su and not self.env.user.has_group(BUYER):
            raise AccessError(self.env._('Dikerjakan oleh Pembelian.'))

    def action_receive(self):
        """Penerimaan biasa yang pemiliknya sudah terisi."""
        self.ensure_one()
        warehouse = self.env['stock.warehouse'].sudo().search([('company_id', '=', self.company_id.id)], limit=1)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Terima Barang Titipan'), 'res_model': 'stock.picking', 'views': [(False, 'form')],
                'context': {'default_picking_type_id': warehouse.in_type_id.id, 'default_partner_id': self.partner_id.id, 'default_consign_in': True, 'default_company_id': self.company_id.id}}

    def action_settle(self):
        """Semua yang laku sampai saat ini menjadi satu dokumen. Barisnya dikunci, jadi dua orang tidak menagihkan barang yang sama."""
        self.ensure_one()
        self._need_buyer()
        self.check_access('write')
        vendor = self.sudo()
        vendor._turn()
        return self.env['clickerp.consign.settlement'].sudo()._settle(vendor)._open_document()

    def _turn(self):
        """Kunci saja tidak cukup: proses yang datang belakangan masih membaca keadaan lama. Barisnya ditulis, supaya proses itu diulang dengan data terbaru."""
        self.lock_for_update()
        self.env.flush_all()
        self.env.invalidate_all()
        self.settle_no += 1
        self.env.flush_all()

    def action_open_sold(self):
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_consignment.action_sold'), 'domain': [('vendor_id', '=', self.id)], 'context': {'search_default_open': 1, 'search_default_by_product': 1}}

    def action_open_stock(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Barang Titipan di Kita'), 'res_model': 'stock.quant', 'domain': self._stock_domain(), 'views': [(self.env.ref('clickerp_consignment.view_owner_stock_list').id, 'list')]}

    def action_open_settlements(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Penagihan'), 'res_model': 'clickerp.consign.settlement', 'domain': [('vendor_id', '=', self.id)], 'views': [(False, 'list'), (False, 'form')]}


class ConsignVendorLine(models.Model):
    _name = 'clickerp.consign.vendor.line'
    _description = 'Harga Titip'
    _rec_name = 'product_id'

    vendor_id = fields.Many2one('clickerp.consign.vendor', required=True, index=True, ondelete='cascade')
    currency_id = fields.Many2one(related='vendor_id.currency_id')
    product_id = fields.Many2one('product.product', 'Barang', required=True, index=True, ondelete='restrict', domain="[('is_storable', '=', True)]")
    uom_id = fields.Many2one(related='product_id.uom_id', string='Satuan')
    price = fields.Float('Harga Titip', compute='_compute_price', store=True, readonly=False, precompute=True, digits='Product Price', help='Yang kita bayar ke pemasok untuk tiap barang yang laku. Dipakai untuk semua yang belum ditagihkan.')

    _product_unique = models.Constraint('unique(vendor_id, product_id)', 'Barang ini sudah ada di daftar harganya.')
    _price_positive = models.Constraint('CHECK(price >= 0)', 'Harga titip tidak boleh negatif.')

    @api.depends('product_id')
    def _compute_price(self):
        """Usul awal dari daftar harga pemasoknya, bila mata uangnya sama."""
        for line in self:
            if not line.price and line.product_id:
                vendor = line.vendor_id
                seller = line.product_id._select_seller(partner_id=vendor.partner_id, quantity=None)
                line.price = seller.price if seller and seller.currency_id == vendor.currency_id else 0

    def write(self, vals):
        before = {line: line.price for line in self} if 'price' in vals else {}
        res = super().write(vals)
        for line, old in before.items():
            if old != line.price:
                line.vendor_id.message_post(body=self.env._('Harga titip %(p)s: %(a)s menjadi %(b)s.', p=line.product_id.display_name, a=line.currency_id.format(old), b=line.currency_id.format(line.price)))
        return res
