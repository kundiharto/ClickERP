import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..lib.guard import internal, is_internal
from ..lib.moments import moment_of
from ..lib.text import one_sentence

_logger = logging.getLogger(__name__)
REPLY_DAYS = 14
# Bidang yang boleh disimpan. Isi percakapan, lampiran, dan nama pelanggan sengaja tidak termasuk (K6), termasuk bila admin
# OmniCRM keliru melanggan `message.*` yang membawa isi chat.
KEEP_TOP = ('message_id', 'idempotency_key', 'conversation_id', 'conversation_url', 'status', 'awaiting_approval', 'error_code', 'sent_at', 'delivered_at', 'read_at',
            'failed_at', 'replied_at', 'updated_at', 'contact_id', 'phone_e164', 'marketing_opt_out', 'transactional_opt_out', 'level', 'active')
KEEP = {'message': ('conversation_id', 'direction'), 'contact': ('phone_e164',)}


def sanitize(event):
    data = event.get('data') if isinstance(event.get('data'), dict) else {}
    out = {k: data[k] for k in KEEP_TOP if isinstance(data.get(k), (str, bool))}
    if event.get('event') == 'message_status.replied' and isinstance(data.get('reply_summary'), str):
        out['reply_summary'] = one_sentence(data['reply_summary'])
    for part, names in KEEP.items():
        if isinstance(data.get(part), dict):
            out[part] = {n: data[part][n] for n in names if isinstance(data[part].get(n), (str, bool))}
    return out


class WaWebhookEvent(models.Model):
    _name = 'clickerp.wa.webhook.event'
    _description = 'Kabar dari OmniCRM'
    _order = 'id desc'
    _rec_name = 'event_type'

    event_id = fields.Char('ID Kabar', required=True, readonly=True)
    event_type = fields.Char('Jenis', required=True, readonly=True)
    occurred_at = fields.Datetime('Terjadi', readonly=True)
    payload_json = fields.Text('Data', readonly=True, help='Tanpa isi percakapan.')
    state = fields.Selection([('done', 'Diproses'), ('ignored', 'Tidak Terkait'), ('retry', 'Akan Dicoba Lagi'), ('dead_letter', 'Gagal, Perlu Diperiksa')], 'Status',
                             required=True, readonly=True, default='retry', index=True)
    attempts = fields.Integer('Percobaan', readonly=True)
    last_error = fields.Char('Galat Terakhir', readonly=True)

    _event_unique = models.Constraint('unique(event_id)', 'Kabar ini sudah diterima.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Kabar OmniCRM hanya dicatat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Kabar OmniCRM tidak dapat diubah.'))
        return super().write(vals)

    @api.model
    def _receive(self, event):
        """→ kabar yang tercatat, atau kosong bila sudah pernah diterima."""
        Event = internal(self.sudo())
        if Event.search_count([('event_id', '=', event['id'])]):
            return Event.browse()
        rec = Event.create({'event_id': event['id'], 'event_type': str(event['event'])[:100], 'occurred_at': moment_of(event.get('timestamp')),
                            'payload_json': json.dumps(sanitize(event))})
        rec._process()
        return rec

    def _process(self):
        for rec in internal(self.sudo()):
            try:
                with self.env.cr.savepoint():
                    handled = rec._handle(json.loads(rec.payload_json or '{}'))
                rec.write({'state': 'done' if handled else 'ignored', 'attempts': rec.attempts + 1, 'last_error': False})
            except Exception as exc:  # noqa: BLE001 - kabar yang gagal dicoba lagi oleh pekerja terjadwal
                _logger.exception('Kabar OmniCRM %s gagal diproses', rec.event_id)
                rec.write({'state': 'dead_letter' if rec.attempts >= 4 else 'retry', 'attempts': rec.attempts + 1, 'last_error': type(exc).__name__})

    def action_retry(self):
        self.check_access('write')
        self._process()
        return True

    @api.model
    def _cron_retry(self):
        self.sudo().search([('state', '=', 'retry')], limit=100)._process()

    # ------------------------------------------------------------------ penangan
    def _handle(self, data):
        """→ Benar bila kabar ini menyangkut ClickERP."""
        kind, Preference = self.event_type, self.env['clickerp.wa.contact.preference']
        if kind.startswith('message_status.'):
            log = self._log_of(data)
            if log:
                log._apply_item(data)
            return bool(log)
        if kind == 'contact.opt_out_changed' and data.get('phone_e164'):
            level = data.get('level')
            Preference._get(data['phone_e164'], create=True)._apply_opt_out(
                {'marketing_opt_out': data.get('marketing_opt_out', level in ('marketing', 'all') if level else None),
                 'transactional_opt_out': data.get('transactional_opt_out', level == 'all' if level else None)}, self.occurred_at)
            return True
        if kind == 'conversation.handover_changed' and isinstance(data.get('active'), bool):
            log = self._logs().search([('omnicrm_conversation_id', '=', data['conversation_id'])], limit=1) if data.get('conversation_id') else self._logs()
            preference = Preference._get(log.recipient_phone_e164, create=True) if log else \
                Preference.sudo().search([('omni_contact_id', '=', data['contact_id'])], limit=1) if data.get('contact_id') else Preference
            if preference:
                preference.human_handover_active = data['active']
            return bool(preference)
        if kind == 'message.received' and (data.get('message') or {}).get('direction') == 'in':
            # Tidak dianjurkan dilanggan karena membawa isi chat. Bila tetap datang, hanya waktu dan nomornya yang dipakai.
            phone, conversation = (data.get('contact') or {}).get('phone_e164'), data['message'].get('conversation_id')
            since = fields.Datetime.subtract(self.occurred_at, days=REPLY_DAYS)
            log = self._logs().search([('sent_at', '>=', since), ('sent_at', '<=', self.occurred_at), ('omnicrm_conversation_id', '=', conversation)], limit=1) \
                if conversation else self._logs()
            if log:
                log._note_reply(self.occurred_at)
            elif phone:
                Preference._get(phone, create=True)._note_inbound(self.occurred_at)
            return bool(log or phone)
        return False

    def _logs(self):
        return self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False)

    def _log_of(self, data):
        """Cocokkan ID pesan dulu, lalu kunci: webhook bisa tiba sebelum jawaban pengiriman tersimpan."""
        log = self._logs().search([('omnicrm_message_id', '=', data['message_id'])], limit=1) if data.get('message_id') else self._logs()
        key = (data.get('idempotency_key') or '').split('.r')[0]
        return log or (self._logs().search([('idempotency_key', '=', key), ('omnicrm_message_id', '=', False)], limit=1) if key else log)
