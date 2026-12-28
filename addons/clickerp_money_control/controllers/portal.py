"""Halaman pengembalian dana untuk pelanggan, dan pengiriman berkas untuk petugas.

Setiap rute mencari lewat kontak milik akun yang sedang masuk. Milik orang lain dan yang tidak ada memberi jawaban yang sama: 404."""
import functools
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import _, fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.http.stream import content_disposition

from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.refund_evidence import REQUEST_KINDS

HOME = '/my/pengembalian'
UPLOAD = 48 * 1024 * 1024       # tiga foto ponsel sekaligus
PER_HOUR = 60           # simpan dan unggah per akun


def page(route, **options):
    """GET untuk halaman, POST untuk tindakan. Tidak pernah disimpan di tembolok peramban bersama."""
    def wrap(method):
        @http.route(route, type='http', auth='user', website=True, sitemap=False, **options)
        @functools.wraps(method)
        def run(self, *args, **kwargs):
            response = method(self, *args, **kwargs)
            if hasattr(response, 'headers'):
                response.headers['Cache-Control'] = 'no-store'
                response.headers['Referrer-Policy'] = 'same-origin'
                response.headers['X-Frame-Options'] = 'DENY'
            return response
        return run
    return wrap


class RefundPortal(CustomerPortal):

    # ------------------------------------------------------------------ pembantu
    def _contacts(self):
        return request.env['clickerp.refund.contact']._for_user(request.env.user)

    def _find(self, token, own=True):
        """Pengajuan yang boleh dilihat akun ini. `own` untuk tindakan: rekan yang ditunjuk hanya boleh melihat."""
        contacts = self._contacts()
        found = contacts._requests().filtered(lambda r: r.token == token)
        if not found or own and found.requester_id != request.env.user.partner_id:
            raise NotFound()
        return found

    def _render(self, template, **values):
        flash = request.session.pop('money_flash', None) or {}
        return request.render(f'clickerp_money_control.{template}', {**self._prepare_portal_layout_values(), 'page_name': 'refund', 'home': HOME, 'flash': flash, **values})

    def _say(self, text, good=False):
        request.session['money_flash'] = {'text': text, 'good': good}

    def _busy(self):
        """Batas laju untuk tindakan yang menyimpan sesuatu."""
        return request.env['clickerp.refund.throttle'].sudo()._touch(f'save:{request.env.uid}', 3600) > PER_HOUR

    def _attempt(self, action):
        """Jalankan tindakan; penolakannya menjadi pesan di halaman, dan separuh perubahannya tidak tersimpan. → hasilnya, atau None."""
        try:
            with request.env.cr.savepoint():
                return action()
        except UserError as error:
            self._say(str(error))
            return None

    # ------------------------------------------------------------------ halaman
    @page(HOME, methods=['GET'])
    def refund_list(self, **kw):
        contacts = self._contacts()
        if not contacts:
            return self._render('refund_no_access')
        return self._render('refund_list', requests=contacts._requests(), me=request.env.user.partner_id)

    @page(f'{HOME}/baru', methods=['GET'])
    def refund_new(self, sumber=None, kontak=None, **kw):
        contacts = self._contacts()
        if not contacts:
            return self._render('refund_no_access')
        if not sumber:
            return self._render('refund_choose', groups=[(contact, contact._sources()) for contact in contacts])
        contact, source = contacts.filtered(lambda c: str(c.id) == kontak)[:1] or contacts[:1], None
        if sumber != 'lain':
            contact, source = next(((c, item) for c in contacts for item in c._sources() if str(item['move'].id) == sumber), (contact, None))
            if not source or source['busy']:
                self._say(source['busy'] if source else _('Uang itu tidak ada di daftar Anda. Pilih lagi dari daftarnya.'))
                return request.redirect(f'{HOME}/baru')
        return self._form(contact, source)

    def _form(self, contact, source, draft=None, typed=None):
        kind = source['kind'] if source else 'none'
        types = contact._types(kind)
        values = typed or ({} if not draft else {
            'type': str(draft.type_id.id), 'amount': f'{draft.requested_amount:,.2f}'.replace(',', 'x').replace('.', ',').replace('x', '.').removesuffix(',00'), 'reason': draft.reason, 'date': str(draft.transfer_date or ''),
            'journal': str(draft.transfer_journal_id.id), 'dest': 'origin' if draft.dest_origin else 'new', 'bank': draft.dest_bank or '', 'holder': draft.dest_holder or '', 'dest_reason': draft.dest_reason or ''})
        if source and not values.get('amount'):
            values = {**values, 'amount': f'{source["amount"]:,.2f}'.replace(',', 'x').replace('.', ',').replace('x', '.').removesuffix(',00')}
        return self._render('refund_form', contact=contact, source=source, types=types, draft=draft, values=values, origin=source and contact._origin_account(source['move']),
                            journals=contact._bank_journals() if any(types.mapped('ask_account')) else (), today=str(fields.Date.context_today(contact)))

    @page(f'{HOME}/simpan', methods=['POST'])
    def refund_save(self, contact=None, token=None, **post):
        contacts = self._contacts()
        contact = contacts.filtered(lambda c: str(c.id) == contact)
        if not contact:
            raise NotFound()
        draft = self._find(token) if token else None
        if self._busy():
            self._say(_('Terlalu banyak perubahan dalam satu jam. Coba lagi nanti.'))
            return request.redirect(HOME)
        saved = self._attempt(lambda: request.env['clickerp.refund.request']._portal_save(contact, post, draft))
        if saved:
            return request.redirect(f'{HOME}/{saved.token}')
        source = next((item for item in contact._sources() if str(item['move'].id) == post.get('source')), None)
        if post.get('source') and not source:
            return request.redirect(f'{HOME}/baru')
        return self._form(contact, source, draft, post)

    @page(f'{HOME}/<string:token>', methods=['GET'])
    def refund_page(self, token, **kw):
        found = self._find(token, own=False)
        own = found.requester_id == request.env.user.partner_id
        labels = dict(found.evidence_ids._fields['kind'].selection)
        missing = found._missing_files() if own and found.state in ('draft', 'revise') else []
        return self._render('refund_page', refund=found, own=own, missing=missing, labels=labels, steps=found._timeline(),
                            code_sent=found.challenge_ids.filtered(lambda c: not c.spent and c.expires_at > fields.Datetime.now()))

    @page(f'{HOME}/<string:token>/ubah', methods=['GET'])
    def refund_edit(self, token, **kw):
        draft = self._find(token)
        if draft.state != 'draft':
            return request.redirect(f'{HOME}/{token}')
        source = next((item for item in draft.contact_id._sources() if item['move'] == draft.source_move_id), None) if draft.source_move_id else None
        if draft.source_move_id and not source:
            self._say(_('Uang ini sudah tidak terbuka lagi. Batalkan drafnya, lalu pilih uang lain.'))
            return request.redirect(f'{HOME}/{token}')
        return self._form(draft.contact_id, source, draft)

    # ------------------------------------------------------------------ tindakan
    @page(f'{HOME}/<string:token>/berkas', methods=['POST'], max_content_length=UPLOAD)
    def refund_file(self, token, **post):
        """Beberapa berkas sekaligus. Yang benar tetap tersimpan walaupun yang lain ditolak."""
        found, saved, wrong = self._find(token), 0, []
        if self._busy():
            self._say(_('Terlalu banyak unggahan dalam satu jam. Coba lagi nanti.'))
            return request.redirect(f'{HOME}/{token}')
        labels = dict(REQUEST_KINDS)
        for kind in labels:
            file = post.get(f'file_{kind}')
            if not getattr(file, 'filename', ''):
                continue
            if self._attempt(lambda kind=kind, file=file: found._add_file(kind, file.filename, file.read(UPLOAD))):
                saved += 1
            else:
                wrong.append(f"{labels[kind]}: {request.session.pop('money_flash')['text']}")
        self._say('\n'.join(wrong) or (_('Berkas tersimpan.') if saved else _('Pilih dulu berkasnya.')), good=bool(saved and not wrong))
        return request.redirect(f'{HOME}/{token}')

    @page(f'{HOME}/<string:token>/kode', methods=['POST'])
    def refund_code(self, token, **kw):
        found = self._find(token)
        problem = self._attempt(lambda: found._send_code(request.httprequest.remote_addr) or ' ')
        if problem and problem.strip():
            self._say(problem)
        elif problem:
            self._say(_('Kode sudah dikirim ke %s.', found.contact_id._masked()), good=True)
        return request.redirect(f'{HOME}/{token}#kode')

    @page(f'{HOME}/<string:token>/kirim', methods=['POST'])
    def refund_send(self, token, code='', **kw):
        problem = self._find(token)._submit(code[:20], request.httprequest.remote_addr)
        self._say(problem or _('Pengajuan terkirim. Kabar berikutnya kami kirim ke email Anda.'), good=not problem)
        return request.redirect(f'{HOME}/{token}')

    @page(f'{HOME}/<string:token>/lengkapi', methods=['POST'])
    def refund_complete(self, token, **kw):
        found = self._find(token)
        problem = self._attempt(lambda: found._portal_complete() or ' ')
        if problem:
            self._say(problem.strip() or _('Terima kasih, pengajuannya kami periksa lagi.'), good=not problem.strip())
        return request.redirect(f'{HOME}/{token}')

    @page(f'{HOME}/<string:token>/batal', methods=['POST'])
    def refund_cancel(self, token, **kw):
        found = self._find(token)
        if self._attempt(lambda: found._portal_cancel() or True):
            self._say(_('Pengajuan dibatalkan.'), good=True)
        return request.redirect(HOME)

    @page(f'{HOME}/<string:token>/terima', methods=['POST'])
    def refund_received(self, token, answer='', **kw):
        found = self._find(token)
        if self._attempt(lambda: found._portal_received(answer == 'ya') or True):
            self._say(_('Terima kasih atas konfirmasinya.') if answer == 'ya' else _('Kami periksa ke bank, lalu mengabari Anda.'), good=True)
        return request.redirect(f'{HOME}/{token}')

    # ------------------------------------------------------------------ petugas
    @http.route('/uang-masuk/berkas/<int:evidence_id>', type='http', auth='user', methods=['GET'])
    def refund_evidence(self, evidence_id, **kw):
        """Hanya setelah tombol “Buka” mencatat siapa yang membukanya. Izinnya satu kali dan berlaku dua menit."""
        grant = request.session.pop('money_file', None)
        evidence = request.env['clickerp.refund.evidence'].search([('id', '=', evidence_id)]) if request.env.user._is_internal() and grant and grant[0] == evidence_id else None
        if not evidence or fields.Datetime.to_datetime(grant[1]) < fields.Datetime.now() - timedelta(minutes=2):
            raise NotFound()
        return request.make_response(evidence._open(), [
            ('Content-Type', evidence.mimetype), ('Content-Disposition', content_disposition(evidence.name)), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
            ('Content-Security-Policy', "default-src 'none'; sandbox")])
