"""Unduhan laporan. Hak, cakupan, dan perusahaan diperiksa di `clickerp.sales.report.export`."""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.stream import content_disposition

PARAMS = ('kind', 'year', 'number', 'scope', 'report_id')


class SalesReportController(http.Controller):
    @http.route('/clickerp/laporan-penjualan/<string:page>.<string:file_type>', type='http', auth='user', methods=['GET'], readonly=False)
    def download(self, page, file_type, **params):
        if page not in ('team', 'user', 'executive'):
            return request.not_found()
        company = request.httprequest.cookies.get('cids', '').replace('-', ',').split(',')[0]
        export = request.env['clickerp.sales.report.export']
        if company.isdigit() and int(company) in request.env.user.company_ids.ids:
            export = export.with_company(int(company)).with_context(allowed_company_ids=[int(company)])
        try:
            content, mimetype, name = export._export(file_type, page, {k: v for k, v in params.items() if k in PARAMS and v})
        except (AccessError, UserError) as error:
            return request.make_response(str(error), [('Content-Type', 'text/plain; charset=utf-8')], status=403 if isinstance(error, AccessError) else 400)
        return request.make_response(content, [('Content-Type', mimetype), ('Content-Length', len(content)), ('Content-Disposition', content_disposition(name)), ('X-Content-Type-Options', 'nosniff'), ('Cache-Control', 'no-store')])
