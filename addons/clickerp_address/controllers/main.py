from odoo import http
from odoo.http import request

LEVEL_FILTERS = ('country_id', 'state_id', 'city_id', 'district_id')


def _svc():
    return request.env['clickerp.address.service']


class AddressController(http.Controller):
    """Tipis: semua logika ada di AddressService. Semua rute butuh login."""

    @http.route('/clickerp/address/config', type='jsonrpc', auth='user', methods=['POST'])
    def config(self, country_id=False):
        country = request.env['res.country'].browse(country_id or 0).exists()
        return {'country': country.clickerp_config() if country else None,
                'global': {'external_parser': _svc().external_parser_enabled()}}

    @http.route('/clickerp/address/lookup', type='jsonrpc', auth='user', methods=['POST'])
    def lookup(self, level, q='', limit=10, **kw):
        return _svc().lookup(level, q, limit=limit, **{k: v for k, v in kw.items() if k in LEVEL_FILTERS})

    @http.route('/clickerp/address/reverse_zip', type='jsonrpc', auth='user', methods=['POST'])
    def reverse_zip(self, country_id, zip):  # noqa: A002
        return _svc().reverse_lookup_by_postal_code(country_id, zip)

    @http.route('/clickerp/address/validate', type='jsonrpc', auth='user', methods=['POST'])
    def validate(self, values, partial=False):
        svc = _svc()
        res = svc.validate(values)
        res['formatted'] = svc.format_address(values)
        res['duplicates'] = svc.detect_duplicate_addresses(values)
        return res

    @http.route('/clickerp/address/parse', type='jsonrpc', auth='user', methods=['POST'])
    def parse(self, raw, country_id=False):
        return _svc().parse_raw_address(raw, country_id or None)

    @http.route('/clickerp/address/external_parse', type='jsonrpc', auth='user', methods=['POST'])
    def external_parse(self, raw, country_id=False):
        return _svc().external_parse(raw, country_id or None)

    @http.route('/clickerp/address/hygiene/summary', type='jsonrpc', auth='user', methods=['POST'])
    def hygiene_summary(self):
        return _svc().hygiene_summary()

    @http.route('/clickerp/address/hygiene/review', type='jsonrpc', auth='user', methods=['POST'])
    def hygiene_review(self, status='needs_review', limit=50, offset=0):
        return _svc().hygiene_review_list(status, limit, offset)

    @http.route('/clickerp/address/hygiene/duplicates', type='jsonrpc', auth='user', methods=['POST'])
    def hygiene_duplicates(self, limit=50):
        return _svc().hygiene_duplicates(limit)
