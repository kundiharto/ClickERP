from html import escape

from odoo import http
from odoo.http import request

CSS = ('<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#222}'
       'label{display:block;font-weight:600;margin:12px 0 4px}input,textarea,select{width:100%;padding:8px;box-sizing:border-box;border:1px solid #bbb;border-radius:4px}'
       'button{margin-top:14px;padding:8px 18px;border:0;border-radius:4px;background:#2563eb;color:#fff;cursor:pointer}'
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

    @http.route('/helpdesk/<int:team_id>', type='http', auth='public', methods=['GET'])
    def form(self, team_id, **kw):
        team = self._team(team_id)
        if not team:
            return request.not_found()
        body = ('<h1>%s</h1><p class="muted">%s</p><form method="post" action="/helpdesk/%s/submit">%s'
                '<label>Nama</label><input name="customer_name" required maxlength="120"/>'
                '<label>Email</label><input name="email" type="email" required maxlength="200"/>'
                '<label>Subjek</label><input name="subject" required maxlength="200"/>'
                '<label>Deskripsi</label><textarea name="description" rows="6" required maxlength="5000"></textarea>'
                '<div class="hp"><label>Jangan diisi</label><input name="website" tabindex="-1" autocomplete="off"/></div>'
                '<button type="submit">Kirim</button></form>') % (escape(team.name), escape(team.description or ''), team.id, csrf())
        return render(team.name, body)

    @http.route('/helpdesk/<int:team_id>/submit', type='http', auth='public', methods=['POST'])
    def submit(self, team_id, customer_name='', email='', subject='', description='', website='', **kw):
        team = self._team(team_id)
        if not team:
            return request.not_found()
        if website:  # honeypot
            return render('Terima kasih', '<h1>Terima kasih</h1>')
        email, subject = (email or '').strip()[:200], (subject or '').strip()[:200]
        if not email or '@' not in email or not subject or not (description or '').strip():
            return render('Data kurang', '<h1>Lengkapi data</h1><p><a href="/helpdesk/%s">Kembali</a></p>' % team.id)
        Partner = request.env['res.partner'].sudo()
        partner = Partner.search([('email', '=ilike', email)], limit=1)
        if not partner:
            partner = Partner.create({'name': (customer_name or email)[:120], 'email': email})
        ticket = request.env['clickerp.helpdesk.ticket'].sudo().create({
            'name': subject, 'description': '<p>%s</p>' % escape((description or '')[:5000]).replace('\n', '<br/>'),
            'team_id': team.id, 'partner_id': partner.id, 'partner_email': email})
        return render('Terima kasih', '<h1>Terima kasih</h1><p>Tiket Anda <b>%s</b> sudah kami terima.</p>' % escape(ticket.code))

    # ------------------------------------------------------------------ rating
    def _by_rating_token(self, token):
        return request.env['clickerp.helpdesk.ticket'].sudo().search([('rating_token', '=', token)], limit=1)

    @http.route('/helpdesk/rate/<string:token>/<int:score>', type='http', auth='public', methods=['GET'])
    def rate(self, token, score, **kw):
        ticket = self._by_rating_token(token)
        if not ticket or str(score) not in ('5', '3', '1') or not ticket.team_id.use_rating:
            return request.not_found()
        ticket.submit_rating(str(score))
        body = ('<h1>Terima kasih atas penilaian Anda</h1><p class="muted">Tambahkan komentar (opsional):</p>'
                '<form method="post" action="/helpdesk/rate/%s/comment">%s<textarea name="comment" rows="4" maxlength="2000"></textarea>'
                '<button type="submit">Kirim komentar</button></form>') % (escape(token), csrf())
        return render('Rating', body)

    @http.route('/helpdesk/rate/<string:token>/comment', type='http', auth='public', methods=['POST'])
    def rate_comment(self, token, comment='', **kw):
        ticket = self._by_rating_token(token)
        if not ticket or not ticket.rating_score:
            return request.not_found()
        ticket.submit_rating(ticket.rating_score, comment)
        return render('Terima kasih', '<h1>Komentar tersimpan</h1>')

    # ------------------------------------------------------------------ portal pelanggan
    def _my_tickets(self):
        partner = request.env.user.partner_id.commercial_partner_id
        return request.env['clickerp.helpdesk.ticket'].sudo().search(
            [('partner_id', 'child_of', partner.id)], order='id desc', limit=200)

    @http.route('/my/tickets', type='http', auth='user', methods=['GET'])
    def my_tickets(self, **kw):
        rows = ''.join('<div class="card"><a href="/my/tickets/%s"><b>%s</b> %s</a><br/><span class="muted">%s</span></div>' % (
            t.id, escape(t.code or ''), escape(t.name), escape(t.stage_id.name or '')) for t in self._my_tickets())
        return render('Tiket Saya', '<h1>Tiket Saya</h1>%s' % (rows or '<p class="muted">Belum ada tiket.</p>'))

    @http.route('/my/tickets/<int:ticket_id>', type='http', auth='user', methods=['GET'])
    def my_ticket(self, ticket_id, **kw):
        ticket = self._my_tickets().filtered(lambda t: t.id == ticket_id)
        if not ticket:
            return request.not_found()
        messages = ''.join('<div class="card"><b>%s</b> <span class="muted">%s</span><div>%s</div></div>' % (
            escape(m.author_id.name or ''), m.date, m.body or '') for m in ticket.message_ids.filtered(
                lambda m: m.message_type == 'comment').sorted('id'))
        close = ''
        if ticket.team_id.allow_customer_close and not ticket.closed:
            close = '<form method="post" action="/my/tickets/%s/close">%s<button type="submit">Tutup tiket</button></form>' % (ticket.id, csrf())
        reply = '<form method="post" action="/my/tickets/%s/reply">%s<label>Balasan</label><textarea name="message" rows="4" required></textarea><button type="submit">Kirim</button></form>' % (ticket.id, csrf())
        body = '<h1>%s %s</h1><p class="muted">Tahap: %s</p><div class="card">%s</div>%s%s%s' % (
            escape(ticket.code or ''), escape(ticket.name), escape(ticket.stage_id.name or ''), ticket.description or '', messages, reply, close)
        return render(ticket.name, body)

    @http.route('/my/tickets/<int:ticket_id>/reply', type='http', auth='user', methods=['POST'])
    def my_reply(self, ticket_id, message='', **kw):
        ticket = self._my_tickets().filtered(lambda t: t.id == ticket_id)
        if not ticket or not message.strip():
            return request.not_found()
        ticket.with_context(mail_post_autofollow=True).message_post(
            body=escape(message[:5000]).replace('\n', '<br/>'), message_type='comment', subtype_xmlid='mail.mt_comment',
            author_id=request.env.user.partner_id.id)
        return request.redirect('/my/tickets/%s' % ticket.id)

    @http.route('/my/tickets/<int:ticket_id>/close', type='http', auth='user', methods=['POST'])
    def my_close(self, ticket_id, **kw):
        ticket = self._my_tickets().filtered(lambda t: t.id == ticket_id)
        if not ticket:
            return request.not_found()
        ticket.action_customer_close()
        return request.redirect('/my/tickets/%s' % ticket.id)
