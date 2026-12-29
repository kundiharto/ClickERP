"""Stock Status di penawaran. Draf selalu dihitung dari stok saat dibaca; begitu keluar dari draf, isinya dibekukan supaya sama dengan yang
dipegang pelanggan. Hari indent yang tertulis menjadi lama waktu barisnya saat pesanan dikonfirmasi."""
import math
import re

from odoo import api, fields, models

READY = 'Ready'
AUTO = re.compile(r'^(?:Ready(?: (?P<ready>[\d.]+), sisanya Indent(?: (?P<rest>\d+) hari)?)?|Indent(?: (?P<days>\d+) hari)?)$')
PROMISE = re.compile(r'(?:(?:-|–|s/d|sampai)\s*)?(\d+)\s*(hari kerja|hari|minggu|bulan)', re.I)
UNIT_DAYS = {'hari': 1, 'hari kerja': 7 / 5, 'minggu': 7, 'bulan': 30}
LONGEST = 3650


def promised_days(text):
    """Hari yang dijanjikan di teks indent: “Indent 45 hari”, “Indent 2-3 minggu”. Tanpa angka berarti 0."""
    if 'indent' not in (text or '').lower():
        return 0
    days = [math.ceil(int(number[:6]) * UNIT_DAYS[unit.lower()]) for number, unit in PROMISE.findall(text)]
    return min(max(days, default=0), LONGEST)


def whole(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    quote_stock_notice = fields.Text('Stok Berubah', compute='_compute_quote_stock_notice')

    @api.depends('state', 'order_line.quote_stock_saved')
    def _compute_quote_stock_notice(self):
        """Barang yang dijanjikan Ready di penawaran terkirim, tetapi stoknya sekarang kurang dari yang dijanjikan."""
        for order in self:
            lines = []
            for line in order.order_line if order.state == 'sent' else ():
                match = AUTO.match(line.quote_stock_saved or '')
                if not match or not line.quote_stock_saved.startswith(READY) or not line.product_id.is_storable:
                    continue
                promised = float(match['ready']) if match['ready'] else line.product_uom_qty
                if line._quote_ready_qty() < promised:
                    lines.append(self.env._('%(product)s: di penawaran “%(old)s”, sekarang “%(new)s”.', product=line.product_id.display_name,
                                            old=line.quote_stock_saved, new=line._quote_stock_text()))
            order.quote_stock_notice = '\n'.join(lines) or False

    def _quote_freeze_stock(self):
        """Dipanggil tepat sebelum draf berubah status: yang tampil sekarang menjadi isi tetap."""
        for line in self.filtered(lambda o: o.state == 'draft').order_line:
            line.quote_stock_saved = line.quote_stock_status

    def _quote_apply_lead(self):
        """Hari indent yang dijanjikan menjadi lama waktu baris, dan barang yang Ready tidak memakai lama waktu produknya.
        Lama waktu yang sudah diubah sales tidak ditimpa."""
        for line in self.order_line:
            days = line._quote_lead_days()
            if days is not None and line.customer_lead == line._quote_default_lead():
                line.customer_lead = days

    def _quote_release_lead(self):
        """Pesanan yang dibuka lagi dihitung ulang dari stok, bukan dari janji lamanya."""
        for line in self.filtered(lambda o: o.state != 'draft').order_line:
            if line.customer_lead == promised_days(line.quote_stock_saved) and (line.customer_lead or line.quote_stock_saved == READY):
                line.customer_lead = line._quote_default_lead()

    def _quote_restore_stock(self, version):
        """Isi beku dikembalikan dari versi yang dipegang pelanggan, untuk membatalkan revisi."""
        texts = {line.source_id: line.stock_status for line in version.line_ids}
        for line in self.order_line:
            line.quote_stock_saved = texts.get(line.id, False)


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    quote_stock_status = fields.Char('Stock Status', compute='_compute_quote_stock_status', inverse='_inverse_quote_stock_status', readonly=False,
                                     help='Mengikuti stok selama penawaran masih draf: Ready bila cukup, Indent beserta lama waktunya bila belum. '
                                          'Setelah dikirim, isinya tetap seperti yang dibaca pelanggan. Teks yang Anda ketik sendiri tidak ditimpa; kosongkan untuk kembali otomatis.')
    quote_stock_manual = fields.Char('Stock Status Ketikan', copy=False)
    quote_stock_saved = fields.Char('Stock Status Tetap', compute='_compute_quote_stock_saved', store=True, readonly=False, precompute=True, copy=False)

    # ------------------------------------------------------------------ yang tampil dan tercetak
    @api.depends('quote_stock_saved', 'quote_stock_manual', 'product_id', 'product_uom_qty', 'product_uom_id', 'display_type', 'is_downpayment', 'order_id.state',
                 'order_id.warehouse_id', 'order_id.order_line.product_id', 'order_id.order_line.product_uom_qty', 'order_id.order_line.sequence')
    @api.depends_context('quote_stock_saved')
    def _compute_quote_stock_status(self):
        keep = self.env.context.get('quote_stock_saved')
        for line in self:
            if not line._quote_has_stock_status():
                line.quote_stock_status = False
            elif line.order_id.state != 'draft':
                line.quote_stock_status = line.quote_stock_saved
            else:
                same = not line._origin.product_id or line._origin.product_id == line.product_id
                line.quote_stock_status = same and line.quote_stock_manual or (line.quote_stock_saved if keep else line._quote_stock_text())

    @api.depends('product_id', 'product_uom_qty', 'product_uom_id')
    def _compute_quote_stock_saved(self):
        """Setelah keluar dari draf, dihitung hanya untuk baris baru dan untuk jumlah yang diubah pelanggan di portal. Baris pesanan yang sudah
        dikonfirmasi tidak dihitung lagi: barangnya sudah ia pesan sendiri."""
        for line in self:
            state = line.order_id.state
            fresh = state not in (False, 'draft') and not line._origin.id or state == 'sent' and not line.quote_stock_manual and AUTO.match(line.quote_stock_saved or '')
            line.quote_stock_saved = (line._quote_has_stock_status() and line._quote_stock_text()) if fresh else line.quote_stock_saved

    def _inverse_quote_stock_status(self):
        for line, text in [(line, (line.quote_stock_status or '').strip()) for line in self]:
            if line.order_id.state == 'draft':
                line.quote_stock_manual = text if line._quote_stock_typed(text) else False
            else:
                line.quote_stock_saved = text or False
        self.invalidate_recordset(['quote_stock_status'], flush=False)   # yang ditampilkan balik adalah hasilnya, bukan ketikannya

    @api.onchange('quote_stock_status')
    def _onchange_quote_stock_status(self):
        for line in self.filtered(lambda l: l.order_id.state == 'draft' and l._quote_has_stock_status()):
            text = (line.quote_stock_status or '').strip()
            line.quote_stock_manual = text if line._quote_stock_typed(text) else False
            line.quote_stock_status = line.quote_stock_manual or line._quote_stock_text()

    def _quote_stock_typed(self, text):
        """Teks yang memang diketik. Layar mengirim balik hasil hitungannya sendiri, jadi bentuk otomatis baru dianggap ketikan bila harinya berbeda."""
        match = AUTO.match(text)
        if not text or not match or not self.product_id.is_storable:
            return bool(text)
        days = match['days'] or match['rest']
        return bool(days) and int(days) != self._quote_indent_days()

    def write(self, vals):
        changed = self.filtered(lambda l: l.product_id.id != vals['product_id']) if vals.get('product_id') else self.browse()
        if changed and 'quote_stock_manual' not in vals:
            changed.filtered('quote_stock_manual').quote_stock_manual = False
        result = super().write(vals)
        for line in changed.filtered(lambda l: l.order_id.state != 'draft') if 'quote_stock_status' not in vals else ():
            line.quote_stock_saved = line._quote_has_stock_status() and line._quote_stock_text()
        return result

    # ------------------------------------------------------------------ hitungan
    def _quote_has_stock_status(self):
        return bool(self.product_id and not self.display_type and not self.is_downpayment)

    def _quote_stock_product(self):
        order = self.order_id
        return self.product_id.sudo().with_company(order.company_id or self.env.company).with_context(warehouse_id=order.warehouse_id.id or False, sale_ready_only=True)

    def _quote_product_qty(self):
        return self.product_uom_id._compute_quantity(self.product_uom_qty, self.product_id.uom_id) if self.product_uom_id else self.product_uom_qty

    def _quote_ready_qty(self):
        """Jumlah baris ini, dalam satuannya, yang bisa diambil dari stok bebas setelah baris di atasnya mengambil bagiannya."""
        self.ensure_one()
        free = self._quote_stock_product().free_qty
        for other in self.order_id.order_line:
            if other == self or other._origin and other._origin == self._origin:
                break
            if other.product_id == self.product_id and not other.display_type:
                free -= other._quote_product_qty()
        needed = self._quote_product_qty()
        if free - needed > -1e-6:
            return self.product_uom_qty
        if free <= 0:
            return 0.0
        unit = self.product_uom_id
        ready = self.product_id.uom_id._compute_quantity(free, unit, rounding_method='DOWN') if unit else free
        return math.floor(ready) if float(self.product_uom_qty).is_integer() else ready

    def _quote_stock_text(self):
        self.ensure_one()
        if not self.product_id.is_storable:   # jasa dan barang yang stoknya tidak dihitung hanya memuat ketikan sales
            return False
        ready = self._quote_ready_qty()
        if ready >= self.product_uom_qty:
            return READY
        days = self._quote_indent_days()
        indent = f'Indent {days} hari' if days else 'Indent'
        layout = self._quote_stock_layout()
        return f'{READY} {whole(ready)}, sisanya {indent}' if ready > 0 and (not layout or layout.stock_partial) else indent

    def _quote_stock_layout(self):
        return self.env['clickerp.quotation.layout']._for(self.order_id.company_id or self.env.company)

    def _quote_indent_days(self):
        """Lama indent: versi penawaran produk, lalu Lama Waktu produk, lalu lama kirim pemasok utamanya."""
        self.ensure_one()
        product = self._quote_stock_product()
        days = self._quote_version().lead_time_days or product.sale_delay
        if days:
            return int(days)
        layout = self._quote_stock_layout()
        delay = product._get_filtered_sellers(quantity=None)[:1].delay if not layout or layout.stock_vendor_lead else 0
        return delay if delay > 1 else 0   # 1 adalah bawaan kolomnya di pemasok, bukan janji

    # ------------------------------------------------------------------ jadwal kirim
    def _quote_default_lead(self):
        return self.product_id.with_company(self.company_id).sale_delay or 0

    def _quote_lead_days(self, text=None):
        """Hari yang dijanjikan menurut status stoknya: 0 bila Ready, None bila statusnya tidak menyebut waktu."""
        self.ensure_one()
        text = self.quote_stock_status if text is None else text
        return 0 if text == READY else promised_days(text) or None

    @api.depends('product_id', 'company_id')
    def _compute_customer_lead(self):
        super()._compute_customer_lead()
        for line in self.filtered(lambda l: l.order_id.state == 'sale' and l._quote_has_stock_status()):
            days = line._quote_lead_days(line._quote_stock_text() or '')
            line.customer_lead = line.customer_lead if days is None else days

    def _expected_date(self):
        """Sebelum dikonfirmasi, perkiraan kirimnya sudah memakai hari indent yang tertulis."""
        date = super()._expected_date()
        if self.order_id.state in ('draft', 'sent') and self.customer_lead == self._quote_default_lead():
            days = self._quote_lead_days()
            return date if days is None else fields.Datetime.add(date, days=days - self.customer_lead)
        return date
