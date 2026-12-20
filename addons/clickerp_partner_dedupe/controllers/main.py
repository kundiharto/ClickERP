from odoo import http
from odoo.http import request


class PartnerDedupeController(http.Controller):
    """Tipis: semua logika di partner.dedupe.service / partner.place.service. Semua rute butuh login."""

    @http.route('/clickerp_dedupe/candidates', type='jsonrpc', auth='user', methods=['POST'])
    def candidates(self, payload, exclude_id=None, company_id=None):
        svc = request.env['partner.dedupe.service']
        return {'candidates': svc.find_candidates(payload or {}, exclude_id=exclude_id or None, company_id=company_id or None),
                'mode': svc.get_config()['mode'], 'place': request.env['partner.place.service'].public_config()}

    @http.route('/clickerp_dedupe/place/autocomplete', type='jsonrpc', auth='user', methods=['POST'])
    def place_autocomplete(self, query=''):
        return request.env['partner.place.service'].autocomplete(query)

    @http.route('/clickerp_dedupe/place/details', type='jsonrpc', auth='user', methods=['POST'])
    def place_details(self, place_id=''):
        return request.env['partner.place.service'].details(place_id)
