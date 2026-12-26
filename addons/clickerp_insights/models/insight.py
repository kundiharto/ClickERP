import logging
from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, ConcurrencyError, UserError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..lib import registry
from ..lib.guard import is_system, system
from .insight_rules import RULES, _usable
from .run import BUSY, DRAFT
from .run import STATES as RUN_STATES

_logger = logging.getLogger(__name__)

STALE_MINUTES = 10
SNOOZE_DAYS = 7
IGNORE_DAYS = 30
SEVERITY_ORDER = {'critical': 0, 'warning': 1, 'info': 2}
MAX_USERS_PER_CRON = 300
STATES = [('new', 'Baru'), ('seen', 'Sudah Dilihat'), ('snoozed', 'Ditunda'), ('actioned', 'Ditindaklanjuti'), ('dismissed', 'Diabaikan'), ('resolved', 'Selesai'), ('expired', 'Kedaluwarsa')]
SHOWN, CLOSED = ('new', 'seen'), ('dismissed', 'resolved', 'expired')
URGENCY = [('now', 'Hari ini'), ('soon', 'Dalam 3 hari'), ('week', 'Minggu ini'), ('later', 'Bisa dijadwalkan')]
SUMMARY_PRIORITY = {'critical': 'high', 'warning': 'normal', 'info': 'low'}
PRIORITY = [('urgent', 'Mendesak'), ('high', 'Tinggi'), ('normal', 'Sedang'), ('low', 'Rendah')]
RANK = {key: i for i, (key, _label) in enumerate(PRIORITY)}


class Insight(models.Model):
    _name = 'clickerp.insight'
    _description = 'Rekomendasi proaktif'
    _order = 'id'
    _rec_name = 'title'

    user_id = fields.Many2one('res.users', 'Untuk', required=True, index=True, ondelete='cascade')
    code = fields.Char('Kode Aturan', required=True, index=True)
    title = fields.Char('Masalah', required=True)
    body = fields.Text('Penjelasan')
    severity = fields.Selection([('critical', 'Kritis'), ('warning', 'Perlu perhatian'), ('info', 'Info')], 'Tingkat', required=True)
    res_model = fields.Char()
    domain = fields.Json()
    count = fields.Integer()
    amount = fields.Float()
    prompt = fields.Text()
    state = fields.Selection(STATES, 'Status', default='new', required=True, index=True)
    snooze_until = fields.Date('Ditunda Sampai')
    dismissed_count = fields.Integer()

    # ---- rekomendasi per dokumen
    active = fields.Boolean(default=True, help='Mati berarti sudah menjadi riwayat.')
    dedup_key = fields.Char('Kunci Unik', required=True, index=True, readonly=True)
    rule_id = fields.Many2one('clickerp.insight.rule', 'Aturan', readonly=True, index='btree_not_null', ondelete='set null')
    version_id = fields.Many2one('clickerp.insight.rule.version', 'Versi Aturan', readonly=True, ondelete='restrict')
    domain_id = fields.Many2one('clickerp.insight.domain', 'Bidang', readonly=True, index='btree_not_null', ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, index=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', readonly=True)
    res_name = fields.Char('Nama Dokumen', readonly=True)
    audience = fields.Char('Sebagai', readonly=True, help='Alasan rekomendasi ini dikirim kepada orang ini.')
    guidance = fields.Char('Yang Sebaiknya Dilakukan', readonly=True)
    cause = fields.Char('Penyebab', readonly=True)
    cause_kind = fields.Selection([('fact', 'Tercatat'), ('inference', 'Dugaan')], 'Dasar Penyebab', readonly=True)
    impact = fields.Char('Dampak', readonly=True)
    expected = fields.Char('Hasil yang Diharapkan', readonly=True)
    evidence = fields.Json('Bukti Terakhir', readonly=True)
    urgency = fields.Selection(URGENCY, 'Kemendesakan', readonly=True)
    priority = fields.Selection(PRIORITY, 'Prioritas', required=True, default='normal', readonly=True, index=True)
    rank = fields.Integer('Urutan', readonly=True, default=99, help='Prioritas lalu kemendesakan; makin kecil makin dulu.')
    due_at = fields.Datetime('Tenggat', readonly=True)
    responsible_id = fields.Many2one('res.users', 'Penanggung Jawab', readonly=True, ondelete='set null')
    action_id = fields.Many2one('clickerp.insight.action', 'Tindakan Disarankan', readonly=True, ondelete='set null')
    alternative_ids = fields.Many2many('clickerp.insight.action', 'clickerp_insight_alternative_rel', 'insight_id', 'action_id', 'Alternatif', readonly=True)
    workflow = fields.Char('Tombol Dokumen', readonly=True)
    correlation = fields.Char('ID Korelasi', readonly=True, index=True)
    first_seen_at = fields.Datetime('Ditemukan', readonly=True, default=fields.Datetime.now)
    checked_at = fields.Datetime('Terakhir Diperiksa', readonly=True)
    seen_at = fields.Datetime('Dilihat', readonly=True)
    acted_at = fields.Datetime('Ditindaklanjuti', readonly=True)
    closed_at = fields.Datetime('Ditutup', readonly=True, index=True)
    expires_at = fields.Datetime('Kedaluwarsa', readonly=True)
    close_reason = fields.Char('Alasan Ditutup', readonly=True)
    log_ids = fields.One2many('clickerp.insight.log', 'insight_id', 'Riwayat Bukti', readonly=True)
    run_ids = fields.One2many('clickerp.insight.action.run', 'insight_id', 'Tindakan', readonly=True)

    # Baris yang ditutup tetap disimpan, jadi keunikan hanya berlaku bagi yang masih aktif.
    _live_unique = models.UniqueIndex('(user_id, dedup_key) WHERE active', 'Satu rekomendasi aktif per masalah per pengguna.')
    _document = models.Index('(res_model, res_id) WHERE active')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('dedup_key', vals.get('code'))       # ringkasan: satu baris per aturan
        return super().create(vals_list)

    # ---- siklus hidup
    def _move(self, state, reason=None, **vals):
        """Satu-satunya jalan mengganti status, supaya riwayatnya selalu lengkap."""
        now = fields.Datetime.now()
        labels = dict(STATES)
        for rec in self.sudo():
            open_before = rec.state not in CLOSED
            if state in CLOSED:
                rec._finish_screens()       # layar yang sudah disimpan jangan dicatat kedaluwarsa
                if open_before and rec.state in CLOSED:
                    continue                # hasilnya sudah menutup rekomendasi ini
            if rec.state == state and state not in ('snoozed',):
                continue
            stamp = {'seen_at': now} if state == 'seen' else {'acted_at': now} if state == 'actioned' else {}
            if state in CLOSED:
                stamp = {'closed_at': now, 'active': False, 'close_reason': reason or False}
                rec.run_ids.filtered(lambda r: r.state in DRAFT)._progress('expired', labels[state] + (f': {reason}' if reason else ''))
            elif rec.state in CLOSED:
                stamp.update(closed_at=False, active=True, close_reason=False)
            rec.env['clickerp.insight.log']._add(rec, 'status', labels[state] + (f': {reason}' if reason else ''), {'from': rec.state, 'to': state})
            rec.write({'state': state, **stamp, **vals})

    def _finish_screens(self):
        """Dicari langsung, bukan lewat `run_ids`, supaya urutan catatannya di cache pemanggil tidak berubah."""
        self.env['clickerp.insight.action.run'].sudo().search([('insight_id', 'in', self.ids), ('state', 'in', DRAFT), ('workflow', '!=', False)])._finish()

    def _own(self):
        for rec in self:
            if rec.sudo().user_id != self.env.user:
                raise AccessError('Rekomendasi ini milik pengguna lain.')
        return self.sudo()

    def mark_seen(self):
        self._own().filtered(lambda i: i.state == 'new')._move('seen')
        return True

    def snooze(self, days=SNOOZE_DAYS):
        """Tunda sampai sekian hari, atau sampai masalahnya bertambah berat."""
        if not isinstance(days, int) or not 1 <= days <= 90:
            raise UserError(self.env._('Pilih lama penundaan antara 1 dan 90 hari.'))
        for rec in self._own().filtered('active'):
            rec._move('snoozed', self.env._('%s hari', days), dismissed_count=rec.count, snooze_until=self.env.company._clickerp_local_day() + timedelta(days=days))
        return True

    def dismiss(self):
        """Tunda rekomendasi 7 hari (atau sampai jumlahnya bertambah)."""
        return self.snooze(SNOOZE_DAYS)

    def ignore(self, reason=''):
        """Abaikan: ditutup dan tidak dikirim lagi selama masa redam aturannya. Alasannya dipakai menilai mutu aturan."""
        for rec in self._own().filtered('active'):
            rec._move('dismissed', dismissed_count=rec.count, reason=(reason or '').strip()[:200] or self.env._('Diabaikan pengguna'))
        return True

    def reopen(self):
        self._own().filtered(lambda i: i.active and i.state in ('snoozed', 'actioned'))._move('new', self.env._('Dibuka lagi oleh pengguna'), snooze_until=False)
        return True

    @api.model
    def _wake_and_expire(self):
        """Bangunkan yang selesai ditunda dan tutup yang kedaluwarsa."""
        now, today = fields.Datetime.now(), self.env.company._clickerp_local_day()
        rows = self.sudo().search([('rule_id.kind', '!=', 'code'), ('expires_at', '!=', False), ('expires_at', '<=', now)])
        rows._move('expired', self.env._('Melewati masa berlaku rekomendasi'))
        self.sudo().search([('state', '=', 'snoozed'), ('snooze_until', '<', today), ('res_id', '!=', False)])._move('new', self.env._('Masa tunda berakhir'), snooze_until=False)

    # ---- penyegaran ringkasan (aturan bawaan kode)
    @api.model
    def _refresh_for(self, user):
        """Hitung ulang semua aturan dengan hak `user`; simpan, perbarui, atau tutup rekomendasi miliknya."""
        env_user = self.env(user=user)
        store = self.sudo()  # pembukuan sistem; data bisnis dibaca dengan env_user
        existing = {i.code: i for i in store.search([('user_id', '=', user.id), ('res_id', '=', False)])}
        catalog = self.env['clickerp.insight.rule'].sudo()._code_rules()
        today = self.env.company._clickerp_local_day()
        ignored = {i.code: i.dismissed_count for i in store.with_context(active_test=False).search([
            ('user_id', '=', user.id), ('res_id', '=', False), ('state', '=', 'dismissed'), ('closed_at', '>', fields.Datetime.now() - timedelta(days=IGNORE_DAYS))], order='closed_at')}
        for r in RULES:
            entry = catalog.get(r['code'])
            scope = env_user['clickerp.insight.rule']._summary_scope(r['code'])
            if entry and entry.state != 'active' or scope is None or not _usable(env_user, r['requires']):
                if r['code'] in existing:
                    row = existing.pop(r['code'])
                    row._move('expired', self.env._('Aturan dijeda atau tidak lagi berlaku untuk pengguna ini'))
                    if scope is None:
                        row._withhold()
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
                    rec._move('resolved', self.env._('Kondisinya sudah tidak ada'))
                continue
            vals = {k: res[k] for k in ('title', 'body', 'severity', 'res_model', 'domain', 'count', 'amount', 'prompt')}
            vals.update(priority=SUMMARY_PRIORITY[res['severity']], rank=RANK[SUMMARY_PRIORITY[res['severity']]] * 10 + 9, checked_at=fields.Datetime.now(), rule_id=entry.id if entry else False,
                        domain_id=entry.domain_id.id if entry else False)
            if rec:
                still_snoozed = (rec.state == 'snoozed' and rec.snooze_until and rec.snooze_until >= today
                                 and res['count'] <= rec.dismissed_count)
                if rec.state == 'snoozed' and not still_snoozed:
                    rec._move('new', self.env._('Jumlahnya bertambah atau masa tunda berakhir'), snooze_until=False)
                rec.write(vals)
            elif r['code'] not in ignored or res['count'] > ignored[r['code']]:
                try:
                    with self.env.cr.savepoint():
                        store.create({'user_id': user.id, 'code': r['code'], **vals})
                except UniqueViolation as e:
                    # lampu rekomendasi dan dashboard menyegarkan bersamaan: minta Odoo mengulang permintaan dengan data terbaru
                    raise ConcurrencyError('Rekomendasi sedang disegarkan bersamaan.') from e
        self.env['ir.config_parameter'].sudo().set_str(f'clickerp_insights.last_refresh.{user.id}', fields.Datetime.to_string(fields.Datetime.now()))

    def _withhold(self):
        """Kosongkan isi ringkasan yang sudah ditutup karena bukan lagi bagian peran pemiliknya: angkanya jangan tersisa di Riwayat."""
        self.sudo().write({'title': self.env._('Ringkasan ini tidak termasuk peran Anda'), 'body': False, 'amount': 0, 'count': 0, 'domain': [('id', '=', 0)], 'prompt': False})

    @api.model
    def _withhold_history(self):
        """Bersihkan ringkasan lama milik pengguna yang bukan penerimanya. Dipanggil saat pembaruan modul peran."""
        rows = self.sudo().with_context(active_test=False).search([('res_id', '=', False)])
        for user, mine in rows.grouped('user_id').items():
            Rule = self.env['clickerp.insight.rule'].with_user(user)
            hidden = mine.filtered(lambda i: Rule._summary_scope(i.code) is None)
            hidden._move('expired', self.env._('Tidak termasuk peran pengguna ini'))
            hidden._withhold()

    @api.model
    def _refreshed_at(self, user):
        raw = self.env['ir.config_parameter'].sudo().get_str(f'clickerp_insights.last_refresh.{user.id}')
        return fields.Datetime.from_string(raw) if raw else None

    @api.model
    def _is_stale(self, user):
        at = self._refreshed_at(user)
        return not at or at < fields.Datetime.now() - timedelta(minutes=STALE_MINUTES)

    @api.model
    def _ensure_fresh(self, wait=False):
        """Hitung ulang ringkasan pengguna ini bila perlu. Layar tidak menunggu: ia menampilkan hasil tersimpan, lalu meminta lagi dengan `wait`.
        Pengguna yang belum pernah dihitung tetap ditunggu, supaya daftar kosong tidak terbaca sebagai “semua aman”. → masih usang?"""
        user = self.env.user
        if not self._is_stale(user):
            return False
        if not wait and self._refreshed_at(user):
            return True
        self._refresh_for(user)
        return False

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
    def _primary(self):
        """Tindakan utama untuk tombol di lampu. `direct`: tanpa isian dan tanpa persetujuan, jadi langsung berjalan; izinnya tetap diperiksa gerbang saat ditekan."""
        self.ensure_one()
        act, handler = self.action_id, registry.ACTIONS.get(self.action_id.code)
        if not self.res_id or not handler or not act.active or self.run_ids.filtered(lambda r: r.action_id == act and r.state in BUSY):
            return False        # yang sedang berjalan ditampilkan kemajuannya, bukan tombolnya
        spec = act._spec(self.res_model, self.workflow)
        return {'code': act.code, 'name': spec.label if spec else act.name, 'direct': not any(i.get('required') for i in handler.inputs) and not act.needs_approval and not (spec and spec.sensitive)}

    def _waiting(self):
        """Tindakan yang sudah diputuskan pengguna tetapi hasilnya belum ada."""
        self.ensure_one()
        run = self.run_ids.filtered(lambda r: r.state in BUSY)[:1]
        return f'{run.name}: {dict(RUN_STATES)[run.state].lower()}' if run else ''

    def _uncovered(self):
        """Buang ringkasan yang setiap dokumennya sudah punya rekomendasi sendiri untuk pengguna ini. Barisnya tetap ada di Analitik."""
        user, out = self.env.user, self
        for row in self.filtered(lambda i: not i.res_id and i.user_id == user and i.code in registry.COVERS):
            live = self.sudo().search([('user_id', '=', user.id), ('res_model', '=', row.res_model), ('res_id', '!=', False), ('code', 'in', sorted(registry.COVERS[row.code]))]).mapped('res_id')
            if live and row.res_model in self.env and self.env[row.res_model].has_access('read') and not self.env[row.res_model].search_count([*(row.domain or []), ('id', 'not in', live)], limit=1):
                out -= row
        return out

    @api.model
    def get_feed(self, force=False, wait=False):
        """`stale`: isinya hasil terakhir yang tersimpan; panggil lagi dengan `wait` untuk hasil terbaru."""
        user, stale = self.env.user, False
        if force:
            self._refresh_for(user)
        else:
            stale = self._ensure_fresh(wait)
        mine = [('user_id', '=', user.id), ('state', 'in', SHOWN)]
        if force:
            self.env['clickerp.insight.engine'].sudo()._recheck(self.sudo().search([*mine, ('res_id', '!=', False)], limit=100))
        items = sorted(self.search(mine)._uncovered(), key=lambda i: (SEVERITY_ORDER[i.severity], i.rank if i.res_id else 99, -i.amount, i.id))
        return {
            'stale': stale,
            'items': [{
                'id': i.id, 'code': i.code, 'title': i.title, 'body': i.body or '', 'severity': i.severity,
                'res_model': i.res_model, 'domain': i.domain or [], 'count': i.count, 'prompt': i.prompt or '',
                'state': i.state, 'priority': i.priority, 'res_id': i.res_id or False, 'guidance': i.guidance or '', 'primary': i.sudo()._primary(), 'waiting': i.sudo()._waiting(),
            } for i in items],
            'counts': {s: sum(1 for i in items if i.severity == s) for s in SEVERITY_ORDER},
        }


class InsightLog(models.Model):
    """Garis waktu bukti dan keputusan satu rekomendasi. Hanya bertambah."""
    _name = 'clickerp.insight.log'
    _description = 'Riwayat Rekomendasi'
    _order = 'at desc, id desc'
    _rec_name = 'text'

    insight_id = fields.Many2one('clickerp.insight', 'Rekomendasi', required=True, readonly=True, index=True, ondelete='cascade')
    at = fields.Datetime('Waktu', required=True, readonly=True, default=fields.Datetime.now)
    kind = fields.Selection([('evidence', 'Bukti'), ('status', 'Status'), ('action', 'Tindakan')], 'Jenis', required=True, readonly=True)
    text = fields.Char('Keterangan', required=True, readonly=True)
    data = fields.Json(readonly=True)
    user_id = fields.Many2one('res.users', 'Oleh', readonly=True, ondelete='set null')

    @api.model
    def _add(self, insight, kind, text, data=None):
        user = self.env.user
        return system(self.sudo()).create({'insight_id': insight.id, 'kind': kind, 'text': text[:500], 'data': data or False, 'user_id': False if user._is_superuser() else user.id})

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env):
            raise AccessError(self.env._('Riwayat rekomendasi hanya dicatat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Riwayat rekomendasi tidak dapat diubah.'))
