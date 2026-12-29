from odoo import api, fields, models, tools
from odoo.tools import format_date


class ConsignSold(models.Model):
    """Barang laku per pemasok, dibaca langsung dari pengiriman dan returnya. Tidak ada catatan kedua yang bisa berbeda."""
    _name = 'clickerp.consign.sold'
    _description = 'Barang Titipan Laku'
    _auto = False
    _order = 'date desc, id desc'

    vendor_id = fields.Many2one('clickerp.consign.vendor', 'Pemasok', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    move_line_id = fields.Many2one('stock.move.line', readonly=True)
    date = fields.Datetime('Tanggal', readonly=True)
    product_id = fields.Many2one('product.product', 'Barang', readonly=True)
    lot_id = fields.Many2one('stock.lot', 'Nomor Seri', readonly=True)
    reference = fields.Char('Pengiriman', readonly=True)
    order_id = fields.Many2one('sale.order', 'Pesanan', readonly=True)
    qty = fields.Float('Laku', digits='Product Unit', readonly=True, help='Retur pelanggan bertanda minus.')
    open_qty = fields.Float('Belum Ditagihkan', digits='Product Unit', readonly=True)
    currency_id = fields.Many2one('res.currency', readonly=True)
    price = fields.Float('Harga Titip', digits='Product Price', readonly=True, aggregator=None)
    amount = fields.Monetary('Nilai Belum Ditagihkan', readonly=True)

    _depends = {
        'stock.move.line': ['state', 'owner_id', 'quantity_product_uom', 'location_id', 'location_dest_id', 'date', 'product_id', 'lot_id', 'company_id', 'move_id', 'reference'], 'stock.move': ['sale_line_id'], 'sale.order.line': ['order_id'],
        'stock.location': ['usage'], 'res.partner': ['commercial_partner_id'], 'clickerp.consign.vendor': ['partner_id', 'company_id', 'currency_id'], 'clickerp.consign.vendor.line': ['vendor_id', 'product_id', 'price'],
        'clickerp.consign.settlement': ['cancelled'], 'clickerp.consign.settlement.line': ['settlement_id', 'move_line_id', 'qty'],
    }

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""CREATE VIEW clickerp_consign_sold AS
            SELECT x.*, x.qty - x.settled AS open_qty, COALESCE(p.price, 0) AS price, (x.qty - x.settled) * COALESCE(p.price, 0) AS amount
              FROM (SELECT l.id, l.id AS move_line_id, v.id AS vendor_id, v.company_id, v.currency_id, l.date, l.product_id, l.lot_id, m.reference, s.order_id,
                           CASE WHEN b.usage = 'customer' THEN l.quantity_product_uom ELSE -l.quantity_product_uom END AS qty, COALESCE(d.qty, 0) AS settled
                      FROM stock_move_line l
                      JOIN stock_move m ON m.id = l.move_id
                      JOIN stock_location a ON a.id = l.location_id
                      JOIN stock_location b ON b.id = l.location_dest_id
                      JOIN res_partner o ON o.id = l.owner_id
                      JOIN clickerp_consign_vendor v ON v.company_id = l.company_id AND v.partner_id = o.commercial_partner_id
                 LEFT JOIN sale_order_line s ON s.id = m.sale_line_id
                 LEFT JOIN (SELECT r.move_line_id, SUM(r.qty) AS qty FROM clickerp_consign_settlement_line r JOIN clickerp_consign_settlement t ON t.id = r.settlement_id
                             WHERE t.cancelled IS NOT TRUE GROUP BY r.move_line_id) d ON d.move_line_id = l.id
                     WHERE l.state = 'done' AND (b.usage = 'customer' AND a.usage NOT IN ('customer', 'supplier') OR a.usage = 'customer' AND b.usage NOT IN ('customer', 'supplier'))) x
         LEFT JOIN clickerp_consign_vendor_line p ON p.vendor_id = x.vendor_id AND p.product_id = x.product_id""")

    @api.depends('product_id', 'date')
    def _compute_display_name(self):
        for row in self:
            row.display_name = f'{row.product_id.display_name} · {format_date(self.env, row.date)}'
