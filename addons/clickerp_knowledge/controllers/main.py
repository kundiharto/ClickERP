from html import escape

from odoo import http
from werkzeug.exceptions import NotFound
from odoo.http import request
from markupsafe import Markup


def render(title, body_html):
    html = ('<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><style>body{font-family:system-ui,sans-serif;max-width:820px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}'
            'img{max-width:100%%}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px}</style></head><body>%s</body></html>') % (
        escape(title), body_html)
    return request.make_response(html, [('Content-Type', 'text/html; charset=utf-8'), ('X-Content-Type-Options', 'nosniff'),
                                        ('Referrer-Policy', 'no-referrer'), ('Content-Security-Policy', "default-src 'none'; img-src * data:; style-src 'unsafe-inline'")])


class KnowledgeController(http.Controller):

    @http.route('/knowledge/share/<string:token>', type='http', auth='public', methods=['GET'])
    def share(self, token, **kw):
        art = request.env['clickerp.knowledge.article'].sudo().search(
            [('share_token', '=', token), ('share_to_web', '=', True), ('trashed', '=', False), ('is_template', '=', False)], limit=1)
        if not art:
            raise NotFound()
        return render(art.name, '<h1>%s %s</h1>%s' % (escape(art.icon or ''), escape(art.name), art.body or Markup('')))

    @http.route('/my/knowledge/<int:article_id>', type='http', auth='user', methods=['GET'])
    def portal_article(self, article_id, **kw):
        art = request.env['clickerp.knowledge.article'].search([('id', '=', article_id), ('trashed', '=', False)], limit=1)
        if not art:
            raise NotFound()
        art = art.sudo()
        return render(art.name, '<h1>%s %s</h1>%s' % (escape(art.icon or ''), escape(art.name), art.body or Markup('')))
