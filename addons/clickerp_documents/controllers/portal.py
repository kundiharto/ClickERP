from odoo import fields, http
from odoo.http import request
from werkzeug.exceptions import NotFound
from odoo.http.stream import content_disposition


class DocumentsPortal(http.Controller):

    def _my_docs(self):
        """Dokumen yang dibagikan kepada kontak pengguna (langsung atau lewat folder), tanpa izin kedaluwarsa."""
        env = request.env(su=True)
        today = fields.Date.context_today(env['clickerp.documents.permission'])
        perms = env['clickerp.documents.permission'].search([
            ('partner_id', '=', request.env.user.partner_id.id),
            '|', ('expire_date', '=', False), ('expire_date', '>=', today)])
        docs = perms.document_id
        if perms.folder_id:
            docs |= env['clickerp.documents.document'].search([('folder_id', 'child_of', perms.folder_id.ids)])
        return docs.filtered(lambda d: d.type != 'request' and d.active)

    @http.route('/my/documents', type='http', auth='user', website=True)
    def my_documents(self, **kw):
        return request.render('clickerp_documents.portal_my_documents', {
            'documents': self._my_docs(), 'page_name': 'documents'})

    @http.route('/my/documents/<int:doc_id>/download', type='http', auth='user')
    def my_document_download(self, doc_id, **kw):
        doc = self._my_docs().filtered(lambda d: d.id == doc_id)
        if not doc:
            raise NotFound()
        if doc.type == 'url' and doc.url:
            return request.redirect(doc.url, local=False)
        if not doc.datas:
            raise NotFound()
        content = doc.datas.content
        return request.make_response(content, [
            ('Content-Type', doc.mimetype or 'application/octet-stream'), ('Content-Length', str(len(content))),
            ('Content-Disposition', content_disposition(doc.name)), ('X-Content-Type-Options', 'nosniff')])
