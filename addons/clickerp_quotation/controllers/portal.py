"""Portal pelanggan: hanya versi terbaru yang sudah dikirim yang dapat dibaca, ditandatangani, dan dibayar."""
from odoo.exceptions import AccessError, MissingError, ValidationError
from odoo.http import request, route

from odoo.addons.sale.controllers.portal import PaymentPortal
from odoo.addons.sale_management.controllers.portal import CustomerPortal


class QuoteVersionCheck:

    def _quote_seen_revision(self):
        """Versi yang sedang dibaca pelanggan, dititipkan di alamat tombol tanda tangan dan bayar."""
        value = request.httprequest.args.get('quote_version') or '0'
        return int(value) if value.isdigit() else -1

    def _quote_blocker(self, order_id, access_token):
        try:
            order = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            return False   # alur bawaan yang menjawab
        return order._quote_portal_blocker(self._quote_seen_revision())


class QuotationPortal(QuoteVersionCheck, CustomerPortal):

    @route()
    def portal_order_page(self, order_id, report_type=None, access_token=None, **kwargs):
        try:
            order = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            return super().portal_order_page(order_id, report_type=report_type, access_token=access_token, **kwargs)
        if order.quote_revising and self.env.user.share:
            return request.render('clickerp_quotation.portal_quote_revising', {
                'sale_order': order, 'message': order._quote_portal_blocker(), 'page_name': 'quote', 'salesperson': order.user_id})
        return super().portal_order_page(order_id, report_type=report_type, access_token=access_token, **kwargs)

    @route()
    def portal_quote_accept(self, order_id, access_token=None, name=None, signature=None):
        blocker = self._quote_blocker(order_id, access_token or request.httprequest.args.get('access_token'))
        if blocker:
            return {'error': blocker}
        return super().portal_quote_accept(order_id, access_token=access_token, name=name, signature=signature)

    @route()
    def portal_my_sale_order_download_edi(self, order_id=None, access_token=None, **kwargs):
        try:
            order = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            order = None
        if order and order.quote_revising:
            return request.redirect(order.get_portal_url())
        return super().portal_my_sale_order_download_edi(order_id=order_id, access_token=access_token, **kwargs)

    @route()
    def portal_quote_option_update(self, order_id, line_id, access_token=None, **kwargs):
        """Pilihan pelanggan terjadi setelah versi tersimpan, jadi perubahannya dicatat di riwayat penawaran."""
        line = self.env['sale.order.line'].sudo().browse(int(line_id)).exists()
        before = line.product_uom_qty
        result = super().portal_quote_option_update(order_id, line_id, access_token=access_token, **kwargs)
        if line and line.order_id.id == order_id and line.product_uom_qty != before:
            line.order_id.message_post(body=self.env._('Pelanggan mengubah jumlah %(p)s di portal: %(a)g menjadi %(b)g.',
                                                       p=line.product_id.name or line.name, a=before, b=line.product_uom_qty))
        return result

    def _get_payment_values(self, order_sudo, *args, **kwargs):
        values = super()._get_payment_values(order_sudo, *args, **kwargs)
        values['transaction_route'] = order_sudo.get_portal_url(suffix='/transaction', query_string=f'&quote_version={order_sudo.quote_revision}')
        return values


class QuotationPayment(QuoteVersionCheck, PaymentPortal):

    @route()
    def portal_order_transaction(self, order_id, access_token, **kwargs):
        blocker = self._quote_blocker(order_id, access_token)
        if blocker:
            raise ValidationError(blocker)
        return super().portal_order_transaction(order_id, access_token, **kwargs)
