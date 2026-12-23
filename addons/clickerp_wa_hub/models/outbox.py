"""Antrean keluar transaksional: ditulis bersama log, lalu diproses pekerja terjadwal di luar transaksi pengguna."""
import json
import logging
from datetime import timedelta

from odoo import api, fields, models, modules
from odoo.exceptions import AccessError

from ..lib.guard import internal, is_internal
from .client import OmniError

_logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 6
STALE_MINUTES = 10


class WaOutboxEvent(models.Model):
    _name = 'clickerp.wa.outbox.event'
    _description = 'Antrean WhatsApp'
    _order = 'id desc'
    _rec_name = 'idempotency_key'

    event_type = fields.Selection([('send_message', 'Kirim Pesan'), ('sync_directory', 'Sinkronkan Pengguna dan Nomor')], 'Pekerjaan', required=True, readonly=True)
    idempotency_key = fields.Char('Kunci Unik', required=True, readonly=True)
    dispatch_id = fields.Many2one('clickerp.wa.dispatch.log', 'Pesan', readonly=True, index=True, ondelete='restrict')
    payload_json = fields.Text(readonly=True, groups='base.group_system')
    state = fields.Selection([('pending', 'Menunggu'), ('sending', 'Diproses'), ('retry', 'Akan Dicoba Lagi'), ('blocked', 'Perlu Pilih Kontak'), ('done', 'Selesai'),
                              ('cancelled', 'Dibatalkan'), ('dead_letter', 'Gagal, Perlu Diperiksa')], 'Status', default='pending', required=True, readonly=True, index=True)
    attempts = fields.Integer('Percobaan', readonly=True)
    next_attempt_at = fields.Datetime('Diproses Setelah', required=True, readonly=True, default=fields.Datetime.now, index=True)
    claimed_at = fields.Datetime('Mulai Diproses', readonly=True)
    last_error = fields.Char('Galat Terakhir', readonly=True)
    send_key = fields.Char(readonly=True, help='Kunci yang dipakai ke OmniCRM. Hanya berganti setelah OmniCRM memastikan pesan lama belum tersimpan.')
    unsure = fields.Boolean(readonly=True, help='OmniCRM menjawab galat server; status pesan wajib diperiksa sebelum mengirim lagi.')
    company_id = fields.Many2one(related='dispatch_id.company_id', store=True)

    _key_unique = models.Constraint('unique(idempotency_key)', 'Pekerjaan ini sudah ada di antrean.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Antrean hanya diisi oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Antrean tidak dapat diubah langsung.'))
        return super().write(vals)

    @api.model
    def _enqueue(self, event_type, key, payload, dispatch=None, at=None):
        at = at or fields.Datetime.now()
        event = internal(self.sudo()).create({'event_type': event_type, 'idempotency_key': key, 'payload_json': json.dumps(payload),
                                              'dispatch_id': dispatch.id if dispatch else False, 'next_attempt_at': at})
        self._wake(at)
        return event

    @api.model
    def _wake(self, at=None):
        self.env.ref('clickerp_wa_hub.cron_outbox').sudo()._trigger(at)

    def _set(self, vals):
        internal(self.sudo()).write(vals)

    def _close(self, state='done'):
        """Selesai: isi pesan dan tautan mentah dibuang dari antrean, hanya salinan tersamar di log yang tinggal."""
        self._set({'state': state, 'payload_json': False, 'last_error': False})

    def _requeue(self):
        self._set({'state': 'pending', 'attempts': 0, 'next_attempt_at': fields.Datetime.now(), 'last_error': False})
        self._wake()

    def action_retry(self):
        """Coba lagi dengan kunci yang sama, sehingga OmniCRM tidak mengirim pesan dua kali."""
        self.check_access('write')
        for event in self.sudo().filtered(lambda e: e.state in ('dead_letter', 'retry')):
            if event.dispatch_id.state == 'failed':
                event.dispatch_id._follow({'state': 'queued', 'failed_at': False, 'error_code': False, 'error_message': False})
            event._requeue()
        return True

    # ------------------------------------------------------------------ pekerja
    def _commit(self):
        if modules.module.current_test:
            self.env.flush_all()
        else:
            self.env.cr.commit()

    @api.model
    def _cron_process(self, limit=50):
        now = fields.Datetime.now()
        due = self.sudo().search(['|', '&', ('state', 'in', ('pending', 'retry')), ('next_attempt_at', '<=', now),
                                  '&', ('state', '=', 'sending'), ('claimed_at', '<', now - timedelta(minutes=STALE_MINUTES))], order='next_attempt_at, id', limit=limit)
        if due and self.env['clickerp.wa.config']._problems():
            _logger.warning('Antrean WhatsApp ditahan: koneksi OmniCRM belum diatur.')
            return
        for event in due:
            event._run()
        if len(due) == limit:
            self._wake()

    def _run(self):
        """Klaim → simpan → hubungi OmniCRM → simpan hasil. Transaksi tidak terbuka dengan perubahan selama panggilan jaringan."""
        self.ensure_one()
        event = self.try_lock_for_update()
        if not event:
            return
        event.invalidate_recordset()
        if event.state not in ('pending', 'retry', 'sending'):
            return
        event._set({'state': 'sending', 'attempts': event.attempts + 1, 'claimed_at': fields.Datetime.now()})
        self._commit()
        try:
            getattr(event, f'_do_{event.event_type}')()
        except OmniError as exc:
            event._failed(exc)
        except Exception as exc:  # noqa: BLE001 - satu pesan bermasalah tidak boleh menghentikan antrean
            _logger.exception('Antrean WhatsApp %s gagal', event.id)
            if not modules.module.current_test:
                self.env.cr.rollback()
            event._failed(OmniError('internal_error', type(exc).__name__, retry=True))
        self._commit()

    def _failed(self, exc):
        last = not exc.retry or self.attempts >= MAX_ATTEMPTS
        wait = max(exc.retry_after or 0, 60 * 2 ** (self.attempts - 1))
        at = fields.Datetime.now() + timedelta(seconds=min(wait, 3600))
        self._set({'state': 'dead_letter' if last else 'retry', 'unsure': self.unsure or exc.status == 500, 'last_error': f'{exc.code}: {exc.message}'[:250], 'next_attempt_at': at})
        if last and self.dispatch_id:
            self.dispatch_id._apply_status('failed', error=exc.code, message=exc.message)
        elif not last:
            self._wake(at)

    def _do_send_message(self):
        log, client = self.dispatch_id, self.env['clickerp.wa.client']
        problem = log._recheck()
        if problem:
            log._cancel(*problem)
            return
        until = log._hold_until()
        if until:
            self._set({'state': 'pending', 'attempts': self.attempts - 1, 'next_attempt_at': until})
            self._wake(until)
            return
        user = self.env['clickerp.wa.user.mapping']._for_user(log.sent_by_user_id)
        preference = self.env['clickerp.wa.contact.preference']._get(log.recipient_phone_e164, create=True)
        key = self.send_key or log.idempotency_key
        self._commit()
        if self.attempts > 1 or self.unsure:
            known = client._message_statuses(keys=[key])
            if known:
                log._apply_status('accepted')
                log._apply_item(known[0])
                self._close()
                return
            if self.unsure:
                # Kontrak OmniCRM: setelah galat 500 dan pesan terbukti belum tersimpan, kirim dengan kunci baru.
                base, _sep, number = key.partition('.r')
                key = f'{base}.r{int(number or 0) + 1}'
                self._set({'send_key': key, 'unsure': False})
                self._commit()
        try:
            contact = preference.omni_contact_id
            if not contact:
                found = client._lookup_contact(user, log.recipient_phone_e164)
                if found['ambiguous']:
                    self._ask_contact(found['candidates'])
                    return
                contact = found['contact_id']
            message = client._send_message(user, log, json.loads(self.sudo().payload_json or '{}'), key, contact)
        except OmniError as exc:
            if not self._refused(exc, user, preference):
                raise
            return
        log._follow({'omnicrm_message_id': str(message['id']), 'omnicrm_conversation_id': message.get('conversation_id') or False,
                     'awaiting_approval': bool(message.get('awaiting_approval')),
                     'omnicrm_conversation_url': self.env['clickerp.wa.config']._safe_thread_url(client._thread_url(message.get('conversation_id')))})
        log._apply_status(message.get('status') or 'accepted', error='send_failed', message=str(message.get('error') or ''))
        self._close()

    def _ask_contact(self, candidates):
        log = self.dispatch_id
        if not candidates:
            raise OmniError('contact_hidden', self.env._('Nomor ini dipakai beberapa kontak di OmniCRM yang tidak boleh Anda lihat. Minta admin OmniCRM menggabungkannya.'))
        log._follow({'state': 'needs_contact', 'contact_candidates_json': json.dumps(candidates)})
        self._set({'state': 'blocked', 'attempts': 0})
        log._chatter(self.env._('WhatsApp ke %s ditahan: ada beberapa kontak dengan nomor ini di OmniCRM. Buka “WA” lalu pilih kontaknya.', log.recipient_phone_e164))

    def _refused(self, exc, mapping, preference):
        """Penolakan yang punya tindak lanjut pasti. → Benar bila sudah ditangani sepenuhnya; selain itu galatnya diteruskan."""
        if exc.code == 'contact_ambiguous':
            self._ask_contact(self.env['clickerp.wa.client']._candidates(exc.details.get('candidates')))
            return True
        if exc.code == 'acting_user_inactive':
            mapping.is_active = False
        if exc.code == 'not_found' and preference.omni_contact_id:
            preference.omni_contact_id = False  # kontak pilihan sudah digabung atau dihapus; cari ulang
            exc.retry = True
        if exc.code == 'send_blocked':
            blockers = [b for b in exc.details.get('blockers') or [] if isinstance(b, dict) and b.get('code')]
            codes = {b['code'] for b in blockers}
            if blockers:
                exc.code, exc.message = str(blockers[0]['code'])[:60], ' '.join(str(b.get('message') or b['code']) for b in blockers)[:200]
            if 'contact_ambiguous' in codes:
                preference.omni_contact_id = False
            if 'human_handover_active' in codes:
                preference.human_handover_active = True
            values = {n: True for n, code in (('marketing_opt_out', 'marketing_opt_out'), ('transactional_opt_out', 'hard_dnc')) if code in codes}
            if values:
                preference._apply_opt_out(values, fields.Datetime.now())
        return False

    def _do_sync_directory(self):
        client = self.env['clickerp.wa.client']
        inboxes, users = client._list('inboxes'), client._list('users')
        self.env['clickerp.wa.inbox']._sync(inboxes)
        self.env['clickerp.wa.user.mapping']._sync(users)
        self._close()
