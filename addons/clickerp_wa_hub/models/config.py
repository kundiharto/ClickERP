"""Pengaturan koneksi. Rahasia hanya dibaca dari environment server: tidak masuk database, cadangan, maupun layar."""
import os
from urllib.parse import urlsplit

from odoo import api, models

from ..lib import guard

# Alamat menurut kontrak OmniCRM (docs/clickerp_integration_contract.md di repo OmniCRM). Bisa diganti lewat environment.
PATHS = {
    'messages': ('OMNICRM_PATH_MESSAGES', '/api/v1/messages'),
    'status': ('OMNICRM_PATH_STATUS', '/api/v1/messages/status'),
    'lookup': ('OMNICRM_PATH_LOOKUP', '/api/v1/contacts/lookup'),
    'inboxes': ('OMNICRM_PATH_INBOXES', '/api/v1/inboxes'),
    'users': ('OMNICRM_PATH_USERS', '/api/v1/users'),
}


class WaConfig(models.AbstractModel):
    _name = 'clickerp.wa.config'
    _description = 'Pengaturan Koneksi WhatsApp'

    @api.model
    def _env(self, name, default=''):
        return (os.environ.get(name) or default).strip()

    @api.model
    def _path(self, code):
        name, default = PATHS[code]
        return self._env(name, default)

    @api.model
    def _base_url(self):
        return self._env('OMNICRM_BASE_URL').rstrip('/')

    @api.model
    def _private_hosts(self):
        return [h for h in self._env('OMNICRM_ALLOW_PRIVATE_HOSTS').split(',') if h.strip()]

    @api.model
    def _public_url(self):
        """Alamat publik ClickERP (K9). Kosong bila belum diatur; tidak pernah menebak dari alamat permintaan."""
        url = (self._env('PUBLIC_BASE_URL') or self._env('CLICKERP_PUBLIC_URL')).rstrip('/')
        parts = urlsplit(url)
        if not parts.hostname or (parts.scheme != 'https' and parts.hostname not in ('localhost', '127.0.0.1')):
            return ''
        return url

    @api.model
    def _problems(self):
        """Alasan OmniCRM belum bisa dihubungi, dalam bahasa pengguna. Kosong = siap."""
        out = []
        if not self._base_url():
            out.append(self.env._('Alamat OmniCRM belum diatur (OMNICRM_BASE_URL).'))
        else:
            reason = guard.check_base_url(self._base_url(), self._private_hosts(), resolve=False)
            if reason:
                out.append(self.env._('Alamat OmniCRM ditolak: %s', reason))
        for name, label in (('OMNICRM_API_KEY', 'Kunci API'), ('OMNICRM_CLIENT_ID', 'Client ID'), ('OMNICRM_ASSERTION_SECRET', 'Rahasia tanda tangan identitas')):
            if not self._env(name):
                out.append(self.env._('%(label)s belum diatur (%(name)s).', label=label, name=name))
        return out

    @api.model
    def _safe_thread_url(self, url):
        """Tautan percakapan hanya diterima bila mengarah ke OmniCRM yang diatur."""
        allowed = {urlsplit(self._base_url()).hostname, urlsplit(self._env('OMNICRM_APP_URL')).hostname} - {None}
        parts = urlsplit(url or '')
        return url if parts.scheme in ('http', 'https') and parts.hostname in allowed else False
