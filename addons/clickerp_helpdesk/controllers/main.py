from html import escape

from odoo import http
from werkzeug.exceptions import NotFound
from odoo.tools import is_html_empty
from odoo.http import request

from odoo.addons.clickerp_brand.lib.preview_bot import is_preview_bot

from ..models.ticket import RATINGS

CSS = ('<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#222}'
       'label{display:block;font-weight:600;margin:12px 0 4px}input,textarea,select{width:100%;padding:8px;box-sizing:border-box;border:1px solid #bbb;border-radius:4px}'
       'button{margin-top:14px;padding:8px 18px;border:0;border-radius:4px;background:#2563eb;color:#fff;cursor:pointer}'
       '.choice{font-weight:400}.choice input{width:auto}'
       '.card{border:1px solid #dde1e6;border-radius:8px;padding:14px;margin:12px 0}.muted{color:#666}.hp{position:absolute;left:-9999px}</style>')


def render(title, body):
    html = '<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>%s</head><body>%s</body></html>' % (
        escape(title), CSS, body)
    return request.make_response(html, [('Content-Type', 'text/html; charset=utf-8'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer')])


def csrf():
    return '<input type="hidden" name="csrf_token" value="%s"/>' % request.csrf_token()


class HelpdeskController(http.Controller):

    # ------------------------------------------------------------------ formulir publik
    def _team(self, team_id):
        team = request.env['clickerp.helpdesk.team'].sudo().browse(team_id).exists()
        return team if team and team.active and team.use_website_form and team.visibility == 'portal' else None

    def _form_fields(self, team):
        """Isian tambahan formulir publik (HTML). Diisi modul yang mengenal barangnya."""
        return ''

    def _form_extra(self, team, values):
        """Isi tiket dari isian tambahan itu, sekaligus pembeda antara satu keluhan dan keluhan lain."""
        return {}

    @http.route('/helpdesk/<int:team_id>', type='http', auth='public', methods=['GET'])
    def form(self, team_id, **kw):
        team = self._team(team_id)
        if not team:
            raise NotFound()
        body = ('<h1>%s</h1><p class="muted">%s</p><form method="post" action="/helpdesk/%s/submit">%s'
                '<label>Nama</label><input name="customer_name" required maxlength="120"/>'
                '<label>Email</label><input name="email" type="email" required maxlength="200"/>'
                '<label>Subjek</label><input name="subject" required maxlength="200"/>%s'
                '<label>Deskripsi</label><textarea name="description" rows="6" required maxlength="5000"></textarea>'
                '<div class="hp"><label>Jangan diisi</label><input name="website" tabindex="-1" autocomplete="off"/></div>'
                '<button type="submit">Kirim</button></form>') % (escape(team.name), escape(team.description or ''), team.id, csrf(), self._form_fields(team))
        return render(team.name, body)

    @http.route('/helpdesk/<int:team_id>/submit', type='http', auth='public', methods=['POST'])
    def submit(self, team_id, customer_name='', email='', subject='', description='', website='', **kw):
        team = self._team(team_id)
        if not team:
            raise NotFound()
        if website:  # honeypot
            return render('Terima kasih', '<h1>Terima kasih</h1>')
        email, subject = (email or '').strip()[:200], (subject or '').strip()[:200]
        if not email or '@' not in email or not subject or not (description or '').strip():
            return render('Data kurang', '<h1>Lengkapi data</h1><p><a href="/helpdesk/%s">Kembali</a></p>' % team.id)
        team._lock_public_form()
        partner = request.env['res.partner']._clickerp_find_or_create(email, customer_name)
        ticket = request.env['clickerp.helpdesk.ticket'].sudo()._clickerp_public_ticket(team, partner, email, subject, (description or '')[:5000], same=self._form_extra(team, kw))
        return render('Terima kasih', '<h1>Terima kasih</h1><p>Tiket Anda <b>%s</b> sudah kami terima.</p>' % escape(ticket.code))

    # ------------------------------------------------------------------ rating
    def _by_rating_token(self, token):
        return request.env['clickerp.helpdesk.ticket'].sudo().search([('rating_token', '=', token)], limit=1)

    @http.route('/helpdesk/rate/<string:token>/<int:score>', type='http', auth='public', methods=['GET'], readonly=True)
    def rate(self, token, score, **kw):
        """Tautan dari email. GET hanya menampilkan formulir, karena pratinjau tautan dan pemindai email juga membukanya."""
        ticket = self._by_rating_token(token)
        if not ticket or str(score) not in dict(RATINGS) or not ticket.team_id.use_rating:
            raise NotFound()
        choices = ''.join('<label class="choice"><input type="radio" name="score" value="%s"%s/> %s</label>' % (
            value, ' checked' if value == str(score) else '', escape(label)) for value, label in RATINGS)
        body = ('<h1>Bagaimana layanan kami?</h1><p class="muted">Penilaian baru tersimpan setelah Anda menekan “Kirim Penilaian”.</p>'
                '<form method="post" action="/helpdesk/rate/%s">%s%s<label>Komentar (opsional)</label><textarea name="comment" rows="4" maxlength="2000"></textarea>'
                '<button type="submit">Kirim Penilaian</button></form>') % (escape(token), csrf(), choices)
        return render('Penilaian Layanan', body)

    @http.route('/helpdesk/rate/<string:token>', type='http', auth='public', methods=['POST'])
    def rate_save(self, token, score='', comment='', **kw):
        ticket = self._by_rating_token(token)
        if not ticket or score not in dict(RATINGS) or not ticket.team_id.use_rating or is_preview_bot(request.httprequest.headers.get('User-Agent'), 'POST'):
            raise NotFound()
        ticket.submit_rating(score, comment)
        return render('Terima kasih', '<h1>Terima kasih atas penilaian Anda</h1>')

    # ------------------------------------------------------------------ portal pelanggan
    def _my_tickets(self, ticket_id=None):
        partner = request.env.user.partner_id.commercial_partner_id
        return request.env['clickerp.helpdesk.ticket'].sudo().search(
            [('partner_id', 'child_of', partner.id), *([('id', '=', ticket_id)] if ticket_id else [])], order='id desc', limit=200)

    def _portal_links(self):
        """[(alamat, nama)] halaman pelanggan yang saling terhubung."""
        return [('/my/tickets', 'Tiket Saya')]

    def _portal_nav(self, current=''):
        links = self._portal_links()
        return '<p>%s</p>' % ' · '.join('<b>%s</b>' % escape(name) if url == current else '<a href="%s">%s</a>' % (url, escape(name)) for url, name in links) if len(links) > 1 else ''

    def _ticket_info(self, ticket):
        """Keterangan tambahan di halaman tiket pelanggan (HTML)."""
        return ''

    @http.route('/my/tickets', type='http', auth='user', methods=['GET'])
    def my_tickets(self, **kw):
        rows = ''.join('<div class="card"><a href="/my/tickets/%s"><b>%s</b> %s</a><br/><span class="muted">%s</span></div>' % (
            t.id, escape(t.code or ''), escape(t.name), escape(t.stage_id.name or '')) for t in self._my_tickets())
        return render('Tiket Saya', '%s<h1>Tiket Saya</h1>%s' % (self._portal_nav('/my/tickets'), rows or '<p class="muted">Belum ada tiket.</p>'))

    @http.route('/my/tickets/<int:ticket_id>', type='http', auth='user', methods=['GET'])
    def my_ticket(self, ticket_id, **kw):
        ticket = self._my_tickets(ticket_id)
        if not ticket:
            raise NotFound()
        # Catatan internal juga bertipe komentar; yang tampil hanya percakapan dengan pelanggan
        messages = ''.join('<div class="card"><b>%s</b> <span class="muted">%s</span><div>%s</div></div>' % (
            escape(m.author_id.name or ''), m.date, m.body or '') for m in ticket.message_ids.filtered(
                lambda m: m.message_type == 'comment' and not m.is_internal and m.subtype_id and not m.subtype_id.internal).sorted('id'))
        close = ''
        if ticket.team_id.allow_customer_close and not ticket.closed:
            close = '<form method="post" action="/my/tickets/%s/close">%s<button type="submit">Tutup tiket</button></form>' % (ticket.id, csrf())
        reply = '<form method="post" action="/my/tickets/%s/reply">%s<label>Balasan</label><textarea name="message" rows="4" required></textarea><button type="submit">Kirim</button></form>' % (ticket.id, csrf())
        body = '%s<h1>%s %s</h1><p class="muted">Tahap: %s</p>%s%s%s%s%s' % (
            self._portal_nav(), escape(ticket.code or ''), escape(ticket.name), escape(ticket.stage_id.name or ''), self._ticket_info(ticket), '' if is_html_empty(ticket.description) else '<div class="card">%s</div>' % ticket.description, messages, reply, close)
        return render(ticket.name, body)

    @http.route('/my/tickets/<int:ticket_id>/reply', type='http', auth='user', methods=['POST'])
    def my_reply(self, ticket_id, message='', **kw):
        ticket = self._my_tickets(ticket_id)
        if not ticket or not message.strip():
            raise NotFound()
        ticket.with_context(mail_post_autofollow=True).message_post(
            body=escape(message[:5000]).replace('\n', '<br/>'), message_type='comment', subtype_xmlid='mail.mt_comment',
            author_id=request.env.user.partner_id.id)
        return request.redirect('/my/tickets/%s' % ticket.id)

    @http.route('/my/tickets/<int:ticket_id>/close', type='http', auth='user', methods=['POST'])
    def my_close(self, ticket_id, **kw):
        ticket = self._my_tickets(ticket_id)
        if not ticket:
            raise NotFound()
        ticket.action_customer_close()
        return request.redirect('/my/tickets/%s' % ticket.id)
