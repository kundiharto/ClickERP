"""Outbox peristiwa domain: ditulis dalam transaksi yang sama dengan perubahan, diproses idempoten."""
import json
import logging
from datetime import timedelta

from odoo import api, fields, models

from .util import internal, is_internal

_logger = logging.getLogger(__name__)

HANDLERS = {}
MAX_ATTEMPTS = 5


def on_event(code):
    """Dekorator metode model: `@on_event('pi.validity.expired')` pada metode `(self, event, payload)` model abstrak/biasa."""
    def deco(fn):
        fn._pi_event = code
        return fn
    return deco


class DomainEvent(models.Model):
    _name = 'clickerp.domain.event'
    _description = 'Peristiwa Domain'
    _order = 'id desc'
    _rec_name = 'code'

    code = fields.Char('Kode Peristiwa', required=True, readonly=True, index=True)
    res_model = fields.Char('Model', readonly=True)
    res_id = fields.Many2oneReference('Rekaman', model_field='res_model', readonly=True)
    payload_json = fields.Text('Data (ID saja)', readonly=True)
    idempotency_key = fields.Char('Kunci Idempotensi', required=True, readonly=True)
    occurred_at = fields.Datetime('Terjadi', required=True, readonly=True, default=lambda s: s.env.cr.now())
    state = fields.Selection([('pending', 'Menunggu'), ('done', 'Selesai'), ('failed', 'Akan Dicoba Lagi'), ('dead', 'Gagal Permanen')],
                             'Status', default='pending', required=True, readonly=True, index=True)
    attempts = fields.Integer('Percobaan', readonly=True)
    next_attempt_at = fields.Datetime('Coba Lagi Setelah', readonly=True)
    last_error = fields.Char('Galat Terakhir', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, readonly=True)

    _key_unique = models.Constraint('unique(idempotency_key)', 'Peristiwa ini sudah tercatat.')

    @api.model
    def _emit(self, code, record=None, payload=None, key=None):
        """Catat peristiwa sekali per kunci. Mengembalikan peristiwa (lama bila sudah ada)."""
        model = record._name if record else False
        res_id = record.id if record else False
        key = key or f'{code}:{model}:{res_id}'
        existing = self.sudo().search([('idempotency_key', '=', key)], limit=1)
        if existing:
            return existing
        company = record.company_id if record and 'company_id' in record._fields and record.company_id else self.env.company
        return internal(self.sudo()).create({
            'code': code, 'res_model': model, 'res_id': res_id, 'idempotency_key': key,
            'payload_json': json.dumps(payload or {}, default=str), 'company_id': company.id})

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            from odoo.exceptions import AccessError
            raise AccessError(self.env._('Peristiwa hanya dicatat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            from odoo.exceptions import AccessError
            raise AccessError(self.env._('Peristiwa tidak dapat diubah langsung.'))
        return super().write(vals)

    def action_retry(self):
        """Coba lagi peristiwa gagal permanen setelah penyebabnya diperbaiki."""
        self.check_access('write')
        internal(self.sudo()).write({'state': 'pending', 'attempts': 0, 'next_attempt_at': False})
        self._process()
        return True

    @api.model
    def _handlers_for(self, code):
        """(nama_model, nama_metode) untuk kode peristiwa, ditemukan dari registri."""
        out = []
        for model_name, Model in self.env.registry.items():
            for attr in dir(Model):
                fn = getattr(Model, attr, None)
                if callable(fn) and getattr(fn, '_pi_event', None) == code:
                    out.append((model_name, attr))
        return out

    def _process(self):
        Handled = self.env['clickerp.domain.event.handled'].sudo()
        for event in self.sudo():
            payload = json.loads(event.payload_json or '{}')
            error = None
            for model_name, method in self._handlers_for(event.code):
                handler = f'{model_name}.{method}'
                if Handled.search_count([('event_id', '=', event.id), ('handler', '=', handler)]):
                    continue
                try:
                    with self.env.cr.savepoint():
                        getattr(self.env[model_name].sudo(), method)(event, payload)
                        internal(Handled).create({'event_id': event.id, 'handler': handler})
                except Exception as exc:  # noqa: BLE001 - dicoba ulang, tidak boleh menghentikan antrean
                    _logger.exception('Penangan %s gagal untuk peristiwa %s', handler, event.code)
                    error = f'{handler}: {type(exc).__name__}: {exc}'[:500]
            if error:
                attempts = event.attempts + 1
                internal(event).write({
                    'attempts': attempts, 'last_error': error,
                    'state': 'dead' if attempts >= MAX_ATTEMPTS else 'failed',
                    'next_attempt_at': self.env.cr.now() + timedelta(minutes=2 ** attempts)})
            else:
                internal(event).write({'state': 'done', 'last_error': False})

    @api.model
    def _cron_process(self, limit=200):
        now = self.env.cr.now()
        self.sudo().search(['|', ('state', '=', 'pending'), '&', ('state', '=', 'failed'), ('next_attempt_at', '<=', now)],
                           order='id', limit=limit)._process()


class DomainEventHandled(models.Model):
    _name = 'clickerp.domain.event.handled'
    _description = 'Peristiwa yang Sudah Ditangani'

    event_id = fields.Many2one('clickerp.domain.event', required=True, ondelete='cascade', index=True)
    handler = fields.Char(required=True)

    _unique = models.Constraint('unique(event_id, handler)', 'Penangan sudah berjalan untuk peristiwa ini.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            from odoo.exceptions import AccessError
            raise AccessError(self.env._('Catatan penanganan hanya dibuat oleh sistem.'))
        return super().create(vals_list)
