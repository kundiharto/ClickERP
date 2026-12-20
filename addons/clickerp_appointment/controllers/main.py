from html import escape

from odoo import fields, http
from werkzeug.exceptions import NotFound
from odoo.exceptions import UserError
from odoo.http import request

CSS = ('<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#222}label{display:block;font-weight:600;margin:12px 0 4px}'
       'input,textarea,select{width:100%;padding:8px;box-sizing:border-box;border:1px solid #bbb;border-radius:4px}button{padding:8px 16px;border:0;border-radius:4px;background:#2563eb;color:#fff;cursor:pointer;margin:4px 6px 0 0}'
       '.slot{background:#e0ecff;color:#1e3a8a}.slot.sel{background:#1e3a8a;color:#fff}.card{border:1px solid #dde1e6;border-radius:8px;padding:14px;margin:12px 0}'
       '.msg{padding:10px;border-radius:4px;margin-top:10px}.err{background:#fee2e2}.ok{background:#dcfce7}.muted{color:#666}</style>')


def render(title, body, script=''):
    html = '<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>%s</head><body>%s%s</body></html>' % (
        escape(title), CSS, body, script)
    return request.make_response(html, [('Content-Type', 'text/html; charset=utf-8'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer')])


class AppointmentController(http.Controller):

    def _type(self, type_id):
        appt = request.env['clickerp.appointment.type'].sudo().browse(type_id).exists()
        return appt if appt and appt.active and appt.published else None

    @http.route('/appointment', type='http', auth='public', methods=['GET'])
    def index(self, **kw):
        types = request.env['clickerp.appointment.type'].sudo().search([('published', '=', True)])
        rows = ''.join('<div class="card"><a href="/appointment/%s"><b>%s</b></a><br/><span class="muted">%s jam · %s</span></div>' % (
            t.id, escape(t.name), t.duration, escape(t.location or '')) for t in types)
        return render('Janji Temu', '<h1>Janji Temu</h1>%s' % (rows or '<p class="muted">Belum ada jadwal tersedia.</p>'))

    @http.route('/appointment/<int:type_id>', type='http', auth='public', methods=['GET'])
    def page(self, type_id, **kw):
        appt = self._type(type_id)
        if not appt:
            raise NotFound()
        questions = ''
        for q in appt.question_ids:
            tag = ('<textarea data-q="%s" rows="3"></textarea>' if q.kind == 'text' else '<input data-q="%s" type="text"/>') % q.id
            if q.kind == 'select':
                tag = '<select data-q="%s"><option value=""></option>%s</select>' % (q.id, ''.join(
                    '<option>%s</option>' % escape(o.strip()) for o in (q.options or '').split(',') if o.strip()))
            questions += '<label>%s%s</label>%s' % (escape(q.name), ' *' if q.required else '', tag)
        guests = '<label>Jumlah tamu</label><input id="guests" type="number" min="1" value="1"/>' if appt.book_on == 'resource' else ''
        body = ('<h1>%s</h1><div>%s</div><div class="card"><label>Pilih tanggal</label><input id="date" type="date"/>'
                '<div id="slots" class="muted">Pilih tanggal untuk melihat waktu tersedia.</div></div>'
                '<div class="card" id="form" style="display:none"><h3>Data Anda</h3><p id="chosen" class="muted"></p>'
                '<label>Nama *</label><input id="name" maxlength="120"/><label>Email *</label><input id="email" type="email" maxlength="200"/>'
                '<label>Telepon</label><input id="phone" maxlength="40"/>%s%s<div id="msg"></div><button id="book" type="button">Pesan</button></div>') % (
            escape(appt.name), appt.intro_message or '', guests, questions)
        script = '<script>window.APPT_ID=%s;window.APPT_MIN=%r;window.APPT_MAX=%r;</script><script src="/clickerp_appointment/static/src/public/appointment.js"></script>' % (
            appt.id, str(fields.Date.context_today(appt)), str(fields.Date.add(fields.Date.context_today(appt), days=appt.max_schedule_days)))
        return render(appt.name, body, script)

    @http.route('/appointment/<int:type_id>/slots', type='jsonrpc', auth='public', methods=['POST'])
    def slots(self, type_id, date_from=None, days=7, guests=1, **kw):
        appt = self._type(type_id)
        if not appt:
            return {'ok': False, 'error': 'Tidak tersedia.'}
        try:
            start = fields.Date.to_date(date_from)
            days = max(1, min(int(days), 14))
            slots = appt.get_slots(start, start + __import__('datetime').timedelta(days=days - 1), int(guests or 1))
        except (UserError, ValueError, TypeError) as exc:
            return {'ok': False, 'error': str(exc)}
        if appt.assign_method == 'visitor':
            names = {a.id: a.name for a in appt._assignees()}
            for slot in slots:
                slot['assignees'] = [{'id': i, 'name': names.get(i, '')} for i in slot['assignee_ids']]
        for slot in slots:
            slot.pop('assignee_ids', None) if appt.assign_method != 'visitor' else None
        return {'ok': True, 'slots': slots, 'choose': appt.assign_method == 'visitor'}

    @http.route('/appointment/<int:type_id>/book', type='jsonrpc', auth='public', methods=['POST'])
    def book(self, type_id, start=None, name='', email='', phone='', guests=1, answers=None, assignee_id=None, **kw):
        appt = self._type(type_id)
        if not appt:
            return {'ok': False, 'error': 'Tidak tersedia.'}
        try:
            booking = appt.book(start, name, email, phone, guests, answers if isinstance(answers, dict) else {}, assignee_id)
        except (UserError, ValueError, TypeError) as exc:
            return {'ok': False, 'error': str(exc)}
        return {'ok': True, 'token': booking.token, 'state': booking.state}

    def _booking(self, token):
        return request.env['clickerp.appointment.booking'].sudo().search([('token', '=', token)], limit=1)

    @http.route('/appointment/booking/<string:token>', type='http', auth='public', methods=['GET'])
    def booking(self, token, **kw):
        booking = self._booking(token)
        if not booking:
            raise NotFound()
        labels = dict(booking._fields['state'].selection)
        msg = booking.type_id.confirmation_message or ''
        cancel = ''
        if booking.state in ('pending', 'confirmed'):
            cancel = '<button id="cancel" type="button">Batalkan janji temu</button><div id="msg"></div>'
        body = ('<h1>%s</h1><div class="card"><p>Status: <b>%s</b></p><p>Waktu (UTC): %s – %s</p><p>Lokasi: %s</p><p>Nama: %s</p></div><div>%s</div>%s') % (
            escape(booking.type_id.name), escape(labels[booking.state]), booking.start, booking.stop, escape(booking.type_id.location or '-'),
            escape(booking.name), msg, cancel)
        script = '<script>window.BOOKING_TOKEN=%r;</script><script src="/clickerp_appointment/static/src/public/appointment.js"></script>' % token
        return render('Janji Temu', body, script)

    @http.route('/appointment/booking/<string:token>/cancel', type='jsonrpc', auth='public', methods=['POST'])
    def cancel(self, token, **kw):
        booking = self._booking(token)
        if not booking:
            return {'ok': False, 'error': 'Tidak ditemukan.'}
        try:
            booking.visitor_cancel()
        except UserError as exc:
            return {'ok': False, 'error': str(exc)}
        return {'ok': True}
