"""Garansi di portal pelanggan. Dibaca sebagai sistem, jadi isinya disusun di sini satu per satu: tanpa biaya, catatan, maupun alasan internal."""
from html import escape
from urllib.parse import urlencode

from dateutil.relativedelta import relativedelta
from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request
from odoo.tools import format_date

from odoo.addons.clickerp_helpdesk.controllers.main import HelpdeskController, csrf, render

PAGE = 50
CHECKING = 'Sedang kami periksa'
PROGRESS = {'draft': 'Permintaan perbaikan sudah kami terima', 'confirmed': 'Alat sedang diperbaiki', 'done': 'Perbaikan selesai', 'cancel': 'Perbaikan dibatalkan. Tim kami akan menghubungi Anda'}


def day(value):
    return format_date(request.env, value, lang_code='id_ID', date_format='d MMMM y')


def rows(pairs):
    return ''.join('<div><span class="muted">%s:</span> %s</div>' % (escape(label), escape(str(text))) for label, text in pairs if text)


def left(until, today):
    """Sisa waktu yang mudah dibaca, mis. "1 tahun 2 bulan"."""
    gap = relativedelta(until, today)
    parts = [f'{gap.years} tahun' if gap.years else '', f'{gap.months} bulan' if gap.months else '']
    return ' '.join(filter(None, parts)) or (f'{gap.days} hari' if gap.days else 'hari ini hari terakhir')


class WarrantyPortal(HelpdeskController):

    def _warranty_companies(self):
        return request.env['clickerp.warranty.policy'].sudo().search([('portal', '=', True)]).company_id

    def _portal_links(self):
        links = super()._portal_links()
        return [*links, ('/my/units', 'Alat Saya')] if self._warranty_companies() else links

    # ------------------------------------------------------------------ halaman tiket
    def _ticket_info(self, ticket):
        info = super()._ticket_info(ticket)
        if (ticket.company_id or request.env.company) not in self._warranty_companies():
            return info
        owner = ticket.partner_id.commercial_partner_id
        line, unit = ticket.delivery_line_id, ticket.unit_id
        holder = line._delivery_customer() if line else unit.partner_id if unit else owner
        known = ticket.product_id and owner == holder == request.env.user.partner_id.commercial_partner_id
        checking = '' if ticket.closed else CHECKING        # setelah tiketnya ditutup tidak ada lagi yang diperiksa
        pairs = []
        if known:
            pairs += [('Barang', ticket.product_id.name), ('Nomor seri', ticket.serial), ('Garansi', self._warranty_words(ticket, checking))]
        elif ticket.customer_serial:    # nomor yang tidak dikenal dan nomor milik orang lain dijawab sama; nomor yang diketik agen tidak disebut
            pairs += [('Nomor seri yang Anda tulis', ticket.customer_serial), ('Garansi', checking)]
        for repair in ticket.repair_ids.sorted('id'):
            covered = ', ditanggung garansi' if known and repair.under_warranty and repair.state != 'cancel' else ''
            pairs.append(('Perbaikan', PROGRESS.get(repair.state, CHECKING) + covered))
        for sent in ticket.return_case_ids.replacement_id.filtered(lambda p: p.state != 'cancel'):
            pairs.append(('Unit pengganti', f'Sudah dikirim {day(sent.date_done)}' if sent.state == 'done' else 'Sedang disiapkan'))
        return info + ('<div class="card">%s</div>' % rows(pairs) if pairs else '')

    def _warranty_words(self, ticket, checking):
        policy = request.env['clickerp.warranty.policy']._for(ticket.company_id or request.env.company)
        if ticket.claim_result == 'rejected':
            return 'Keputusannya disampaikan oleh tim kami'
        if ticket.claim_result in ('pending', 'review') or not ticket.claim_result and policy.manual_rule == 'manager' and ticket._warranty_typed() or not ticket.warranty_end:
            return checking
        return f'Masih berlaku sampai {day(ticket.warranty_end)}' if ticket.warranty_state == 'valid' else f'Sudah habis pada {day(ticket.warranty_end)}'

    # ------------------------------------------------------------------ Alat Saya
    def _portal_team(self, company):
        """Tim yang memang menerima keluhan pelanggan. Tanpa tim seperti itu tombolnya tidak tampil."""
        return request.env['clickerp.helpdesk.team'].sudo().search(
            [('use_website_form', '=', True), ('visibility', '=', 'portal'), ('company_id', 'in', (False, company.id))], order='company_id, sequence, id', limit=1)

    def _my_unit(self, unit_id):
        unit = request.env['clickerp.customer.unit']._portal_units(request.env.user, unit_id=unit_id)
        team = self._portal_team(unit.company_id) if unit else None
        if not team:
            raise NotFound()
        return unit, team

    def _unit_pairs(self, unit):
        today = unit.company_id._clickerp_local_day()
        bought = unit.company_id._clickerp_local_day(unit.order_id.date_order) if unit.order_id.date_order else unit.delivered_on
        warranty = 'Tidak tercatat' if not unit.warranty_end else f'Sudah habis pada {day(unit.warranty_end)}' if unit.warranty_end < today else \
            f'Sampai {day(unit.warranty_end)} (sisa {left(unit.warranty_end, today)})' if unit.warranty_end > today else f'Berakhir hari ini, {day(today)}'
        return [('Nomor seri', unit.serial), ('Jumlah', f'{unit.qty:g}' if unit.qty > 1 else ''), ('Dibeli', day(bought) if bought else ''), ('Garansi', warranty),
                ('Kalibrasi berikutnya', '' if not unit.due_date else day(unit.due_date) if unit.due_date >= today else f'Sudah waktunya sejak {day(unit.due_date)}')]

    @http.route('/my/units', type='http', auth='user', methods=['GET'])
    def my_units(self, q='', page='1', **kw):
        if not self._warranty_companies():
            raise NotFound()
        number, q = max(int(page), 1) if page.isdecimal() and len(page) < 5 else 1, (q or '')[:80]
        found = request.env['clickerp.customer.unit']._portal_units(request.env.user, search=q, offset=(number - 1) * PAGE, limit=PAGE + 1)
        units, teams = found[:PAGE], {company: self._portal_team(company) for company in found.company_id}
        cards = ''.join('<div class="card"><b>%s</b>%s%s</div>' % (
            escape(unit.product_id.name or ''), rows(self._unit_pairs(unit)),
            '<p><a href="/my/units/%s/complaint">Ajukan Keluhan</a></p>' % unit.id if teams[unit.company_id] else '') for unit in units)
        turn = [('Sebelumnya', number - 1)] * (number > 1) + [('Berikutnya', number + 1)] * (len(found) > PAGE)
        body = '%s<h1>Alat Saya</h1><form method="get" action="/my/units"><input name="q" value="%s" placeholder="Cari nama alat atau nomor seri"/></form>%s<p>%s</p>' % (
            self._portal_nav('/my/units'), escape(q), cards or '<p class="muted">%s</p>' % ('Tidak ada alat yang cocok.' if q else 'Belum ada alat yang tercatat.'),
            ' · '.join('<a href="/my/units?%s">%s</a>' % (escape(urlencode({'q': q, 'page': target})), label) for label, target in turn))
        return render('Alat Saya', body)

    @http.route('/my/units/<int:unit_id>/complaint', type='http', auth='user', methods=['GET'])
    def unit_complaint(self, unit_id, **kw):
        unit, _team = self._my_unit(unit_id)
        body = ('%s<h1>Ajukan Keluhan</h1><div class="card"><b>%s</b>%s</div><form method="post" action="/my/units/%s/complaint/send">%s'
                '<label>Apa masalahnya?</label><input name="subject" required maxlength="200" placeholder="Misalnya: layar tidak menyala"/>'
                '<label>Ceritakan lebih lengkap</label><textarea name="description" rows="6" required maxlength="5000"></textarea>'
                '<button type="submit">Kirim</button></form>') % (self._portal_nav(), escape(unit.product_id.name or ''), rows(self._unit_pairs(unit)), unit.id, csrf())
        return render('Ajukan Keluhan', body)

    @http.route('/my/units/<int:unit_id>/complaint/send', type='http', auth='user', methods=['POST'])
    def unit_complaint_send(self, unit_id, subject='', description='', **kw):
        unit, team = self._my_unit(unit_id)
        subject, description, partner = (subject or '').strip()[:200], (description or '').strip()[:5000], request.env.user.partner_id
        if not subject or not description:
            return request.redirect('/my/units/%s/complaint' % unit.id)
        team._lock_public_form()
        # Dari kirimannya, garansinya terhitung sendiri. Alat yang didaftarkan dengan tangan membawa isi kartunya.
        origin = {'delivery_line_id': unit.move_line_id.id} if unit.move_line_id else {
            'product_id': unit.product_id.id, 'delivered_on': unit.warranty_start or unit.delivered_on, 'warranty_months': unit.warranty_months}
        ticket = request.env['clickerp.helpdesk.ticket'].sudo()._clickerp_public_ticket(team, partner.sudo(), partner.email or request.env.user.login, subject, description, same={'unit_id': unit.id, 'serial': unit.serial or False}, **origin)
        return request.redirect('/my/tickets/%s' % ticket.id)
