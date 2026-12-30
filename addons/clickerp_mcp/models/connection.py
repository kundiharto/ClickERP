"""Koneksi = satu pengguna + satu aplikasi AI + cakupan + masa berlaku. Semua penulisan lewat metode di sini; pengguna tidak punya hak tulis langsung."""
import logging
import time
from datetime import timedelta

from psycopg2.errors import SerializationFailure

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error, guide_note

from .scope import AREA_FIELDS, SCOPE_FIELDS

_logger = logging.getLogger(__name__)

GROUP_USER = 'clickerp_mcp.group_mcp_user'
DEFAULT_DAYS = 90
MAX_DAYS = 365
DEFAULT_PER_MINUTE = 60
DEFAULT_PER_DAY = 2000
MAX_REJECTS = 20
MAX_CONNECTIONS = 10


class McpUsage(models.Model):
    """Penghitung pemakaian. Tabel tersendiri karena ditulis di transaksi pendek sendiri: bila menempel pada koneksi,
    permintaan yang juga mengubah koneksinya akan bentrok dengan dirinya sendiri."""
    _name = 'clickerp.mcp.usage'
    _description = 'Penghitung Sambungan AI'

    minute_start = fields.Datetime()
    minute_count = fields.Integer()
    day_start = fields.Date()
    day_count = fields.Integer()
    reject_count = fields.Integer()
    last_used_at = fields.Datetime()
    last_ip = fields.Char()


class McpConnection(models.Model):
    _name = 'clickerp.mcp.connection'
    _inherit = ['clickerp.mcp.scope', 'mail.thread']
    _description = 'Aplikasi AI Tersambung'
    _order = 'state, id desc'

    name = fields.Char('Nama Aplikasi', required=True, tracking=True)
    user_id = fields.Many2one('res.users', 'Pemilik', required=True, readonly=True, index=True, ondelete='cascade',
                              help='Aplikasi AI bekerja dengan hak akses orang ini, tidak lebih.')
    method = fields.Selection([('key', 'Kunci sambungan'), ('oauth', 'Masuk lewat peramban')], 'Cara Tersambung', default='key', required=True, readonly=True)
    client_id = fields.Many2one('clickerp.mcp.client', 'Aplikasi Terdaftar', readonly=True, ondelete='restrict', index='btree_not_null')
    state = fields.Selection([('active', 'Aktif'), ('paused', 'Dijeda'), ('revoked', 'Dicabut')], 'Status', default='active', required=True,
                             readonly=True, index=True, tracking=True)
    expires_at = fields.Datetime('Berlaku Sampai', required=True, readonly=True,
                                 help='Setelah tanggal ini aplikasi harus disambungkan ulang.')
    expired = fields.Boolean('Kedaluwarsa', compute='_compute_expired')
    scope_label = fields.Char('Cakupan', compute='_compute_scope_label')
    is_mine = fields.Boolean(compute='_compute_is_mine')
    usage_id = fields.Many2one('clickerp.mcp.usage', readonly=True, ondelete='set null', groups='base.group_system')
    last_used_at = fields.Datetime('Terakhir Dipakai', related='usage_id.last_used_at')
    last_ip = fields.Char('Alamat IP Terakhir', related='usage_id.last_ip')
    pause_reason = fields.Char('Alasan Dijeda', readonly=True)
    conversation_id = fields.Many2one('clickerp.ai.conversation', 'Percakapan', readonly=True, ondelete='set null', groups='base.group_system')
    token_ids = fields.One2many('clickerp.mcp.token', 'connection_id', groups='base.group_system')
    pending_count = fields.Integer('Usulan Menunggu', compute='_compute_pending_count')

    @api.depends('expires_at')
    def _compute_expired(self):
        now = fields.Datetime.now()
        for rec in self:
            rec.expired = bool(rec.expires_at and rec.expires_at <= now)

    @api.depends(*SCOPE_FIELDS)
    def _compute_scope_label(self):
        for rec in self:
            rec.scope_label = rec._scope_label()

    @api.depends_context('uid')
    def _compute_is_mine(self):
        for rec in self:
            rec.is_mine = rec.user_id == self.env.user

    def _compute_pending_count(self):
        counts = dict(self.env['clickerp.ai.action']._read_group(
            [('connection_id', 'in', self.ids), ('state', '=', 'pending')], ['connection_id'], ['__count']))
        for rec in self:
            rec.pending_count = counts.get(rec, 0)

    # ------------------------------------------------------------------ pengaturan
    @api.model
    def _param(self, name):
        return 'clickerp_mcp.%s' % name

    @api.model
    def _is_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_bool(self._param('enabled'))

    @api.model
    def _base_url(self):
        """Alamat resmi server. Tidak pernah diambil dari permintaan yang masuk (header bisa dipalsukan)."""
        icp = self.env['ir.config_parameter'].sudo()
        return (icp.get_str(self._param('public_url')) or icp.get_str('web.base.url')).strip().rstrip('/')

    @api.model
    def _endpoint(self):
        return self._base_url() + '/mcp'

    @api.model
    def _limits(self):
        icp = self.env['ir.config_parameter'].sudo()
        return (max(1, icp.get_int(self._param('per_minute')) or DEFAULT_PER_MINUTE),
                max(1, icp.get_int(self._param('per_day')) or DEFAULT_PER_DAY))

    # ------------------------------------------------------------------ membuat
    @api.model
    def _check_may_connect(self, user):
        if not self._is_enabled():
            raise guide_error(self.env, 'Sambungan aplikasi AI belum dinyalakan. Nyalakan di AI ▸ Pengaturan Sambungan.',
                              'clickerp_mcp.action_mcp_settings', 'Buka Pengaturan Sambungan', operation='create')
        if not user.active or user.share or not user.has_group(GROUP_USER):
            raise guide_error(self.env, 'Anda belum mendapat izin menyambungkan aplikasi AI. Izinnya adalah grup “Pengguna Sambungan AI” di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.',
                              'base.action_res_users', 'Buka Pengguna & Peran', kind=AccessError)

    @api.model
    def _open_connection(self, user, name, scope, method='key', client=None, days=DEFAULT_DAYS):
        """Satu-satunya jalan membuat koneksi. `scope` = kamus kolom cakupan."""
        self._check_may_connect(user)
        scope = {f: bool(scope.get(f)) for f in SCOPE_FIELDS}
        if not any(scope[f] for f in AREA_FIELDS) and not scope['free_search']:
            raise UserError('Pilih minimal satu bidang data yang boleh dibaca aplikasi AI.')
        if self.sudo().search_count([('user_id', '=', user.id), ('state', '!=', 'revoked'), ('expires_at', '>', fields.Datetime.now())]) >= MAX_CONNECTIONS:
            raise UserError(f'Anda sudah punya {MAX_CONNECTIONS} aplikasi tersambung. Cabut yang tidak dipakai lebih dulu.')
        days = min(max(int(days or DEFAULT_DAYS), 1), MAX_DAYS)
        connection = self.sudo().with_context(mail_create_nolog=True, mail_create_nosubscribe=True).create({
            **scope, 'name': (name or '').strip()[:80] or 'Aplikasi AI', 'user_id': user.id, 'method': method,
            'client_id': client.id if client else False, 'usage_id': self.env['clickerp.mcp.usage'].sudo().create({}).id, 'expires_at': fields.Datetime.now() + timedelta(days=days)})
        connection._notify_owner('Aplikasi AI baru tersambung ke akun Anda',
                                 guide_note(connection.env, f'“{connection.name}” sekarang dapat membaca data ClickERP dengan hak akses Anda ({connection.scope_label}). '
                                            'Bukan Anda? Klik “Cabut Akses” di AI ▸ Aplikasi Tersambung.', 'clickerp_mcp.action_connection', 'Buka Aplikasi Tersambung', connection.user_id))
        return connection

    def _notify_owner(self, subject, body):
        for rec in self.with_user(SUPERUSER_ID):
            rec.message_notify(partner_ids=rec.user_id.partner_id.ids, subject=subject, body=body)

    # ------------------------------------------------------------------ tombol
    def _check_manage(self):
        for rec in self:
            if rec.user_id != self.env.user and not self.env.user.has_group('base.group_system'):
                raise AccessError('Hanya pemilik koneksi atau Administrator yang dapat melakukan ini.')

    def action_revoke(self):
        """Cabut akses: berlaku pada permintaan berikutnya. Kunci dihapus dan usulan yang belum diputuskan ditutup."""
        self._check_manage()
        for rec in self.sudo().filtered(lambda c: c.state != 'revoked'):
            rec._revoke('Akses dicabut oleh %s.' % self.env.user.name)
        return True

    def _revoke(self, reason):
        for rec in self.sudo():
            rec.token_ids.unlink()
            rec.write({'state': 'revoked', 'pause_reason': reason})
            rec.env['clickerp.ai.action'].search([('connection_id', '=', rec.id), ('state', '=', 'pending')])._finish(
                'rejected', 'Akses aplikasi AI yang mengusulkan sudah dicabut.')

    def action_pause(self):
        self._check_manage()
        self.sudo().filtered(lambda c: c.state == 'active').write({'state': 'paused', 'pause_reason': 'Dijeda oleh %s.' % self.env.user.name})
        return True

    def action_resume(self):
        self._check_manage()
        paused = self.sudo().filtered(lambda c: c.state == 'paused')
        paused.usage_id.reject_count = 0
        paused.write({'state': 'active', 'pause_reason': False})
        return True

    def action_view_log(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Riwayat %s' % self.name, 'res_model': 'clickerp.ai.log', 'view_mode': 'list',
                'domain': [('connection_id', '=', self.id)]}

    def action_view_proposals(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Usulan dari %s' % self.name, 'res_model': 'clickerp.ai.action', 'view_mode': 'list,form',
                'domain': [('connection_id', '=', self.id)]}

    # ------------------------------------------------------------------ pemakaian
    def _blocked_reason(self):
        """Alasan koneksi tidak boleh dipakai sekarang; '' bila boleh. Diperiksa pada SETIAP permintaan."""
        self.ensure_one()
        user = self.user_id
        if self.state != 'active':
            return 'Koneksi ini dijeda atau dicabut. Buka AI ▸ Aplikasi Tersambung di ClickERP.'
        if self.expired:
            return 'Masa berlaku koneksi habis. Sambungkan ulang di ClickERP.'
        if not user.active or user.share or not user.has_group(GROUP_USER):
            return 'Pemilik koneksi tidak lagi berhak memakai sambungan AI.'
        return ''

    def _touch(self, cr, ip):
        """Catat pemakaian dan hitung batas laju secara atomik. → '' bila boleh, 'minute'/'day' bila melewati batas."""
        self.ensure_one()
        per_minute, per_day = self._limits()
        cr.execute("""
            UPDATE clickerp_mcp_usage SET
                minute_count = CASE WHEN minute_start > (now() AT TIME ZONE 'UTC') - interval '1 minute' THEN COALESCE(minute_count, 0) + 1 ELSE 1 END,
                minute_start = CASE WHEN minute_start > (now() AT TIME ZONE 'UTC') - interval '1 minute' THEN minute_start ELSE now() AT TIME ZONE 'UTC' END,
                day_count = CASE WHEN day_start = (now() AT TIME ZONE 'UTC')::date THEN COALESCE(day_count, 0) + 1 ELSE 1 END,
                day_start = (now() AT TIME ZONE 'UTC')::date,
                last_used_at = date_trunc('second', now() AT TIME ZONE 'UTC'),
                last_ip = %s
            WHERE id = %s RETURNING minute_count, day_count""", (ip or None, self.usage_id.id))
        row = cr.fetchone()
        if not row or row[1] > per_day:
            return 'day'
        return 'minute' if row[0] > per_minute else ''

    def _count_reject(self, cr, rejected):
        """Penolakan beruntun. → True bila koneksi baru saja melewati batas dan harus dijeda."""
        self.ensure_one()
        cr.execute("UPDATE clickerp_mcp_usage SET reject_count = CASE WHEN %s THEN COALESCE(reject_count, 0) + 1 ELSE 0 END "
                   "WHERE id = %s AND (%s OR COALESCE(reject_count, 0) > 0) RETURNING reject_count", (rejected, self.usage_id.id, rejected))
        row = cr.fetchone()
        return bool(row and row[0] >= MAX_REJECTS)

    def _in_own_transaction(self, fn):
        """Jalankan penghitung di transaksi pendek sendiri: tetap tersimpan walau permintaannya gagal, dan permintaan serentak tidak saling menunggu lama."""
        for attempt in range(5):
            try:
                with self.env.registry.cursor() as cr:
                    return fn(cr)
            except SerializationFailure:
                time.sleep(0.02 * (attempt + 1))
        _logger.warning('Penghitung koneksi MCP %s bentrok berulang; permintaan ditolak', self.id)
        return 'minute'

    def _pause_after_rejects(self):
        self.sudo().write({'state': 'paused', 'pause_reason': f'{MAX_REJECTS} permintaan berturut-turut ditolak. Periksa Riwayat sebelum melanjutkan.'})
        self._notify_owner('Aplikasi AI dijeda', f'“{self.name}” dijeda karena {MAX_REJECTS} permintaan berturut-turut ditolak. Periksa Riwayat-nya.')

    def _get_conversation(self):
        """Percakapan penampung usulan dan log koneksi ini (tidak pernah tampil di jendela chat)."""
        self.ensure_one()
        me = self.sudo()
        if not me.conversation_id:
            me.conversation_id = me.env['clickerp.ai.conversation'].create(
                {'name': 'Aplikasi AI: %s' % me.name, 'user_id': me.user_id.id, 'external': True, 'connection_id': me.id})
        return me.conversation_id.with_env(self.env)

    # ------------------------------------------------------------------ pembersihan
    @api.model
    def _cron_cleanup(self):
        now = fields.Datetime.now()
        self.env['clickerp.mcp.token'].sudo().search([('expires_at', '<', now - timedelta(days=1))]).unlink()
        self.env['clickerp.mcp.code'].sudo().search([('expires_at', '<', now - timedelta(days=1))]).unlink()
        self.env['clickerp.ai.action'].sudo()._expire_external()
        # Hanya log dari pintu ini yang dibersihkan; log chat ClickERP tidak disentuh.
        self.env['clickerp.ai.log'].sudo().search([('connection_id', '!=', False), ('create_date', '<', now - timedelta(days=365))], limit=20000).unlink()
