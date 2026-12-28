"""Barang apa yang dilacak: diputuskan di kategori, dan boleh berbeda per produk."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools import format_date
from odoo.tools.sql import escape_like_value

CATEGORY_RULES = [('inherit', 'Ikuti kategori induk'), ('serial', 'Dilacak'), ('none', 'Tidak dilacak')]
PRODUCT_RULES = [('category', 'Ikuti kategori'), ('serial', 'Dilacak'), ('none', 'Tidak dilacak')]


class ProductCategory(models.Model):
    _inherit = 'product.category'

    serial_rule = fields.Selection(CATEGORY_RULES, 'Nomor Seri', required=True, default='inherit', tracking=True)
    serial_effective = fields.Selection([('serial', 'Dilacak'), ('none', 'Tidak dilacak')], 'Yang Berlaku', compute='_compute_serial_effective', store=True, recursive=True)

    @api.depends('serial_rule', 'parent_id.serial_effective')
    def _compute_serial_effective(self):
        for rec in self:
            rec.serial_effective = rec.parent_id.serial_effective if rec.serial_rule == 'inherit' else rec.serial_rule

    def _serial_guard(self, vals):
        """Manajer Gudang hanya menandai pelacakannya; nama, induk, dan akun tetap milik pengelola produk."""
        user = self.env.user
        if self.env.su or user.has_group('product.group_product_manager'):
            return
        manager = user.has_group('stock.group_stock_manager')
        if 'serial_rule' in vals and not manager:
            raise AccessError(self.env._('Hanya Manajer Gudang yang memilih barang yang dilacak.'))
        if manager and set(vals) - {'serial_rule'} and not user.has_group('sales_team.group_sale_manager'):
            raise AccessError(self.env._('Anda hanya dapat mengubah pelacakan nomor seri pada kategori produk.'))

    def write(self, vals):
        self._serial_guard(vals)
        if not {'serial_rule', 'parent_id'} & set(vals):
            return super().write(vals)
        Template = self.env['product.template']
        scope = [('categ_id', 'child_of', self.ids)]
        before = Template._serial_tracked(scope)
        res = super().write(vals)
        Template._serial_sync(scope, before)
        return res


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    serial_rule = fields.Selection(PRODUCT_RULES, 'Nomor Seri', required=True, default='category', tracking=True,
                                   help='Biasanya mengikuti kategorinya. Pilih sendiri untuk barang yang berbeda.')

    @api.model
    def _serial_wanted_domain(self):
        return Domain([('is_storable', '=', True), '|', ('serial_rule', '=', 'serial'), '&', ('serial_rule', '=', 'category'), ('categ_id.serial_effective', '=', 'serial')])

    def _serial_wanted(self):
        self.ensure_one()
        return self.serial_rule == 'serial' or self.serial_rule == 'category' and self.categ_id.serial_effective == 'serial'

    @api.model
    def _serial_tracked(self, domain):
        """Barang yang sekarang dilacak karena aturan ini. Yang ditandai orang di luar aturan tidak termasuk."""
        return self.env['product.template'].sudo().with_context(active_test=False).search(self._serial_wanted_domain() & Domain('tracking', '=', 'serial') & Domain(list(domain)))

    @api.model
    def _serial_sync(self, domain=(), before=None):
        """Cocokkan tanda pelacakan dengan aturannya. Menandai hanya setelah dimulai; melepas berlaku kapan saja."""
        Template, scope = self.env['product.template'].sudo().with_context(active_test=False), Domain(list(domain))
        if self.env['clickerp.serial.policy'].sudo().search_count([('running', '=', True)], limit=1):
            Template.search(self._serial_wanted_domain() & Domain('tracking', '=', False) & scope).write({'tracking': 'serial'})
        refused = Domain([('tracking', '=', 'serial'), '|', ('serial_rule', '=', 'none'), '&', ('serial_rule', '=', 'category'), ('categ_id.serial_effective', '=', 'none')])
        left = Template.search(refused & scope) | (before or Template).sudo().filtered(lambda t: t.tracking == 'serial' and not t._serial_wanted())
        numbered = self.env['stock.quant'].sudo().search([('product_id.product_tmpl_id', 'in', left.ids), ('lot_id', '!=', False), ('quantity', '>', 0),
                                                          ('location_id.usage', 'in', ('internal', 'transit'))]).product_id.product_tmpl_id
        if numbered:
            raise UserError(self.env._('Masih ada stok bernomor untuk %s. Kirim atau hitung ulang stoknya dulu, baru pelacakannya dimatikan.',
                                       ', '.join(numbered[:5].mapped('name')) + ('…' if len(numbered) > 5 else '')))
        left.write({'tracking': False})

    @api.model_create_multi
    def create(self, vals_list):
        templates = super().create(vals_list)
        templates._serial_sync([('id', 'in', templates.ids)])
        return templates

    def write(self, vals):
        if not {'serial_rule', 'categ_id', 'is_storable', 'type'} & set(vals):
            return super().write(vals)
        scope = [('id', 'in', self.ids)]
        before = self._serial_tracked(scope)
        res = super().write(vals)
        self._serial_sync(scope, before)
        return res


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _serial_free(self, picking_type=None):
        """Dilacak karena aturan ini, tetapi operasinya tidak meminta nomor: belum dimulai di perusahaan ini, dihentikan, atau dipilih “Tidak diminta”."""
        self.ensure_one()
        return self.tracking == 'serial' and self.product_tmpl_id._serial_wanted() and (not picking_type or picking_type.serial_mode in (False, 'off'))


    def _serial_lookup(self, number, location, company):
        """(nomor yang dikenal, stoknya di tempat asal). Ditolak bila barangnya sedang berada di tempat lain."""
        self.ensure_one()
        lot = self.env['stock.lot'].sudo().search([('product_id', '=', self.id), ('name', '=ilike', escape_like_value(number)), ('company_id', 'in', (False, company.id))], limit=1)
        Quant = self.env['stock.quant'].sudo()
        if not lot:
            return lot, Quant
        places = Quant.search([('lot_id', '=', lot.id), ('quantity', '>', 0)])
        inside = places.filtered(lambda q: q.location_id.usage in ('internal', 'transit'))
        if location.should_bypass_reservation():       # datang dari luar: tidak boleh sudah ada di gudang
            if inside:
                raise UserError(self.env._('Nomor %(n)s sudah ada di %(l)s.', n=lot.name, l=inside[0].location_id.display_name))
            return lot, Quant
        here = places.filtered(lambda q: q.location_id.parent_path.startswith(location.parent_path))
        if places and not here:
            if inside:
                raise UserError(self.env._('Nomor %(n)s masih ada di %(l)s, bukan di %(m)s.', n=lot.name, l=inside[0].location_id.display_name, m=location.display_name))
            last = self.env['stock.move.line'].sudo().search([('lot_id', '=', lot.id), ('state', '=', 'done')], order='date desc, id desc', limit=1)
            raise UserError(self.env._('Nomor %(n)s sudah tercatat keluar lewat %(d)s pada %(t)s. Periksa lagi nomornya.', n=lot.name,
                                       d=last.picking_id.name or last.reference or places[0].location_id.display_name, t=format_date(self.env, last.date)))
        return lot, here[:1]

    def _serial_old_stock(self, location, needed):
        """Unit tanpa nomor hanya bisa diambil dari stok yang belum bernomor. Bila semuanya sudah bernomor, berarti ada nomor yang salah atau terlewat."""
        self.ensure_one()
        if not needed or location.should_bypass_reservation():
            return
        here = self.env['stock.quant'].sudo().search([('product_id', '=', self.id), ('location_id', 'child_of', location.id), ('quantity', '>', 0)])
        numbered = here.filtered('lot_id')
        if numbered and sum((here - numbered).mapped('quantity')) < needed:
            raise UserError(self.env._('Stok %(p)s yang belum bernomor tidak cukup. Pakai nomor yang tersedia: %(a)s.', p=self.display_name,
                                       a=', '.join(numbered.lot_id[:5].mapped('name')) + ('…' if len(numbered.lot_id) > 5 else '')))


class StockLot(models.Model):
    _inherit = 'stock.lot'

    serial_placeholder = fields.Boolean('Pengganti Nomor', readonly=True, copy=False, help='Dibuat aplikasi untuk barang yang nomornya tidak diminta. Bukan nomor di alatnya.')

    @api.model
    def _serial_stand_in(self, product, name, company, count=1):
        """Layar perbaikan dan bongkar bawaan selalu menuntut nomor. Untuk barang yang nomornya tidak diminta, dipakai penanda dokumennya."""
        return self.sudo().create([{'name': f'{name}' if count == 1 else f'{name}/{number + 1}', 'product_id': product.id, 'company_id': company.id, 'serial_placeholder': True}
                                   for number in range(count)]).with_env(self.env)

    def _serial_dissolve(self):
        """Barang yang masih di gudang kembali menjadi stok tanpa nomor, supaya bisa diberi nomor aslinya saat dikirim."""
        Quant = self.env['stock.quant'].sudo()
        for quant in Quant.search([('lot_id', 'in', self.filtered('serial_placeholder').ids), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)]):
            place, quantity = dict(package_id=quant.package_id, owner_id=quant.owner_id), quant.quantity
            Quant._update_available_quantity(quant.product_id, quant.location_id, -quantity, lot_id=quant.lot_id, **place)
            Quant._update_available_quantity(quant.product_id, quant.location_id, quantity, lot_id=False, in_date=quant.in_date, **place)
