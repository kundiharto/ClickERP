"""Log pesan yang tidak dapat diubah.

Tafsir "immutable + soft delete": isi, penerima, dan pengirim terkunci sejak dibuat. Sistem hanya boleh melanjutkan status kirim.
Menghapus berarti menandai baris (siapa, kapan, alasan) dan menyembunyikannya; barisnya tidak pernah hilang dari database."""
import json
import logging
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import guard, text
from ..lib.guard import internal, is_internal
from ..lib.moments import moment_of
from .client import OmniError
from .inbox import CATEGORIES

_logger = logging.getLogger(__name__)
DELETE_GROUP = 'clickerp_wa_hub.group_wa_delete_dispatch_log'
STATES = [('dry_run', 'Uji Coba'), ('queued', 'Antre'), ('needs_contact', 'Perlu Pilih Kontak'), ('accepted', 'Diterima OmniCRM'), ('sent', 'Terkirim'),
          ('delivered', 'Sampai'), ('read', 'Dibaca'), ('failed', 'Gagal'), ('cancelled', 'Dibatalkan')]
RANK = {'queued': 0, 'needs_contact': 0, 'accepted': 1, 'sent': 2, 'delivered': 3, 'read': 4}
STAMPS = {'accepted': 'accepted_at', 'sent': 'sent_at', 'delivered': 'delivered_at', 'read': 'read_at', 'failed': 'failed_at'}
FOLLOW_UP = {'state', 'awaiting_approval', 'omnicrm_message_id', 'omnicrm_conversation_id', 'omnicrm_conversation_url', 'reply_summary', 'replied_at', 'error_code', 'error_message',
             'contact_candidates_json', 'last_checked_at', *STAMPS.values()}
ERRORS = {
    'recipient_not_found': 'Nomor ini tidak punya WhatsApp.', 'reply_window_closed': 'Sudah lewat 24 jam sejak pesan terakhir pelanggan. Pakai template resmi.',
    'hard_dnc': 'Pelanggan berhenti dari semua pesan otomatis.', 'approval_rejected': 'Pesan ditolak supervisor OmniCRM.', 'send_failed': 'WhatsApp gagal mengirim pesan ini.',
}
DELETE_FIELDS = {'active', 'deleted_at', 'deleted_by_id', 'delete_reason'}


class WaDispatchLog(models.Model):
    _name = 'clickerp.wa.dispatch.log'
    _description = 'Log Pesan WhatsApp'
    _order = 'id desc'

    active = fields.Boolean(default=True, readonly=True)
    idempotency_key = fields.Char('Kunci Unik', required=True, readonly=True, copy=False)
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('ID Dokumen', model_field='res_model', required=True, readonly=True)
    res_name = fields.Char('Dokumen', readonly=True)
    template_id = fields.Many2one('clickerp.wa.template', 'Template', readonly=True, ondelete='set null')
    message_category = fields.Selection(CATEGORIES, 'Jenis Pesan', required=True, readonly=True)
    sent_by_user_id = fields.Many2one('res.users', 'Dikirim Oleh', required=True, readonly=True, index=True, ondelete='restrict')
    on_behalf_of_user_id = fields.Many2one('res.users', 'Atas Nama', readonly=True, index=True, ondelete='restrict')
    sent_via_inbox_id = fields.Many2one('clickerp.wa.inbox', 'Dari Nomor', required=True, readonly=True, index=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', 'Kontak', readonly=True, ondelete='set null')
    recipient_phone_e164 = fields.Char('Ke Nomor', required=True, readonly=True, index=True)
    rendered_body_snapshot = fields.Text('Isi Pesan', readonly=True, help='Salinan isi yang dikirim. Kode rahasia di tautan aman disamarkan.')
    attachments_snapshot_json = fields.Text('Lampiran', readonly=True, help='Nama, ukuran, dan sidik SHA-256 tiap lampiran.')
    is_manual_override_body = fields.Boolean('Teks Diubah Manual', readonly=True)
    fallback_warning = fields.Boolean('Lewat Nomor Departemen', readonly=True)
    state = fields.Selection(STATES, 'Status', required=True, readonly=True, index=True)
    scheduled_at = fields.Datetime('Dijadwalkan', readonly=True)
    accepted_at = fields.Datetime('Diterima OmniCRM Pada', readonly=True)
    sent_at = fields.Datetime('Terkirim Pada', readonly=True)
    delivered_at = fields.Datetime('Sampai Pada', readonly=True)
    read_at = fields.Datetime('Dibaca Pada', readonly=True)
    failed_at = fields.Datetime('Gagal Pada', readonly=True)
    replied_at = fields.Datetime('Dibalas Pada', readonly=True)
    reply_summary = fields.Char('Ringkasan Balasan', readonly=True)
    omnicrm_message_id = fields.Char('ID Pesan OmniCRM', readonly=True, index='btree_not_null')
    omnicrm_conversation_id = fields.Char('ID Percakapan OmniCRM', readonly=True, index='btree_not_null')
    omnicrm_conversation_url = fields.Char('Tautan Percakapan', readonly=True)
    awaiting_approval = fields.Boolean('Menunggu Persetujuan OmniCRM', readonly=True)
    error_code = fields.Char('Kode Galat', readonly=True)
    error_message = fields.Char('Penyebab Gagal', readonly=True)
    contact_candidates_json = fields.Text(readonly=True)
    last_checked_at = fields.Datetime('Terakhir Dicocokkan', readonly=True)
    parent_id = fields.Many2one('clickerp.wa.dispatch.log', 'Menyertai Pesan', readonly=True, index='btree_not_null', ondelete='restrict',
                                help='Pesan tambahan, misalnya brosur. Baru keluar setelah pesan utamanya diterima OmniCRM, dan batal bila pesan utamanya gagal.')
    child_ids = fields.One2many('clickerp.wa.dispatch.log', 'parent_id', 'Pesan Tambahan', readonly=True)
    link_ids = fields.One2many('clickerp.wa.trackable.link', 'dispatch_id', 'Tautan', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company)
    deleted_at = fields.Datetime('Dihapus Pada', readonly=True)
    deleted_by_id = fields.Many2one('res.users', 'Dihapus Oleh', readonly=True)
    delete_reason = fields.Char('Alasan Hapus', readonly=True)

    _key_unique = models.Constraint('unique(idempotency_key)', 'Pesan ini sudah tercatat.')

    @api.depends('res_name', 'recipient_phone_e164')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'WA {rec.res_name or ""} → {rec.recipient_phone_e164 or ""}'

    # ------------------------------------------------------------------ kunci
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Log pesan hanya dibuat oleh sistem saat pesan dikirim.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) or set(vals) - FOLLOW_UP - DELETE_FIELDS:
            raise AccessError(self.env._('Log pesan tidak dapat diubah.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Log pesan tidak dapat dihapus permanen. Gunakan “Hapus dari Riwayat”.'))

    def _soft_delete(self, reason):
        if not self.env.user.has_group(DELETE_GROUP):
            raise AccessError(self.env._('Anda tidak punya hak menghapus log WhatsApp.'))
        self.check_access('read')
        if not (reason or '').strip():
            raise UserError(self.env._('Isi alasan penghapusan.'))
        if any(rec.state in ('queued', 'needs_contact') for rec in self.sudo()):
            raise UserError(self.env._('Pesan masih menunggu dikirim. Batalkan dulu.'))
        internal(self.sudo()).write({'active': False, 'deleted_at': fields.Datetime.now(), 'deleted_by_id': self.env.user.id, 'delete_reason': reason.strip()})

    def action_delete(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Hapus dari Riwayat'), 'res_model': 'clickerp.wa.forget.log', 'view_mode': 'form',
                'target': 'new', 'context': {'default_log_id': self.id}}

    # ------------------------------------------------------------------ kirim
    @api.model
    def _dispatch(self, plan):
        """Catat pesan dan antrekan dalam transaksi yang sama. Tidak ada panggilan jaringan di sini.

        `plan`: record, inbox, template, category, user, on_behalf_of, phone, partner, body, mode ('text'|'official'), params, with_link, pdf,
        edited, fallback_warning, dry_run, key, company. Pilihan: `at` (waktu kirim yang sudah ditentukan), `parent` (pesan utama yang disertai), `mimetype` berkas selain PDF, dan `extra` (bidang log milik modul lain)."""
        existing = self.sudo().with_context(active_test=False).search([('idempotency_key', '=', plan['key'])], limit=1)
        if existing:
            return existing
        record, inbox, template, now = plan['record'], plan['inbox'], plan['template'], fields.Datetime.now()
        snapshot, attachment = [], self.env['ir.attachment']
        if plan['pdf']:
            name, content = plan['pdf'][0][-120:], plan['pdf'][1]
            snapshot.append({'name': name, 'size': len(content), 'sha256': guard.sha256_hex(content)})
        scheduled = plan.get('at') or now
        if template.respect_business_hours and not plan.get('at') and not plan['dry_run']:
            scheduled = inbox._next_open(now, plan['user'].tz or 'Asia/Jakarta')
        masked = plan['body'].replace(text.LINK_TOKEN, '[tautan aman]')
        log = internal(self.sudo()).create({
            'idempotency_key': plan['key'], 'res_model': record._name, 'res_id': record.id, 'res_name': record.display_name, 'template_id': template.id,
            'message_category': plan['category'], 'sent_by_user_id': plan['user'].id, 'on_behalf_of_user_id': plan['on_behalf_of'].id,
            'sent_via_inbox_id': inbox.id, 'partner_id': plan['partner'].id, 'recipient_phone_e164': plan['phone'], 'rendered_body_snapshot': masked,
            'attachments_snapshot_json': json.dumps(snapshot) if snapshot else False, 'is_manual_override_body': plan['edited'],
            'fallback_warning': plan['fallback_warning'], 'state': 'dry_run' if plan['dry_run'] else 'queued',
            'scheduled_at': scheduled if scheduled > now else False, 'company_id': plan['company'].id, 'parent_id': plan['parent'].id if plan.get('parent') else False, **plan.get('extra', {})})
        if plan['dry_run']:
            return log
        payload = {'mode': plan['mode'], 'text': plan['body'], 'allow_during_handover': bool(plan.get('allow_during_handover'))}
        if plan['with_link']:
            _link, url = self.env['clickerp.wa.trackable.link']._issue(log, 'portal')
            payload['text'] = payload['text'].replace(text.LINK_TOKEN, url)
            plan['params'] = [url if p == text.LINK_TOKEN else p for p in plan['params']]
        if plan['pdf']:
            attachment = self.env['ir.attachment'].sudo().create({'name': name, 'raw': content, 'mimetype': plan.get('mimetype') or 'application/pdf', 'res_model': self._name, 'res_id': log.id})
            _link, url = self.env['clickerp.wa.trackable.link']._issue(log, 'file', attachment, days=3 + max((scheduled - now).days, 0))
            payload['media'] = {'url': url, 'kind': 'document', 'filename': name}
        if plan['mode'] == 'official':
            payload['template'] = {'name': template.official_name, 'language': template.official_language or 'id', 'params': plan['params']}
        self.env['clickerp.wa.outbox.event']._enqueue('send_message', plan['key'], payload, dispatch=log, at=scheduled)
        return log

    # ------------------------------------------------------------------ kelanjutan status (webhook, pencocokan, antrean)
    def _follow(self, vals):
        internal(self.sudo()).write(vals)

    def _apply_status(self, status, moment=None, error='', message=''):
        """Maju saja: kabar yang datang terlambat tidak menurunkan status."""
        self.ensure_one()
        log = self.sudo()
        status = {'pending': 'accepted'}.get(status, status)
        moment = moment or fields.Datetime.now()
        if log.state in ('dry_run', 'cancelled') or status not in STAMPS:
            return False
        if status == 'failed':
            if RANK.get(log.state, 9) >= RANK['delivered'] or log.state == 'failed':
                return False
            log._follow({'state': 'failed', 'failed_at': moment, 'error_code': error or 'failed', 'error_message': (message or '')[:250]})
            log._chatter(self.env._('WhatsApp ke %(phone)s gagal: %(why)s', phone=log.recipient_phone_e164, why=log.error_message or log.error_code))
            return True
        if RANK[status] <= RANK.get(log.state, -1):
            if not log[STAMPS[status]]:
                log._follow({STAMPS[status]: moment})
            return False
        first = not log.sent_at and RANK[status] >= RANK['sent']
        log._follow({'state': status, STAMPS[status]: moment, 'error_code': False, 'error_message': False, **({'sent_at': moment} if first else {})})
        if first and not log.parent_id:  # pesan tambahan cukup tampil di riwayat WhatsApp
            behalf = self.env._(' atas nama %s', log.on_behalf_of_user_id.name) if log.on_behalf_of_user_id else ''
            log._chatter(self.env._('WhatsApp terkirim ke %(phone)s dari %(inbox)s oleh %(user)s%(behalf)s.', phone=log.recipient_phone_e164,
                                    inbox=log.sent_via_inbox_id.name, user=log.sent_by_user_id.name, behalf=behalf))
            record = log._target()
            if record:
                self.env['clickerp.wa.adapter']._on_sent(record)
        return True

    def _apply_item(self, item):
        """Terapkan satu butir status OmniCRM (webhook dan pencocokan memakai bentuk yang sama). Aman diterapkan berulang."""
        self.ensure_one()
        log, at = self.sudo(), {k: moment_of(item[k]) for k in ('sent_at', 'delivered_at', 'read_at', 'failed_at', 'replied_at') if item.get(k)}
        url = self.env['clickerp.wa.config']._safe_thread_url(item.get('conversation_url'))
        extra = {'awaiting_approval': bool(item.get('awaiting_approval'))}
        if not log.omnicrm_message_id and item.get('message_id'):
            extra['omnicrm_message_id'] = str(item['message_id'])
        if item.get('conversation_id'):
            extra['omnicrm_conversation_id'] = str(item['conversation_id'])
        if url:
            extra['omnicrm_conversation_url'] = url
        extra = {k: v for k, v in extra.items() if log[k] != v}
        if extra:
            log._follow(extra)
        for status in ('sent', 'delivered', 'read'):
            if at.get(f'{status}_at'):
                log._apply_status(status, at[f'{status}_at'])
        status, code = item.get('status'), str(item.get('error_code') or '')
        if status == 'failed':
            log._apply_status('failed', at.get('failed_at'), error=code or 'send_failed', message=ERRORS.get(code) or self.env._('Pesan gagal dikirim (%s).', code or 'send_failed'))
        elif status and not at.get(f'{status}_at'):
            log._apply_status(status)
        if at.get('replied_at') and log.state not in ('dry_run', 'cancelled'):
            log._note_reply(at['replied_at'], item.get('reply_summary') or '')

    def _note_reply(self, moment, summary=''):
        """Balasan pelanggan: hanya penanda dan ringkasan satu kalimat. Isi percakapan tetap di OmniCRM (K6)."""
        log = self.sudo()
        first = not log.replied_at
        log._follow({'replied_at': log.replied_at or moment, 'reply_summary': text.one_sentence(summary) or log.reply_summary})
        self.env['clickerp.wa.contact.preference']._get(log.recipient_phone_e164, create=True)._note_inbound(moment)
        if first:
            log._chatter(self.env._('Pelanggan membalas WhatsApp. %s', log.reply_summary or self.env._('Buka percakapannya di OmniCRM.')))

    def _target(self):
        self.ensure_one()
        return self.env[self.res_model].sudo().browse(self.res_id).exists() if self.res_model in self.env else None

    def _chatter(self, line):
        record = self._target()
        if record is not None and record and hasattr(record, 'message_post'):
            record.message_post(body=Markup('<p>%s</p>') % line, message_type='notification', subtype_xmlid='mail.mt_note',
                                author_id=self.env.ref('base.partner_root').id)

    # ------------------------------------------------------------------ tindakan pengguna
    def _check_operator(self):
        """Pengirim, penanggung jawab dokumen, atau Pengelola WhatsApp."""
        user = self.env.user
        for log in self.sudo():
            if user not in (log.sent_by_user_id | log.on_behalf_of_user_id) and not user.has_group('clickerp_wa_hub.group_wa_manager'):
                raise AccessError(self.env._('Hanya pengirim atau Pengelola WhatsApp yang dapat mengubah pengiriman ini.'))

    def _access_options(self):
        """Syarat tambahan untuk penentu izin, misalnya izin massal. Dilengkapi modul kampanye."""
        return {}

    def _hold_until(self):
        """Waktu untuk mencoba lagi bila pesan belum boleh keluar sekarang, atau False."""
        parent = self.sudo().parent_id
        waiting = {'queued': 1, 'needs_contact': 15}.get(parent.state)
        return fields.Datetime.now() + timedelta(minutes=waiting) if waiting else False

    def _recheck(self):
        """Periksa ulang izin pengirim asli dan aturan STOP tepat sebelum pesan keluar. → '' atau (kode, pesan)."""
        log = self.sudo()
        if log.parent_id.state in ('failed', 'cancelled'):
            return 'parent_failed', self.env._('Pesan utamanya tidak terkirim.')
        record = self.env[log.res_model].browse(log.res_id)
        result = self.env['clickerp.wa.access']._evaluate(log.sent_by_user_id, record, log.sent_via_inbox_id, log.message_category, **log._access_options())
        if not result['allowed']:
            reason = result['reasons'][0]
            return reason['code'], reason['message']
        blocked = self.env['clickerp.wa.contact.preference']._get(log.recipient_phone_e164)._blocks_any(log.message_category, log.partner_id._all_phones() if log.partner_id else [])
        return (blocked, self.env._('Pelanggan meminta tidak dihubungi.')) if blocked else ''

    def _cancel(self, code, message):
        self._follow({'state': 'cancelled', 'error_code': code, 'error_message': message[:250]})
        self.env['clickerp.wa.outbox.event'].sudo().search([('dispatch_id', 'in', self.ids), ('state', '!=', 'done')])._close('cancelled')
        children = self.sudo().child_ids.filtered(lambda c: c.state in ('queued', 'needs_contact'))
        if children:
            children._cancel('parent_failed', self.env._('Pesan utamanya tidak terkirim.'))

    def action_cancel(self):
        self._check_operator()
        for log in self.sudo():
            if log.state not in ('queued', 'needs_contact'):
                raise UserError(self.env._('Pesan sudah keluar dan tidak dapat dibatalkan.'))
            if self.env['clickerp.wa.outbox.event'].sudo().search_count([('dispatch_id', '=', log.id), ('state', '=', 'sending')]):
                raise UserError(self.env._('Pesan sedang dikirim. Coba lagi sebentar.'))
            log._cancel('user_cancelled', self.env._('Dibatalkan oleh %s.', self.env.user.name))
        return True

    def action_choose_contact(self, contact_id):
        self.ensure_one()
        self._check_operator()
        log = self.sudo()
        candidates = json.loads(log.contact_candidates_json or '[]')
        if log.state != 'needs_contact' or str(contact_id) not in [c['id'] for c in candidates]:
            raise UserError(self.env._('Kontak itu tidak ada dalam daftar pilihan. Muat ulang riwayat.'))
        self.env['clickerp.wa.contact.preference']._get(log.recipient_phone_e164, create=True).omni_contact_id = str(contact_id)
        log._follow({'state': 'queued', 'contact_candidates_json': False})
        self.env['clickerp.wa.outbox.event'].sudo().search([('dispatch_id', '=', log.id), ('state', '=', 'blocked')])._requeue()
        return True

    # ------------------------------------------------------------------ pencocokan berkala
    @api.model
    def _cron_reconcile(self, limit=100):
        """Tarik status yang belum final dari OmniCRM. Menutup celah bila webhook hilang, termasuk kabar balasan."""
        if self.env['clickerp.wa.config']._problems():
            return
        now = fields.Datetime.now()
        logs = self.sudo().with_context(active_test=False).search([
            ('omnicrm_message_id', '!=', False), ('create_date', '>', fields.Datetime.subtract(now, days=7)), '|',
            '&', ('state', 'in', ('accepted', 'sent')), '|', ('last_checked_at', '=', False), ('last_checked_at', '<', fields.Datetime.subtract(now, minutes=5)),
            '&', '&', ('state', 'in', ('delivered', 'read')), ('replied_at', '=', False),
            '|', ('last_checked_at', '=', False), ('last_checked_at', '<', fields.Datetime.subtract(now, hours=2))], limit=limit, order='last_checked_at nulls first, id')
        if not logs:
            return
        by_id = {log.omnicrm_message_id: log for log in logs}
        try:
            items = self.env['clickerp.wa.client']._message_statuses(message_ids=by_id)
        except OmniError as exc:
            _logger.warning('Pencocokan status WhatsApp gagal: %s', exc.code)
            return
        logs._follow({'last_checked_at': now})
        for item in items:
            if str(item['message_id']) in by_id:
                by_id[str(item['message_id'])]._apply_item(item)
