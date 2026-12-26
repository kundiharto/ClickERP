"""Alamat Pusat Panduan. Hak dan penyaringan diperiksa di `clickerp.help.service`; di sini galatnya hanya diterjemahkan menjadi status HTTP."""
from odoo import http
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request

from ..models.feedback import TooManyRequests

HEADERS = [('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')]
STATUS = ((AccessError, 403), (MissingError, 404), (TooManyRequests, 429), (UserError, 400))


def answer(method, *args):
    try:
        return request.make_json_response(getattr(request.env['clickerp.help.service'], method)(*args), headers=HEADERS)
    except UserError as error:
        status = next(code for kind, code in STATUS if isinstance(error, kind))
        return request.make_json_response({'error': status, 'message': error.args[0]}, headers=HEADERS, status=status)


def page(method, *args):
    """Untuk alamat yang dibuka orang: galat menjadi halaman galat biasa."""
    try:
        getattr(request.env['clickerp.help.service'], method)(*args)
    except AccessError:
        return http.Response(status=403, response='Halaman ini hanya untuk peran tertentu.', content_type='text/plain; charset=utf-8')
    except UserError:
        return request.not_found()
    return None


class HelpController(http.Controller):
    @http.route('/help', type='http', auth='user', methods=['GET'], readonly=True)
    def home(self, **_params):
        return page('_require_internal') or request.redirect('/odoo/help')

    @http.route('/help/<string:code>', type='http', auth='user', methods=['GET'], readonly=True)
    def case(self, code, **_params):
        # setelah lolos pemeriksaan, kodenya hanya berisi huruf besar, angka, dan tanda hubung
        return page('_open', code) or request.redirect(f'/odoo/help?kasus={code}')

    @http.route('/clickerp_help/catalog', type='http', auth='user', methods=['GET'], readonly=True)
    def catalog(self, **_params):
        return answer('get_catalog')

    @http.route('/clickerp_help/case/<string:code>', type='http', auth='user', methods=['GET'], readonly=True)
    def case_data(self, code, **_params):
        return answer('get_case', code)

    @http.route('/clickerp_help/route', type='http', auth='user', methods=['GET'], readonly=True)
    def for_route(self, route='', action_id='', model='', **_params):
        return answer('get_tutorials_for_route', route, int(action_id) if action_id.isdecimal() and len(action_id) < 10 else None, model)

    @http.route('/clickerp_help/onboarding', type='http', auth='user', methods=['GET'], readonly=True)
    def onboarding(self, role=None, **_params):
        return answer('get_onboarding_checklist', role)

    @http.route('/clickerp_help/friction', type='http', auth='user', methods=['GET'], readonly=True)
    def friction(self, **_params):
        return answer('get_friction')

    @http.route('/clickerp_help/feedback', type='http', auth='user', methods=['POST'])
    def feedback(self, tutorial_id='', note='', **_params):
        return answer('send_feedback', tutorial_id, note)
