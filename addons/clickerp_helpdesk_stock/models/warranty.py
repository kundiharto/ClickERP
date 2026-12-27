"""Barang yang pernah dikirim ke pelanggan dan masa garansinya. Dibaca sebagai sistem, dan hanya ringkasan tanpa harga yang keluar dari sini."""
import re

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools.sql import escape_like_value

PERIOD = re.compile(r'(\d{1,3})\s*(bulan|bln|months?|mos?|tahun|thn|th|years?|yrs?)\b', re.I)


def warranty_months(text):
    """Bulan garansi dari teks di penawaran, mis. "12 bln" atau "2 tahun". 0 bila tidak terbaca."""
    found = PERIOD.search(text or '')
    if not found:
        return 0
    return int(found[1]) * (12 if found[2].lower()[0] in 'ty' else 1)


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _delivered_domain(self, company, partner=None, product=None):
        domain = [('state', '=', 'done'), ('location_dest_id.usage', '=', 'customer'), ('location_id.usage', '!=', 'customer'),
                  ('quantity', '>', 0), ('company_id', '=', company.id)]
        if partner:
            # Pergerakannya dicari dulu: syarat ATAU lintas tabel membuat database menyisir seluruh riwayat pengiriman
            family = self.env['res.partner'].with_context(active_test=False).search([('commercial_partner_id', '=', partner.commercial_partner_id.id)]).ids
            pickings = self.env['stock.picking'].search([('partner_id', 'in', family)])
            orders = self.env['sale.order'].search([('partner_id', 'in', family)])
            domain.append(('move_id', 'in', (pickings.move_ids | orders.order_line.move_ids).ids))
        if product:
            domain.append(('product_id', '=', product.id))
        return domain

    def _delivery_customer(self):
        self.ensure_one()
        order = self.move_id.sale_line_id.order_id
        return (order.partner_id or self.picking_id.partner_id).commercial_partner_id

    def _delivery_date(self):
        """Tanggal kirim menurut zona waktu perusahaan."""
        self.ensure_one()
        tz = self.company_id.sudo().tz if 'tz' in self.company_id._fields else False
        return fields.Datetime.context_timestamp(self.with_context(tz=tz or self.env.user.tz or 'UTC'), self.date).date()

    def _delivery_returned(self):
        """Nomor seri yang sama sudah kembali dari pelanggan sesudah pengiriman ini."""
        self.ensure_one()
        return bool(self.lot_id) and bool(self.search_count([
            ('lot_id', '=', self.lot_id.id), ('state', '=', 'done'), ('location_id.usage', '=', 'customer'),
            ('location_dest_id.usage', '!=', 'customer'), '|', ('date', '>', self.date), '&', ('date', '=', self.date), ('id', '>', self.id)], limit=1))

    def _delivery_warranty(self):
        """(bulan, asal angkanya) menurut baris pesanan, lalu data produk."""
        self.ensure_one()
        line = self.move_id.sale_line_id
        months = warranty_months(line.quote_warranty)
        if months:
            return months, self.env._('pesanan %s', line.order_id.name)
        months = self.product_id.product_tmpl_id.quote_warranty_months
        return (months, self.env._('data produk')) if months else (0, '')

    @api.model
    def _delivered_serial(self, name, company, partner=None, product=None):
        """Pengiriman terakhir sebuah nomor seri. Nomor yang sama pada beberapa produk tidak ditebak: dipersempit dengan produk lalu pelanggan."""
        name = (name or '').strip()
        lines = self.search(self._delivered_domain(company) + [('lot_id.name', '=ilike', escape_like_value(name))],
                            order='date desc, id desc', limit=50) if name else self.browse()
        for narrow in (lambda l: product and l.product_id == product,
                       lambda l: partner and l._delivery_customer() == partner.commercial_partner_id):
            if len(lines.lot_id) > 1:
                lines = lines.filtered(narrow) or lines
        return lines[:1] if len(lines.lot_id) == 1 else self.browse()


def warranty_end(delivered_on, months):
    return delivered_on + relativedelta(months=months) if delivered_on and months else False
