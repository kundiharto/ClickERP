import logging
from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, ConcurrencyError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from .insight_rules import RULES, _usable

_logger = logging.getLogger(__name__)

STALE_MINUTES = 10
SNOOZE_DAYS = 7
SEVERITY_ORDER = {'critical': 0, 'warning': 1, 'info': 2}
MAX_USERS_PER_CRON = 300


class Insight(models.Model):
    _name = 'clickerp.insight'
    _description = 'Rekomendasi proaktif'
    _order = 'id'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    code = fields.Char(required=True, index=True)
    title = fields.Char(required=True)
    body = fields.Text()
    severity = fields.Selection([('critical', 'Kritis'), ('warning', 'Perlu perhatian'), ('info', 'Info')], required=True)
    res_model = fields.Char()
    domain = fields.Json()
    count = fields.Integer()
    amount = fields.Float()
    prompt = fields.Text()
    state = fields.Selection([('open', 'Terbuka'), ('dismissed', 'Ditunda')], default='open', required=True, index=True)
    snooze_until = fields.Date()
    dismissed_count = fields.Integer()

    _user_code_unique = models.Constraint('unique(user_id, code)', 'Satu rekomendasi per aturan per pengguna.')

    # ---- penyegaran
    @api.model
    def _refresh_for(self, user):
        """Hitung ulang semua aturan dengan hak `user`; simpan/perbarui/hapus rekomendasi miliknya."""
        env_user = self.env(user=user)
        store = self.sudo()  # pembukuan sistem; data bisnis dibaca dengan env_user
        existing = {i.code: i for i in store.search([('user_id', '=', user.id)])}
        today = fields.Date.today()
        for r in RULES:
            if not _usable(env_user, r['requires']):
                if r['code'] in existing:
                    existing.pop(r['code']).unlink()
                continue
            try:
                with self.env.cr.savepoint():
                    res = r['fn'](env_user)
            except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
                raise  # bentrok penulisan serentak, transaksi sudah batal: Odoo mengulang permintaan ini sendiri
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Aturan rekomendasi %s gagal untuk user %s', r['code'], user.id)
                continue
            rec = existing.get(r['code'])
            if not res:
                if rec:
                    rec.unlink()
                continue
            vals = {k: res[k] for k in ('title', 'body', 'severity', 'res_model', 'domain', 'count', 'amount', 'prompt')}
            if rec:
                still_snoozed = (rec.state == 'dismissed' and rec.snooze_until and rec.snooze_until >= today
                                 and res['count'] <= rec.dismissed_count)
                if not still_snoozed:
                    vals['state'] = 'open'
                rec.write(vals)
            else:
                try:
                    with self.env.cr.savepoint():
                        store.create({'user_id': user.id, 'code': r['code'], **vals})
                except UniqueViolation as e:
                    # lampu rekomendasi dan dashboard menyegarkan bersamaan: minta Odoo mengulang permintaan dengan data terbaru
                    raise ConcurrencyError('Rekomendasi sedang disegarkan bersamaan.') from e
        self.env['ir.config_parameter'].sudo().set_str(f'clickerp_insights.last_refresh.{user.id}', fields.Datetime.to_string(fields.Datetime.now()))

    @api.model
    def _is_stale(self, user):
        raw = self.env['ir.config_parameter'].sudo().get_str(f'clickerp_insights.last_refresh.{user.id}')
        if not raw:
            return True
        return fields.Datetime.from_string(raw) < fields.Datetime.now() - timedelta(minutes=STALE_MINUTES)

    @api.model
    def _cron_refresh_all(self):
        users = self.env['res.users'].search([('share', '=', False), ('active', '=', True)], limit=MAX_USERS_PER_CRON)
        for user in users:
            try:
                with self.env.cr.savepoint():
                    self._refresh_for(user)
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Penyegaran rekomendasi gagal untuk user %s', user.id)

    # ---- API untuk UI
    @api.model
    def get_feed(self, force=False):
        user = self.env.user
        if force or self._is_stale(user):
            self._refresh_for(user)
        items = sorted(self.search([('user_id', '=', user.id), ('state', '=', 'open')]),
                       key=lambda i: (SEVERITY_ORDER[i.severity], -i.amount, i.id))
        return {
            'items': [{
                'id': i.id, 'code': i.code, 'title': i.title, 'body': i.body or '', 'severity': i.severity,
                'res_model': i.res_model, 'domain': i.domain or [], 'count': i.count, 'prompt': i.prompt or '',
            } for i in items],
            'counts': {s: sum(1 for i in items if i.severity == s) for s in SEVERITY_ORDER},
        }

    def dismiss(self):
        """Tunda rekomendasi 7 hari (atau sampai jumlahnya bertambah)."""
        for rec in self:
            if rec.user_id != self.env.user:
                raise AccessError('Rekomendasi ini milik pengguna lain.')
            rec.sudo().write({'state': 'dismissed', 'dismissed_count': rec.count,
                              'snooze_until': fields.Date.today() + timedelta(days=SNOOZE_DAYS)})
        return True
