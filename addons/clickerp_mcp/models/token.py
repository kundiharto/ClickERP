"""Kunci dan token. Yang disimpan hanya sidik SHA-256; nilai aslinya ditampilkan sekali lalu hilang.
Nilainya acak 256 bit sehingga sidik cepat sudah aman (tidak bisa ditebak seperti kata sandi)."""
import hashlib
import secrets
from datetime import timedelta

from odoo import api, fields, models

from .scope import SCOPE_FIELDS

PREFIX = 'cmcp_'
ACCESS_SECONDS = 3600
CODE_SECONDS = 120


def digest(value):
    return hashlib.sha256((value or '').encode()).hexdigest()


class McpToken(models.Model):
    _name = 'clickerp.mcp.token'
    _description = 'Kunci Sambungan AI (sidik)'

    connection_id = fields.Many2one('clickerp.mcp.connection', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([('key', 'Kunci'), ('access', 'Akses'), ('refresh', 'Pembaruan')], required=True)
    fingerprint = fields.Char(required=True)
    expires_at = fields.Datetime(required=True)
    used = fields.Boolean()

    _fingerprint_unique = models.Constraint('unique(fingerprint)', 'Sidik kunci harus unik.')

    @api.model
    def _issue(self, connection, kind, expires_at=None):
        raw = PREFIX + secrets.token_urlsafe(32)
        self.sudo().create({'connection_id': connection.id, 'kind': kind, 'fingerprint': digest(raw),
                            'expires_at': min(expires_at or connection.expires_at, connection.expires_at)})
        return raw

    @api.model
    def _authenticate(self, raw):
        """→ koneksi (sudo) yang boleh dipakai sekarang, atau kosong."""
        empty = self.env['clickerp.mcp.connection'].sudo()
        if not raw or not raw.startswith(PREFIX) or len(raw) > 200:
            return empty
        token = self.sudo().search([('fingerprint', '=', digest(raw)), ('kind', 'in', ('key', 'access')), ('expires_at', '>', fields.Datetime.now())], limit=1)
        return token.connection_id if token and not token.connection_id._blocked_reason() else empty

    # ------------------------------------------------------------------ OAuth
    @api.model
    def _issue_pair(self, connection):
        access = self._issue(connection, 'access', fields.Datetime.now() + timedelta(seconds=ACCESS_SECONDS))
        return {'access_token': access, 'token_type': 'Bearer', 'expires_in': ACCESS_SECONDS, 'refresh_token': self._issue(connection, 'refresh'),
                'scope': 'mcp:read mcp:propose' if connection.allow_propose else 'mcp:read'}

    @api.model
    def _claim(self, table, row_id):
        """Tandai terpakai secara atomik: dua permintaan serentak dengan nilai yang sama hanya satu yang berhasil."""
        self.env.flush_all()
        self.env.cr.execute('UPDATE %s SET used = TRUE WHERE id = %%s AND used IS NOT TRUE RETURNING id' % table, (row_id,))  # nama tabel konstan
        won = bool(self.env.cr.fetchone())
        self.env.invalidate_all()
        return won

    @api.model
    def _refresh(self, raw, client):
        """Tukar token pembaruan. Token lama yang dipakai lagi berarti bocor: seluruh koneksi dicabut."""
        token = self.sudo().search([('fingerprint', '=', digest(raw)), ('kind', '=', 'refresh')], limit=1)
        connection = token.connection_id
        if not token or connection.client_id != client:
            return None
        if not token.used and (token.expires_at <= fields.Datetime.now() or connection._blocked_reason()):
            return None   # mis. sedang dijeda: tokennya jangan hangus, supaya “Lanjutkan” berfungsi
        if not self._claim('clickerp_mcp_token', token.id):
            connection._revoke('Token pembaruan lama dipakai ulang, tanda kuncinya bocor. Sambungkan ulang aplikasi ini.')
            connection._notify_owner('Akses aplikasi AI dicabut demi keamanan', f'“{connection.name}” memakai kunci lama yang seharusnya sudah tidak berlaku.')
            return None
        connection.token_ids.filtered(lambda t: t.kind == 'access').unlink()
        return self._issue_pair(connection)


class McpCode(models.Model):
    _name = 'clickerp.mcp.code'
    _inherit = 'clickerp.mcp.scope'
    _description = 'Kode Izin Sekali Pakai'

    fingerprint = fields.Char(required=True, index=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    client_id = fields.Many2one('clickerp.mcp.client', required=True, ondelete='cascade')
    connection_id = fields.Many2one('clickerp.mcp.connection', ondelete='cascade')
    redirect_uri = fields.Char(required=True)
    challenge = fields.Char(required=True)
    expires_at = fields.Datetime(required=True)
    used = fields.Boolean()

    @api.model
    def _issue(self, user, client, redirect_uri, challenge, scope):
        raw = secrets.token_urlsafe(32)
        self.sudo().create({**{f: bool(scope.get(f)) for f in SCOPE_FIELDS}, 'fingerprint': digest(raw), 'user_id': user.id, 'client_id': client.id,
                            'redirect_uri': redirect_uri, 'challenge': challenge, 'expires_at': fields.Datetime.now() + timedelta(seconds=CODE_SECONDS)})
        return raw
