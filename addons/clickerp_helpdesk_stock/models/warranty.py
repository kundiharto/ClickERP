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


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_warranty_from = fields.Selection([('delivery', 'Tanggal kirim'), ('handover', 'Tanggal berita acara')], 'Garansi Dihitung Sejak', required=True, default='delivery',
                                              help='“Tanggal berita acara” berlaku untuk pesanan yang dipasang lewat proyek instalasi. Pesanan lain tetap memakai tanggal kirim.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_warranty_from = fields.Selection(related='company_id.clickerp_warranty_from', readonly=False, required=True)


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

    def _warranty_origin(self):
        """Pengiriman yang memulai garansi alat ini: penjualannya ke pelanggan itu, bukan pengiriman kembali setelah diservis.

        Yang ditelusuri hanya pengiriman beruntun ke pelanggan yang sama. Alat yang dijual lagi ke pelanggan lain mulai dari penjualan barunya."""
        self.ensure_one()
        if not self.lot_id or self.product_id.tracking != 'serial':
            move = self.move_id         # kiriman kembali setelah diservis adalah retur atas returnya
            while move.origin_returned_move_id:
                move = move.origin_returned_move_id
            lines = move.move_line_ids.filtered(lambda l: l.state == 'done' and l.location_dest_id.usage == 'customer')
            return lines.filtered(lambda l: l.lot_id == self.lot_id)[:1] or lines[:1] or self
        customer, chain = self._delivery_customer(), self.browse()
        earlier = self.search(self._delivered_domain(self.company_id) + [('lot_id', '=', self.lot_id.id), ('date', '<=', self.date)], order='date desc, id desc')
        for line in self | earlier:
            if line._delivery_customer() != customer:
                break
            chain |= line
        sold = chain.filtered(lambda l: l.move_id.sale_line_id and not l.move_id.origin_returned_move_id)
        return sold[:1] or chain[-1:] or self

    def _warranty_start(self):
        """(tanggal mulai, dasarnya) menurut pilihan perusahaan."""
        self.ensure_one()
        origin = self._warranty_origin()
        order = origin.move_id.sale_line_id.order_id
        if self.company_id.sudo().clickerp_warranty_from == 'handover' and 'install_project_id' in order._fields and order.install_project_id.install_handover_date:
            return self.company_id._clickerp_local_day(order.install_project_id.install_handover_date), self.env._('berita acara %s', order.name)
        return origin._delivery_date(), self.env._('pengiriman %s', origin.picking_id.name or '-')

    def _delivery_returned(self):
        """Nomor seri yang sama sudah kembali dari pelanggan sesudah pengiriman ini."""
        self.ensure_one()
        return bool(self.lot_id) and bool(self.search_count([
            ('lot_id', '=', self.lot_id.id), ('state', '=', 'done'), ('location_id.usage', '=', 'customer'),
            ('location_dest_id.usage', '!=', 'customer'), '|', ('date', '>', self.date), '&', ('date', '=', self.date), ('id', '>', self.id)], limit=1))

    def _delivery_warranty(self):
        """(bulan, asal angkanya) menurut baris pesanan yang menjualnya, lalu data produk."""
        self.ensure_one()
        line = self._warranty_origin().move_id.sale_line_id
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
        if len(lines.lot_id) != 1:
            return self.browse()
        if lines.lot_id.product_id.tracking != 'serial':        # satu lot bisa terkirim ke banyak pelanggan; yang terakhir belum tentu pelanggan ini
            mine = lines.filtered(lambda l: partner and l._delivery_customer() == partner.commercial_partner_id)
            if mine or len({l._delivery_customer() for l in lines}) > 1 and not partner:
                return mine[:1]
        return lines[:1]


def warranty_end(delivered_on, months):
    return delivered_on + relativedelta(months=months) if delivered_on and months else False
