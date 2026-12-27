import io
import zipfile
from html import escape

from odoo import fields, http
from werkzeug.exceptions import NotFound
from odoo.http import request
from odoo.http.stream import content_disposition


class DocumentsController(http.Controller):

    def _share_target(self, token):
        env = request.env(su=True)
        doc = env['clickerp.documents.document'].search([('access_token', '=', token), ('link_access', '!=', 'none')], limit=1)
        if doc:
            return doc, None
        folder = env['clickerp.documents.folder'].search([('access_token', '=', token), ('link_access', '!=', 'none')], limit=1)
        return None, folder

    def _serve(self, doc):
        if doc.type == 'url' and doc.url:
            return request.redirect(doc.url, local=False)
        if not doc.datas:
            raise NotFound()
        content = doc.datas.content
        headers = [('Content-Type', doc.mimetype or 'application/octet-stream'),
                   ('Content-Length', str(len(content))),
                   ('Content-Disposition', content_disposition(doc.name)),
                   ('X-Content-Type-Options', 'nosniff')]
        return request.make_response(content, headers)

    @http.route('/documents/share/<string:token>', type='http', auth='public', website=False)
    def share(self, token, **kw):
        doc, folder = self._share_target(token)
        if doc:
            return self._serve(doc)
        if folder:
            env = request.env(su=True)
            docs = env['clickerp.documents.document'].search([
                ('folder_id', '=', folder.id), ('access_internal', '!=', 'none'), ('type', '!=', 'request'), ('follow_source', '=', False)])
            rows = ''.join('<li><a href="/documents/share/%s/%s">%s</a></li>' % (
                escape(token), d.id, escape(d.name)) for d in docs)
            body = '<html><head><meta charset="utf-8"><title>%s</title></head><body><h1>%s</h1><ul>%s</ul></body></html>' % (
                escape(folder.name), escape(folder.name), rows or '<li>Folder kosong.</li>')
            return request.make_response(body, [('Content-Type', 'text/html; charset=utf-8')])
        raise NotFound()

    @http.route('/documents/share/<string:token>/<int:doc_id>', type='http', auth='public', website=False)
    def share_file(self, token, doc_id, **kw):
        _doc, folder = self._share_target(token)
        if not folder:
            raise NotFound()
        env = request.env(su=True)
        doc = env['clickerp.documents.document'].search([
            ('id', '=', doc_id), ('folder_id', '=', folder.id), ('access_internal', '!=', 'none'), ('follow_source', '=', False)], limit=1)
        if not doc:
            raise NotFound()
        return self._serve(doc)

    @http.route('/documents/zip/<int:folder_id>', type='http', auth='user')
    def zip_folder(self, folder_id, **kw):
        folder = request.env['clickerp.documents.folder'].browse(folder_id).exists()
        if not folder or not folder.has_access('read'):
            raise NotFound()
        docs = request.env['clickerp.documents.document'].search(
            [('folder_id', 'child_of', folder.id), ('type', '=', 'binary')])
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for d in docs:
                if d.datas:
                    path = '/'.join((d.folder_id.complete_path if hasattr(d.folder_id, 'complete_path') else d.folder_id.name,
                                     d.name))
                    zf.writestr(path, d.datas.content)
        headers = [('Content-Type', 'application/zip'),
                   ('Content-Disposition', content_disposition('%s.zip' % folder.name))]
        return request.make_response(buf.getvalue(), headers)
