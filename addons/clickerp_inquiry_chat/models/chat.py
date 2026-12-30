"""Pesan WhatsApp → Inquiry. Isi chat hanya lewat di memori: yang tersimpan cuma pesan yang dipilih, sebagai teks asal Inquiry (K6)."""
import re

from odoo import api, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error, settings_error
from odoo.addons.clickerp_pi_inquiry.models.inquiry import CLOSED, SALES
from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164
from odoo.addons.clickerp_wa_hub.lib.moments import moment_of
from odoo.addons.clickerp_wa_hub.models.client import OmniError

GROUP = 'clickerp_inquiry_chat.group_inquiry_chat'
KINDS = ('sales_user', 'cs_shared')      # percakapan Keuangan dan SDM tidak pernah menjadi Inquiry
CONVERSATION = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I)


class InquiryChat(models.AbstractModel):
    _name = 'clickerp.inquiry.chat'
    _description = 'Inquiry dari WhatsApp'

    # ------------------------------------------------------------------ hak
    @api.model
    def _mapping(self):
        user = self.env.user
        if not user.has_group(GROUP) or not user.has_group(SALES):
            raise settings_error(self.env, self.env._('Mengambil Inquiry dari WhatsApp belum dinyalakan untuk Anda.'),
                                 'crm', 'inquiry_chat', self.env._('Buka Pengaturan'), record=self[:1], kind=AccessError)
        mapping = self.env['clickerp.wa.user.mapping']._for_user(user)
        if not mapping:
            raise guide_error(self.env, self.env._('Akun Anda belum dipasangkan dengan OmniCRM. Pasangkan di WhatsApp ▸ Konfigurasi ▸ Pasangan Pengguna.'),
                              'clickerp_wa_hub.action_wa_mapping', self.env._('Buka Pasangan Pengguna'))
        return mapping

    @api.model
    def _inboxes(self):
        """Nomor yang percakapannya boleh dibuka: nomor sendiri, nomor yang didelegasikan, dan nomor CS bersama."""
        user, company = self.env.user, self.env.company
        rows = self.env['clickerp.wa.inbox.permission']._current(user, [('can_view', '=', True), ('inbox_id.inbox_type', 'in', KINDS)])
        rows = rows.filtered(lambda p: p.inbox_id.inbox_type != 'sales_user' or p.inbox_id.owner_user_id == user or p.can_act_as_backup)
        return {p.inbox_id.omni_inbox_id: p.inbox_id.name for p in rows if not p.inbox_id.company_id or p.inbox_id.company_id == company}

    @api.model
    def _ask(self, call, *args):
        try:
            return call(*args)
        except OmniError as error:
            if error.status in (403, 404):
                raise UserError(self.env._('Percakapan ini tidak ditemukan, atau akun OmniCRM Anda tidak boleh membukanya.')) from None
            raise UserError(self.env._('OmniCRM belum bisa dibuka: %s Anda tetap bisa menempel pesannya di Inquiry.', error.message)) from None

    @api.model
    def _open_conversation(self, conversation_id):
        """(pasangan akun, percakapan) setelah kedua sisi mengizinkan."""
        mapping = self._mapping()
        if not CONVERSATION.fullmatch(str(conversation_id or '')):
            raise UserError(self.env._('Tautan percakapan tidak dikenal.'))
        conversation = self._ask(self.env['clickerp.wa.client']._conversation, mapping, conversation_id)
        if str(conversation.get('id')) != conversation_id or conversation.get('channel_id') not in self._inboxes():
            raise UserError(self.env._('Percakapan ini tidak ditemukan, atau nomornya bukan untuk Anda.'))
        return mapping, conversation

    @api.model
    def _existing(self, ids):
        """{percakapan: Inquiry yang masih berjalan}. Dicari untuk semua sales supaya satu permintaan tidak dikerjakan dua orang."""
        found = self.env['pi.inquiry'].sudo().search([('chat_conversation_id', 'in', ids), ('state', 'not in', CLOSED), ('company_id', '=', self.env.company.id)], order='id')
        return {i.chat_conversation_id: {'id': i.id, 'name': i.name, 'owner': i.owner_id.name or '', 'mine': i.with_env(self.env).has_access('read')} for i in found}

    @api.model
    def _row(self, conversation, inboxes):
        contact = conversation.get('contact') or {}
        moment = moment_of(conversation.get('last_message_at'))
        return {'id': str(conversation['id']), 'name': contact.get('name') or contact.get('phone_e164') or self.env._('Tanpa nama'), 'phone': contact.get('phone_e164') or '',
                'inbox': inboxes.get(conversation.get('channel_id'), ''), 'preview': (conversation.get('last_message_preview') or '')[:120],
                'at': self._clock(moment), 'unread': int(conversation.get('unread_count') or 0)}

    @api.model
    def _clock(self, moment):
        if not moment:
            return ''
        return self.env['ir.qweb.field.datetime'].value_to_html(moment, {'format': 'd MMM HH:mm'})

    # ------------------------------------------------------------------ dipanggil jendela
    @api.model
    def conversations(self):
        mapping, inboxes = self._mapping(), self._inboxes()
        if not inboxes:
            raise guide_error(self.env, self.env._('Belum ada nomor WhatsApp untuk Anda. Beri izinnya di WhatsApp ▸ Konfigurasi ▸ Izin Nomor.'),
                              'clickerp_wa_hub.action_wa_permission', self.env._('Buka Izin Nomor'))
        rows = [c for c in self._ask(self.env['clickerp.wa.client']._conversations, mapping) if c.get('channel_id') in inboxes and not c.get('is_group')]
        existing = self._existing([str(c['id']) for c in rows])
        return [{**self._row(c, inboxes), 'inquiry': existing.get(str(c['id']), False)} for c in rows]

    @api.model
    def messages(self, link):
        """`link`: ID percakapan atau tautan yang disalin dari OmniCRM."""
        found = CONVERSATION.search(link or '')
        if not found:
            raise UserError(self.env._('Tautan percakapan tidak dikenal. Salin tautannya dari OmniCRM.'))
        mapping, conversation = self._open_conversation(found.group().lower())
        rows = self._ask(self.env['clickerp.wa.client']._conversation_messages, mapping, str(conversation['id']))
        return {'conversation': {**self._row(conversation, self._inboxes()), 'inquiry': self._existing([str(conversation['id'])]).get(str(conversation['id']), False)},
                'messages': [{'id': str(m['id']), 'text': m.get('text') or '', 'mine': m.get('direction') != 'in', 'at': self._clock(moment_of(m.get('created_at'))),
                              'files': len(m.get('attachments') or [])} for m in rows]}

    @api.model
    def preview(self, texts):
        """Bacaan dari pesan yang dicentang. Tidak menulis apa pun."""
        self._mapping()
        parsed = self._read('\n'.join(str(t) for t in (texts or [])[:50]))
        return [{'name': r['cells']['name']['value'], 'qty': r['cells']['qty']['value'], 'uom': (r['cells'].get('uom_text') or {}).get('value') or '', 'low': r['low']}
                for r in parsed['rows']]

    @api.model
    def create_inquiry(self, conversation_id, message_ids, again=False):
        """→ {'id'} atau {'exists'} bila percakapan ini masih punya Inquiry berjalan. Pesannya diambil ulang dari OmniCRM, bukan dari layar."""
        mapping, conversation = self._open_conversation(conversation_id)
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [f'inquiry-chat-{conversation_id}'])   # dua klik bersamaan
        existing = self._existing([conversation_id]).get(conversation_id)
        if existing and not again:
            return {'exists': existing}
        wanted = {str(i) for i in message_ids or []}
        rows = self._ask(self.env['clickerp.wa.client']._conversation_messages, mapping, conversation_id)
        chosen = [m for m in rows if str(m['id']) in wanted and m.get('direction') == 'in' and (m.get('text') or '').strip()]
        if not chosen or len(chosen) != len(wanted):
            raise UserError(self.env._('Pilih dulu pesan pelanggan yang berisi permintaan. Bila sudah, muat ulang percakapannya.'))
        text = '\n'.join(m['text'].strip() for m in chosen)
        contact = conversation.get('contact') or {}
        phone = normalize_phone_e164(contact.get('phone_e164')) if '*' not in (contact.get('phone_e164') or '') else ''
        inquiry = self.env['pi.inquiry'].create({
            'origin': 'customer', 'channel_id': self.env.ref('clickerp_pi_inquiry.channel_whatsapp', raise_if_not_found=False).id, 'phone': phone,
            'channel_ref': self.env['clickerp.wa.client']._thread_url(conversation_id) or phone, **self._customer(contact, phone, text)})
        inquiry.sudo().chat_conversation_id = conversation_id
        parsed = self._read(text)
        fields = {name: value for name, value in parsed['fields'].items() if name == 'email_from'}
        inquiry._smartfill_apply_pi_inquiry({'fields': fields, 'rows': parsed['rows'], 'source_text': text})
        return {'id': inquiry.id}

    @api.model
    def _read(self, text):
        return self.env['clickerp.smartfill.service'].parse_text('pi.inquiry', text) if text.strip() else {'fields': {}, 'rows': []}

    @api.model
    def _customer(self, contact, phone, text):
        """Kontak yang nomornya sama, dan hanya satu. Selain itu namanya dicatat dan orang yang memutuskan."""
        found = self.env['clickerp.smartfill.service'].lookup_partner(phone=phone) if phone else None
        if found and found['confidence'] == 'high':
            return {'partner_id': found['value']}
        name = (contact.get('name') or '').strip()
        return {'customer_name': name if any(c.isalpha() for c in name) else self.env._('WhatsApp %s', phone or name or '?')}
