"""Dua daftar kerja Pembelian, dibaca langsung dari pengiriman pesanan: yang belum diproses, dan yang ternyata sudah ada stoknya.

Satu baris per pengiriman, jadi komponen paket tampil sendiri-sendiri. Harga jual tidak ikut dibaca."""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL, format_amount, format_date


class SupplyRow(models.AbstractModel):
    _name = 'clickerp.supply.row'
    _description = 'Baris Pasokan Pesanan'
    _rec_name = 'order_name'
    _order = 'need_date, order_name, id'

    product_id = fields.Many2one('product.product', 'Produk', readonly=True)
    qty = fields.Float('Jumlah', digits='Product Unit', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    order_name = fields.Char('Untuk Pesanan', readonly=True)
    partner_name = fields.Char('Pelanggan', readonly=True)
    need_date = fields.Datetime('Jadwal Kirim', readonly=True)
    vendor_id = fields.Many2one('res.partner', 'Pemasok', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)

    def _supply_qty(self):
        """Kolom jumlah di gerakan stok, dan syarat tambahannya."""
        raise NotImplementedError

    @property
    def _table_sql(self) -> SQL:
        (column, extra), Move = self._supply_qty(), self.env['stock.move']
        return SQL("""(
            SELECT m.id, m.product_id, m.%(column)s AS qty, t.uom_id, o.name AS order_name, c.name AS partner_name,
                   COALESCE(m.date_deadline, m.date) AS need_date, v.partner_id AS vendor_id, m.company_id
              FROM stock_move m
              JOIN sale_order_line l ON l.id = m.sale_line_id
              JOIN sale_order o ON o.id = l.order_id
              JOIN res_partner c ON c.id = o.partner_id
              JOIN product_product p ON p.id = m.product_id
              JOIN product_template t ON t.id = p.product_tmpl_id
         LEFT JOIN LATERAL (
                    SELECT s.partner_id FROM product_supplierinfo s JOIN res_partner r ON r.id = s.partner_id AND r.active
                     WHERE s.product_tmpl_id = t.id AND (s.product_id IS NULL OR s.product_id = p.id) AND (s.company_id IS NULL OR s.company_id = m.company_id)
                       AND (s.date_start IS NULL OR s.date_start <= CURRENT_DATE) AND (s.date_end IS NULL OR s.date_end >= CURRENT_DATE)
                  ORDER BY s.product_id IS NULL, s.sequence, s.min_qty DESC, s.price, s.id LIMIT 1) v ON TRUE
             WHERE m.%(column)s > 0 AND m.state IN ('waiting', 'confirmed', 'partially_available') AND %(extra)s)
        """, column=SQL.identifier(column), extra=extra, to_flush=[Move._fields[name] for name in (column, 'state', 'date', 'date_deadline', 'sale_line_id')])

    def _check_buyer(self):
        if not self.env.su and not self.env.user.has_group('purchase.group_purchase_user'):
            raise AccessError(self.env._('Bagian ini dikerjakan oleh Pembelian.'))
        rows = self.exists()        # daftar yang lama terbuka bisa memuat baris yang sudah diproses orang lain
        rows.check_access('read')
        return rows


class SupplyNeed(models.Model):
    _name = 'clickerp.supply.need'
    _inherit = ['clickerp.supply.row']
    _description = 'Kebutuhan Pesanan'
    _auto = False

    def _supply_qty(self):
        # barang yang dirakit sendiri dan tidak punya pemasok menjadi urusan Produksi
        return 'supply_open_qty', SQL("""t.purchase_ok AND (v.partner_id IS NOT NULL OR NOT EXISTS (
            SELECT 1 FROM mrp_bom b WHERE b.product_tmpl_id = t.id AND b.type = 'normal' AND b.active AND (b.product_id IS NULL OR b.product_id = p.id)))""")

    def action_create_rfq(self):
        """Satu draf per pemasok. Barang yang belum punya pemasok ditanyakan dulu, sebelum ada yang dibuat."""
        rows = self._check_buyer()
        vendors = {row.id: row.vendor_id for row in rows}
        moves = self._still_open(rows.ids)
        loose = moves.filtered(lambda m: not vendors[m.id])
        if not loose:
            return self._create_rfq(moves, vendors)
        wizard = self.env['clickerp.supply.vendor'].create({'move_ids': moves.ids, 'line_ids': [Command.create({'product_id': product.id, 'qty': sum(group.mapped('supply_open_qty')), **self._last_vendor(product, group.company_id[:1])}) for product, group in loose.grouped('product_id').items()]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pilih Pemasok'), 'res_model': wizard._name, 'res_id': wizard.id, 'views': [(False, 'form')], 'target': 'new'}

    @api.model
    def _last_vendor(self, product, company):
        """Pemasok terakhirnya masih diketahui walau harganya sudah lewat masa berlaku. Diusulkan, bukan dipilihkan diam-diam."""
        last = self.env['product.supplierinfo'].sudo().search([
            ('product_tmpl_id', '=', product.product_tmpl_id.id), ('product_id', 'in', (product.id, False)), ('company_id', 'in', (company.id, False)), ('partner_id.active', '=', True), ('date_end', '!=', False)], order='date_end desc, id desc', limit=1)
        if not last:
            return {}
        return {'vendor_id': last.partner_id.id, 'note': self.env._('Harga terakhir %(p)s, berlaku sampai %(d)s.', p=format_amount(self.env, last.price, last.currency_id), d=format_date(self.env, last.date_end))}

    @api.model
    def _still_open(self, move_ids):
        """Kebutuhannya dihitung ulang saat tombol diklik, karena daftar di layar bisa sudah lama terbuka."""
        moves = self.env['stock.move'].sudo().browse(move_ids).exists()
        self.env['clickerp.supply.link']._lock(moves)
        moves.sale_line_id._sync_supply()
        left = moves.filtered(lambda m: m.supply_open_qty > 0)
        if not left:
            raise UserError(self.env._('Kebutuhan ini sudah diproses atau stoknya sudah cukup. Muat ulang daftarnya.'))
        return left

    @api.model
    def _create_rfq(self, moves, vendors):
        Link, Order = self.env['clickerp.supply.link'], self.env['purchase.order'].with_context(supply_skip=True)
        moves, orders = moves._supply_sorted(), self.env['purchase.order']
        for (company, vendor, warehouse), group in moves.grouped(lambda m: (m.company_id, vendors[m.id], m.location_id.warehouse_id)).items():
            order = Order.with_company(company).create({
                'partner_id': vendor.id, 'company_id': company.id, 'user_id': self.env.user.id, 'origin': ', '.join(dict.fromkeys(group.sale_line_id.order_id.mapped('name'))),
                **({'picking_type_id': warehouse.in_type_id.id} if warehouse.in_type_id else {}),
                'order_line': [Command.create({'product_id': product.id, 'product_qty': sum(items.mapped('supply_open_qty')), 'uom_id': product.uom_id.id}) for product, items in group.grouped('product_id').items()]})
            Link._link(order.order_line, group)
            orders |= order.with_env(self.env)
        moves.sale_line_id.order_id._sync_ready_date()
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Permintaan Pembelian'), 'res_model': 'purchase.order', 'target': 'current'}
        if len(orders) == 1:
            return {**action, 'res_id': orders.id, 'views': [(False, 'form')]}
        return {**action, 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', orders.ids)]}


class SupplyRelease(models.Model):
    _name = 'clickerp.supply.release'
    _inherit = ['clickerp.supply.row']
    _description = 'Pesanan yang Stoknya Sudah Ada'
    _auto = False

    purchase_name = fields.Char('Menunggu PO', compute='_compute_purchase_name')

    def _supply_qty(self):
        return 'supply_stock_qty', SQL('TRUE')

    def _compute_purchase_name(self):
        for row in self:
            row.purchase_name = ', '.join(self.env['stock.move'].sudo().browse(row.id).exists()._supply_purchase_lines().order_id.mapped('name'))

    def action_take_from_stock(self):
        moves, Link = self.env['stock.move'].sudo().browse(self._check_buyer().ids).exists(), self.env['clickerp.supply.link']
        Link._lock(moves)
        free = moves.browse()
        for company in moves.company_id:
            free |= Link._releasable_moves(company) & moves
        if not free:
            raise UserError(self.env._('Stoknya sudah berubah: barangnya sudah disisihkan atau dipakai pesanan lain. Muat ulang daftarnya.'))
        Link._take_from_stock(free)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
