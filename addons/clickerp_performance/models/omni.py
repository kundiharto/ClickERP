"""Metrik agen OmniCRM, hanya dibaca. Alamat, kunci, dan pemeriksaan host memakai penghubung WhatsApp yang sudah ada."""
import logging
from datetime import UTC, date, datetime, timedelta

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)
PATH = ('OMNICRM_PATH_AGENT_METRICS', '/api/v1/metrics/agent-performance')
STALE_HOURS = 26
STATES = [('ok', 'Terhubung'), ('partial', 'Sebagian'), ('stale', 'Data Lama'), ('failed', 'Gagal'), ('unavailable', 'Belum Tersedia')]


class OmniAgentMetric(models.Model):
    _name = 'clickerp.omni.agent.metric'
    _description = 'Metrik Agen OmniCRM'
    _order = 'date desc, id desc'
    _rec_name = 'omni_user_id'

    date = fields.Date('Tanggal', required=True, readonly=True, index=True)
    omni_user_id = fields.Char('ID Agen OmniCRM', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Pengguna', readonly=True, index=True, ondelete='set null')
    handled = fields.Integer('Percakapan Ditangani', readonly=True)
    resolved = fields.Integer('Percakapan Selesai', readonly=True)
    first_response_seconds = fields.Integer('Rata-Rata Respons Pertama (detik)', readonly=True, aggregator=None)
    first_response_known = fields.Boolean('Respons Pertama Tercatat', readonly=True, help='Kosong berarti OmniCRM tidak mengirim angkanya, bukan nol detik.')
    synced_at = fields.Datetime('Diambil', readonly=True)

    _day = models.Constraint('unique(omni_user_id, date)', 'Metrik agen untuk tanggal ini sudah ada.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Metrik OmniCRM hanya diisi oleh penyelarasan.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Metrik OmniCRM tidak dapat diubah.'))
        return super().write(vals)

    @api.model
    def _rates(self, company, period):
        """{user_id: rasio selesai}. Pengguna tanpa data tidak muncul, jadi tidak pernah dianggap nol."""
        rows = self.sudo()._read_group([('date', '>=', period.date_from), ('date', '<=', period.date_to), ('user_id', '!=', False)], ['user_id'], ['handled:sum', 'resolved:sum'])
        return {user.id: resolved / handled for user, handled, resolved in rows if handled}


class OmniSync(models.Model):
    _name = 'clickerp.omni.sync'
    _description = 'Penyelarasan Metrik OmniCRM'
    _order = 'id desc'
    _rec_name = 'started_at'

    started_at = fields.Datetime('Waktu', required=True, readonly=True)
    date_from = fields.Date('Dari', readonly=True)
    date_to = fields.Date('Sampai', readonly=True)
    result = fields.Selection(STATES, 'Hasil', required=True, readonly=True)
    reason = fields.Char('Penjelasan', readonly=True)
    received = fields.Integer('Baris Diterima', readonly=True)
    stored = fields.Integer('Baris Disimpan', readonly=True)
    rejected = fields.Integer('Baris Ditolak', readonly=True)
    unmapped = fields.Char('Agen Belum Dipasangkan', readonly=True)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Catatan penyelarasan tidak dapat diubah.'))
        return super().write(vals)

    @api.model
    def _status(self):
        last = self.sudo().search([], limit=1)
        if not last:
            return {'state': 'unavailable', 'label': self.env._('belum pernah diselaraskan'), 'at': None}
        return {'state': last.result, 'label': last.reason or dict(STATES)[last.result], 'at': fields.Datetime.to_string(last.started_at)}

    @api.model
    def _fetch(self, date_from, date_to):
        """→ isi JSON. Melempar galat ber-`code` dari penghubung."""
        config = self.env['clickerp.wa.config'].sudo()
        return self.env['clickerp.wa.client'].sudo()._request('GET', config._env(*PATH), params={'from': date_from.isoformat(), 'to': date_to.isoformat()})

    @api.model
    def _clean(self, row, date_from, date_to):
        """Baris sah → nilai; None bila bentuknya salah. Hanya angka yang diambil; isi percakapan tidak pernah disimpan."""
        try:
            day, agent = date.fromisoformat(str(row['date'])[:10]), str(row['agent_id']).strip()
            handled, resolved = row['conversations_handled'], row['conversations_resolved']
            response = row.get('first_response_seconds')
        except (KeyError, TypeError, ValueError):
            return None
        numbers = [handled, resolved, *([response] if response is not None else [])]
        if not agent or len(agent) > 64 or not date_from <= day <= date_to or any(isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < 10 ** 8 for n in numbers) or resolved > handled:
            return None
        return (agent, day), {'handled': handled, 'resolved': resolved, 'first_response_seconds': response or 0, 'first_response_known': response is not None}

    @api.model
    def _sync(self, days=7):
        now, today = self.env['clickerp.work.hours']._now(), fields.Date.today()
        date_from = today - timedelta(days=days)
        vals = {'started_at': now, 'date_from': date_from, 'date_to': today}
        Sync = internal(self.sudo())
        if 'clickerp.wa.client' not in self.env:
            return Sync.create({**vals, 'result': 'unavailable', 'reason': self.env._('Modul WhatsApp belum terpasang.')})
        problems = self.env['clickerp.wa.config'].sudo()._problems()
        if problems:
            return Sync.create({**vals, 'result': 'unavailable', 'reason': problems[0]})
        try:
            content = self._fetch(date_from, today)
        except Exception as exc:  # noqa: BLE001 - integrasi tidak boleh menghentikan penghitungan
            status = getattr(exc, 'status', 0)
            reason = self.env._('OmniCRM belum menyediakan metrik agen.') if status == 404 else (getattr(exc, 'message', '') or type(exc).__name__)
            _logger.info('Metrik OmniCRM tidak terambil: %s', getattr(exc, 'code', type(exc).__name__))
            return Sync.create({**vals, 'result': 'unavailable' if status == 404 else 'failed', 'reason': str(reason)[:200]})
        rows = content.get('data')
        if not isinstance(rows, list):
            return Sync.create({**vals, 'result': 'failed', 'reason': self.env._('Jawaban OmniCRM tidak sesuai bentuknya.')})
        valid = {}
        cleaned = [self._clean(row, date_from, today) if isinstance(row, dict) else None for row in rows[:20000]]
        for item in filter(None, cleaned):
            valid[item[0]] = item[1]    # baris ganda: yang terakhir dipakai, tidak dijumlahkan
        agents = {agent for agent, _day in valid}
        mapping = {m.omni_user_id: m.user_id.id for m in self.env['clickerp.wa.user.mapping'].sudo().search([('omni_user_id', 'in', list(agents)), ('is_active', '=', True)])}
        Metric = internal(self.env['clickerp.omni.agent.metric'].sudo())
        known = {(m.omni_user_id, m.date): m for m in Metric.search([('omni_user_id', 'in', list(agents)), ('date', '>=', date_from), ('date', '<=', today)])}
        for (agent, day), data in valid.items():
            data = {**data, 'user_id': mapping.get(agent, False), 'synced_at': now}
            known[agent, day].write(data) if (agent, day) in known else Metric.create({'omni_user_id': agent, 'date': day, **data})
        bad, unmapped = cleaned.count(None), sorted(agents - set(mapping))
        result, reason = 'ok', False
        if bad or unmapped:
            result, reason = 'partial', self.env._('%(b)s baris ditolak, %(u)s agen belum dipasangkan.', b=bad, u=len(unmapped))
        if self._is_stale((content.get('meta') or {}).get('generated_at') if isinstance(content.get('meta'), dict) else None, now):
            result, reason = 'stale', self.env._('Data OmniCRM lebih dari %s jam yang lalu.', STALE_HOURS)
        return Sync.create({**vals, 'result': result, 'reason': reason, 'received': len(rows), 'stored': len(valid), 'rejected': bad, 'unmapped': ', '.join(unmapped)[:250] or False})

    @api.model
    def _cron_sync(self):
        """Berjalan tiap jam: berhasil atau belum tersedia → sekali sehari; gagal atau data lama → dicoba lagi jam berikutnya."""
        last = self.sudo().search([], limit=1)
        if last and last.result in ('ok', 'partial', 'unavailable') and last.started_at > self.env['clickerp.work.hours']._now() - timedelta(hours=20):
            return
        self._sync()

    @staticmethod
    def _is_stale(value, now):
        try:
            moment = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        except ValueError:
            return False
        if moment.tzinfo:
            moment = moment.astimezone(UTC).replace(tzinfo=None)
        return now - moment > timedelta(hours=STALE_HOURS)

    def action_sync(self):
        if not self.env.user.has_group('clickerp_performance.group_kpi_policies'):
            raise AccessError(self.env._('Anda tidak berhak menyelaraskan metrik.'))
        self._sync()
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
