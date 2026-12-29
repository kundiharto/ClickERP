"""Harga terakhir produk yang sama untuk pelanggan yang sama, langsung di baris penawaran.

Dibaca dari pesanan yang sudah dikonfirmasi dengan hak pembacanya sendiri. Biaya dan laba tidak pernah ikut."""
from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import SQL, format_date
from odoo.tools.misc import formatLang


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    last_price_day = fields.Datetime(related='order_id.date_order', string='Tanggal Pesanan')
    last_price_note = fields.Char('Harga Terakhir', compute='_compute_last_price_note', help='Harga bersih terakhir untuk pelanggan ini, dari pesanan yang sudah dikonfirmasi.')

    def _last_price_domain(self, orders=None):
        """Baris pesanan terkonfirmasi milik perusahaan pelanggan yang sama, termasuk cabang dan orang-orangnya."""
        order = (orders or self.order_id)[:1]
        return Domain([('state', '=', 'sale'), ('company_id', '=', order.company_id.id), ('display_type', '=', False), ('is_downpayment', '=', False), ('product_uom_qty', '>', 0), ('price_subtotal', '>', 0),
                       ('order_id.partner_id', 'child_of', order.partner_id.commercial_partner_id.id), ('order_id', 'not in', order._origin.ids)])

    @api.model
    def _last_price_ids(self, domain):
        """{id produk: id baris} dari pesanan yang tanggalnya paling baru. Hak pembacanya ikut disaring di pencariannya."""
        self.env['sale.order'].flush_model(['date_order'])
        query = self._search(domain)
        rows = self.env.execute_query(SQL("""SELECT DISTINCT ON (l.product_id) l.product_id, l.id FROM sale_order_line l JOIN sale_order o ON o.id = l.order_id
                                              WHERE l.id IN %s ORDER BY l.product_id, o.date_order DESC, l.id DESC""", query.subselect()))
        return dict(rows)

    @api.depends('product_id', 'order_id.partner_id', 'order_id.company_id')
    def _compute_last_price_note(self):
        self.last_price_note = False
        Line = self.env['sale.order.line']
        if not Line.has_access('read'):
            return
        for order, lines in self.filtered(lambda l: l.product_id and not l.display_type and not l.is_downpayment).grouped('order_id').items():
            if not order.partner_id:
                continue
            latest = Line._last_price_ids(lines._last_price_domain(order) & Domain('product_id', 'in', lines.product_id._origin.ids))
            for line in lines:
                last = Line.browse(latest.get(line.product_id._origin.id))
                line.last_price_note = last._last_price_text(line) if last else False

    def _last_price_text(self, line):
        """Pendek, supaya kolom Jumlah tidak terdesak. Mata uang dan satuannya disebut hanya bila berbeda; jumlahnya ada di riwayat."""
        self.ensure_one()
        price = self._quote_net_price()
        digits = 0 if self.currency_id.compare_amounts(price, round(price)) == 0 else 2
        amount = formatLang(self.env, price, digits=digits)
        if self.currency_id != line.currency_id:
            amount = f'{self.currency_id.name} {amount}'
        if self.product_uom_id != line.product_uom_id:
            amount = f'{amount}/{self.product_uom_id.name}'
        return f'{amount} · {format_date(self.env, fields.Datetime.context_timestamp(self, self.order_id.date_order).date(), date_format="d MMM y")}'

    def action_last_prices(self):
        """Semua penjualan produk ini ke pelanggan ini, yang terbaru di atas."""
        self.ensure_one()
        self.order_id.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.env._('%(product)s untuk %(partner)s', product=self.product_id.display_name, partner=self.order_id.partner_id.commercial_partner_id.name),
                'res_model': 'sale.order.line', 'views': [(self.env.ref('clickerp_quotation.view_last_price_list').id, 'list')], 'target': 'new',
                'domain': list(self._last_price_domain() & Domain('product_id', '=', self.product_id.id)), 'context': {'create': False, 'edit': False}}
