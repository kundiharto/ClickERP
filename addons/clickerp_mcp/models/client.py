"""Aplikasi yang boleh memakai jalur masuk lewat peramban. Semua aplikasi bersifat publik (tanpa rahasia) dan wajib PKCE."""
import re
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lib import cimd

LOOPBACK = {'127.0.0.1', '::1', 'localhost'}
REFRESH_HOURS = 24


def valid_redirect(uri, allow_scheme=False):
    """Alamat kembali: https, http ke komputer sendiri, atau (hanya aplikasi yang didaftarkan Administrator) skema aplikasi."""
    if not isinstance(uri, str) or not uri or len(uri) > 500 or any(c.isspace() or ord(c) < 33 for c in uri) or '#' in uri or '*' in uri or '\\' in uri:
        return False
    try:
        parts = urlsplit(uri)
        parts.port  # noqa: B018 — memicu ValueError bila port tidak sah
    except ValueError:
        return False
    if parts.username or parts.password:
        return False
    if parts.scheme == 'https':
        return bool(parts.hostname)
    if parts.scheme == 'http':
        return parts.hostname in LOOPBACK
    return bool(allow_scheme and re.fullmatch(r'[a-z][a-z0-9+.-]{2,40}', parts.scheme)
                and parts.scheme not in ('javascript', 'data', 'vbscript', 'file', 'blob', 'about', 'ftp', 'mailto', 'tel') and (parts.netloc or parts.path))


def same_redirect(registered, requested):
    """Harus persis sama; hanya port alamat komputer sendiri yang boleh berbeda (aplikasi desktop memilih port acak)."""
    if registered == requested:
        return True
    a, b = urlsplit(registered), urlsplit(requested)
    return (a.scheme == b.scheme == 'http' and a.hostname == b.hostname and a.hostname in LOOPBACK and a.path == b.path and a.query == b.query)


class McpClient(models.Model):
    _name = 'clickerp.mcp.client'
    _description = 'Aplikasi AI Terdaftar'
    _order = 'name, id'

    name = fields.Char('Nama Aplikasi', required=True)
    client_ref = fields.Char('ID Aplikasi', required=True, readonly=True, copy=False, default=lambda self: 'app_' + secrets.token_urlsafe(16),
                             help='Salin ke pengaturan aplikasi AI bila diminta “Client ID”. Bukan rahasia.')
    kind = fields.Selection([('manual', 'Didaftarkan Administrator'), ('document', 'Dokumen identitas'), ('dynamic', 'Mendaftar sendiri')],
                            'Asal', default='manual', required=True, readonly=True)
    redirect_uris = fields.Text('Alamat Kembali', required=True,
                                help='Satu alamat per baris, persis seperti di petunjuk aplikasi AI. Setelah menyetujui, pengguna dikirim ke alamat ini.')
    active = fields.Boolean('Aktif', default=True, help='Matikan untuk menolak aplikasi ini. Koneksi yang sudah ada dicabut dari daftar Aplikasi Tersambung.')
    checked_at = fields.Datetime(readonly=True)
    connection_ids = fields.One2many('clickerp.mcp.connection', 'client_id', 'Koneksi')
    connection_count = fields.Integer('Jumlah Koneksi', compute='_compute_connection_count')

    _client_ref_unique = models.Constraint('unique(client_ref)', 'ID aplikasi harus unik.')

    def _compute_connection_count(self):
        for rec in self:
            rec.connection_count = len(rec.connection_ids.filtered(lambda c: c.state != 'revoked'))

    def _redirects(self):
        self.ensure_one()
        return [u.strip() for u in (self.redirect_uris or '').splitlines() if u.strip()]

    @api.constrains('redirect_uris', 'kind')
    def _check_redirect_uris(self):
        for rec in self:
            bad = [u for u in rec._redirects() if not valid_redirect(u, allow_scheme=rec.kind == 'manual')]
            if bad or not rec._redirects():
                raise ValidationError('Alamat kembali harus diawali https:// (atau http://localhost untuk aplikasi di komputer sendiri), satu per baris. '
                                      'Periksa: %s' % (', '.join(bad) or 'belum diisi'))

    def _allows_redirect(self, uri):
        self.ensure_one()
        return bool(uri) and any(same_redirect(u, uri) for u in self._redirects())

    @api.model
    def _setting(self, name):
        return self.env['ir.config_parameter'].sudo().get_bool('clickerp_mcp.%s' % name)

    @api.model
    def _lookup(self, client_ref):
        """Aplikasi yang sudah dikenal dan aktif (tanpa membuka jaringan)."""
        return self.sudo().search([('client_ref', '=', client_ref or ''), ('active', '=', True)], limit=1)

    @api.model
    def _resolve(self, client_ref):
        """Aplikasi untuk layar izin; dokumen identitas diambil bila belum ada atau sudah lama. Melempar ValueError dengan pesan awam."""
        client = self.sudo().with_context(active_test=False).search([('client_ref', '=', client_ref or '')], limit=1)
        if client and not client.active:
            raise ValueError('Aplikasi ini diblokir oleh Administrator.')
        if client and client.kind != 'document':
            return client
        if not cimd.is_document_url(client_ref):
            raise ValueError('Aplikasi ini belum terdaftar. Minta Administrator mendaftarkannya di AI ▸ Aplikasi Terdaftar.')
        if not self._setting('allow_documents'):
            raise ValueError('Aplikasi ini belum terdaftar, dan pengenalan otomatis sedang dimatikan Administrator.')
        now = fields.Datetime.now()
        if client and client.checked_at and client.checked_at > now - timedelta(hours=REFRESH_HOURS):
            return client
        document = cimd.fetch_document(client_ref)
        if not all(valid_redirect(u) for u in document['redirect_uris']):
            raise ValueError('Alamat kembali aplikasi ini tidak sah.')
        vals = {'name': document['client_name'], 'redirect_uris': '\n'.join(document['redirect_uris']), 'checked_at': now}
        if client:
            client.write(vals)
            return client
        return self.sudo().create({**vals, 'client_ref': client_ref, 'kind': 'document'})

    def action_revoke_connections(self):
        self.ensure_one()
        return self.connection_ids.action_revoke()
