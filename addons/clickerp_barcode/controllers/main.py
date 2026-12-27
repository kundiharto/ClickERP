from odoo import http
from odoo.http import request
from werkzeug.exceptions import NotFound

# Metode layanan yang boleh dipanggil dari browser (daftar putih).
PUBLIC_METHODS = {
    'get_config', 'get_home', 'list_documents', 'get_document', 'resolve', 'scan', 'update_line', 'delete_line',
    'add_product', 'search_products', 'validate', 'cancel', 'put_in_pack', 'count_get', 'count_scan', 'count_paste', 'count_set',
    'count_discard', 'count_apply', 'search_records', 'print_action', 'link_barcode', 'request_barcode',
}


class BarcodeController(http.Controller):

    @http.route('/clickerp_barcode/rpc/<string:method>', type='jsonrpc', auth='user', methods=['POST'])
    def rpc(self, method, **kwargs):
        """Pintu tunggal JSON-RPC ke `clickerp.barcode.service` (hanya metode di daftar putih)."""
        if method not in PUBLIC_METHODS:
            raise NotFound()
        return getattr(request.env['clickerp.barcode.service'], method)(**kwargs)
