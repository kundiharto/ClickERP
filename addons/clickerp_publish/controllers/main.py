from odoo import http
from odoo.http import request
from odoo.http.stream import content_disposition
from werkzeug.exceptions import NotFound

INLINE = ('image/png', 'image/jpeg', 'image/webp', 'image/gif', 'application/pdf')


class ServiceResult(http.Controller):

    @http.route('/clickerp_publish/hasil/<int:request_id>/<int:document_id>', type='http', auth='user', methods=['GET'], website=False)
    def result(self, request_id, document_id, **_kw):
        """Berkas hasil untuk orang yang boleh membaca permintaannya. Hanya versi yang disetujui, jadi draf tidak pernah keluar."""
        order = request.env['pi.creative.request'].browse(request_id).exists()
        if not order or not order.has_access('read'):
            raise NotFound()
        asset = order._approved_assets().filtered(lambda a: a.id == document_id)
        file = asset.pi_approved_version_id or asset
        if not asset or not file.datas:
            raise NotFound()
        content, kind = file.datas.content, asset.mimetype or 'application/octet-stream'
        return request.make_response(content, [('Content-Type', kind), ('Content-Length', str(len(content))), ('X-Content-Type-Options', 'nosniff'),
                                               ('Content-Disposition', content_disposition(asset.name, disposition_type='inline' if kind in INLINE else 'attachment'))])
