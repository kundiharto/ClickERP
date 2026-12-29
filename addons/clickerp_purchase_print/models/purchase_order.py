"""Semua yang tercetak di surat pembelian, sudah berupa teks siap tampil."""
from odoo import fields, models
from odoo.tools import format_date, is_html_empty

from odoo.addons.clickerp_quotation.lib.terbilang import terbilang
from odoo.addons.clickerp_quotation.models.sale_order import split_lines

WORDS = {
    'id': {'order': 'Order Pembelian', 'rfq': 'Permintaan Penawaran', 'cancel': 'Order Pembelian (Batal)', 'draft': 'Order Pembelian (Rancangan)', 'vendor': 'Kepada:', 'ship': 'Kirim ke:', 'date': 'Tanggal', 'number': 'Nomor',
           'planned': 'Tiba Paling Lambat', 'reference': 'Referensi Anda', 'buyer': 'Pembeli', 'phone': 'Telepon', 'email': 'Email', 'incoterm': 'Incoterm', 'payment': 'Pembayaran',
           'item': 'Barang', 'qty': 'Jumlah', 'price': 'Harga Satuan', 'discount': 'Disc.%', 'taxes': 'Pajak', 'amount': 'Jumlah Harga', 'untaxed': 'Total Sebelum Pajak', 'tax': 'Pajak', 'total': 'Total',
           'words': 'Terbilang:', 'note': 'Catatan', 'conditions': 'Syarat Pembelian', 'billing': 'Penagihan', 'made': 'Dibuat oleh', 'approved': 'Disetujui oleh', 'accepted': 'Dikonfirmasi pemasok',
           'your_code': 'Kode Anda: %s', 'expected': 'Diperlukan', 'page': 'Halaman'},
    'en': {'order': 'Purchase Order', 'rfq': 'Request for Quotation', 'cancel': 'Purchase Order (Cancelled)', 'draft': 'Purchase Order (Draft)', 'vendor': 'Vendor:', 'ship': 'Ship to:', 'date': 'Date', 'number': 'Number',
           'planned': 'Required By', 'reference': 'Your Reference', 'buyer': 'Buyer', 'phone': 'Phone', 'email': 'Email', 'incoterm': 'Incoterm', 'payment': 'Payment',
           'item': 'Description', 'qty': 'Qty', 'price': 'Unit Price', 'discount': 'Disc.%', 'taxes': 'Taxes', 'amount': 'Amount', 'untaxed': 'Total Without Taxes', 'tax': 'Taxes', 'total': 'Total',
           'words': '', 'note': 'Notes', 'conditions': 'Terms and Conditions', 'billing': 'Invoicing', 'made': 'Prepared by', 'approved': 'Approved by', 'accepted': 'Confirmed by vendor',
           'your_code': 'Your code: %s', 'expected': 'Required', 'page': 'Page'},
}
LOCALE = {'id': 'id_ID', 'en': 'en_US'}


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _letter_language(self, layout):
        self.ensure_one()
        return layout.language if layout.language in WORDS else 'id' if (self.partner_id.lang or 'id_ID').startswith('id') else 'en'

    def _letter_ship_to(self):
        """Alamat kirim langsung ke pelanggan bila ada, selain itu gudang penerimanya."""
        self.ensure_one()
        partner = self.dest_address_id or self.picking_type_id.warehouse_id.partner_id or self.company_id.partner_id
        return self._letter_address(partner)

    def _letter_address(self, partner):
        city = ' '.join(filter(None, (partner.city, partner.state_id.name, partner.zip)))
        name = partner.name or partner.parent_id.name or partner.commercial_partner_id.name
        return {'name': name, 'lines': [t for t in (partner.street, partner.street2, city, partner.country_id.name) if t], 'phone': partner.phone or ''}

    def _letter_approver(self, layout):
        """Nama tetap dari pengaturan, atau yang menyetujui order ini lewat Persetujuan."""
        self.ensure_one()
        if layout.approver_name:
            return layout.approver_name
        request = self.env['clickerp.approval.request'].sudo().search([('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', 'approved')], order='id desc', limit=1)
        return ', '.join(request.approver_ids.filtered(lambda a: a.status == 'approved').user_id.mapped('name'))

    def _letter_data(self, rfq=False):
        self.ensure_one()
        order = self.sudo()
        company, partner = order.company_id, order.partner_id
        layout, brand = self.env['clickerp.purchase.layout']._for(company), self.env['clickerp.quotation.layout']._for(company)
        lang = order._letter_language(layout)
        words, rupiah = WORDS[lang], order.currency_id.name == 'IDR'
        day = lambda value: format_date(self.env, fields.Datetime.context_timestamp(order, value).date(), lang_code=LOCALE[lang], date_format='dd MMM y') if value else ''
        vendor = order._letter_address(partner)
        vendor['name'] = partner.commercial_partner_id.name or partner.name
        vendor['contact'] = partner.name if partner.parent_id and not partner.is_company else ''
        lines = order.order_line.filtered(lambda l: l.display_type or l.product_qty)
        info = [(words['date'], day(order.date_approve if order.state == 'purchase' and order.date_approve else order.date_order)), (words['number'], order.name),
                (words['planned'], day(order.date_planned)), (words['reference'], order.partner_ref or ''), (words['buyer'], order.user_id.name or ''),
                (words['phone'], order.user_id.partner_id.phone or company.phone or ''), (words['email'], order.user_id.email or company.email or ''),
                (words['incoterm'], ' '.join(filter(None, (order.incoterm_id.code, order.incoterm_location))))]
        conditions = split_lines((lang == 'en' and layout.conditions_en) or layout.conditions)
        signs = [(words['made'], order.user_id.name or '') if layout.sign_buyer else None, (words['approved'], order._letter_approver(layout)) if layout.sign_approver else None,
                 (words['accepted'], '') if layout.sign_vendor else None]
        return {
            't': words, 'rfq': rfq, 'title': words['cancel'] if order.state == 'cancel' else words['rfq'] if rfq else words['order'] if order.state == 'purchase' else words['draft'],
            'logo': brand.logo or company.logo, 'tagline': brand.tagline or '', 'vendor': vendor, 'ship': order._letter_ship_to(), 'info': [row for row in info if row[1]],
            'lines': [order._letter_row(line, words, layout, lang, day) for line in lines], 'show_discount': any(line.discount for line in lines), 'symbol': order.currency_id.symbol, 'digits': order.currency_id.decimal_places if not rupiah else 2,
            'words': terbilang(order.amount_total) if layout.show_words and company.display_invoice_amount_total_words and rupiah and lang == 'id' and not rfq else '',
            'note': order.note if not is_html_empty(order.note) else False, 'payment': order.payment_term_id.with_context(lang=LOCALE[lang]).name or '',
            'conditions': conditions, 'billing': split_lines(layout.invoice_note), 'signs': [] if rfq else [sign for sign in signs if sign],
            'footer_logo': brand.footer_logo, 'footer_name': brand.footer_name or company.name,
            'footer_address': split_lines(brand.footer_address) or order._letter_address(company.partner_id)['lines'], 'footer_phone': brand.footer_phone or company.phone,
            'footer_fax': brand.footer_fax, 'footer_email': brand.footer_email or company.email, 'footer_website': brand.footer_website or company.website,
        }

    def _letter_row(self, line, words, layout, lang, day):
        if line.display_type:
            return {'type': line.display_type, 'text': line.name}
        number = lambda value, digits=2 if self.currency_id.name == 'IDR' else self.currency_id.decimal_places: f'{value:,.{digits}f}'
        # Harga satuan boleh lebih teliti daripada mata uangnya, misalnya USD 0,0125; angkanya tidak boleh terpotong.
        least = max(2 if self.currency_id.name == 'IDR' else self.currency_id.decimal_places, self.env['decimal.precision'].precision_get('Product Price'))
        digits = next((d for d in range(least, 7) if round(line.price_unit, d) == round(line.price_unit, 6)), 6)
        product, seller = line.product_id, self.env['product.supplierinfo']
        if layout.show_vendor_code and product:
            # Hanya kode untuk varian dan perusahaan ini; kode varian lain membuat pemasok mengirim barang yang salah.
            mine = product.seller_ids._get_filtered_supplier(self.company_id, product).filtered(lambda s: s.partner_id.commercial_partner_id == self.partner_id.commercial_partner_id and s.product_code)
            seller = (line.selected_seller_id & mine) or mine.filtered(lambda s: s.product_id == product)[:1] or mine[:1]
        text = line.with_context(lang=LOCALE[lang]).label or product.with_context(lang=LOCALE[lang]).display_name or ''
        qty = f'{line.product_qty:,.4f}'.rstrip('0').rstrip('.')
        return {'type': False, 'text': text, 'code': words['your_code'] % seller.product_code if seller and seller.product_code not in text else '',
                'qty': f'{qty} {line.uom_id.with_context(lang=LOCALE[lang]).name or ""}'.strip(), 'price': number(line.price_unit, digits), 'discount': f'{line.discount:.2f}'.rstrip('0').rstrip('.'),
                'taxes': ', '.join(line.tax_ids.mapped(lambda tax: tax.invoice_label or tax.name)), 'amount': number(line.price_subtotal), 'expected': day(line.date_planned)}
