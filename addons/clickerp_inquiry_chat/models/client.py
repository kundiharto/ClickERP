from urllib.parse import quote

from odoo import api, models

from odoo.addons.clickerp_wa_hub.models.config import PATHS

PATHS['conversations'] = ('OMNICRM_PATH_CONVERSATIONS', '/api/v1/conversations')
LIMIT = 50


class WaClient(models.AbstractModel):
    _inherit = 'clickerp.wa.client'

    # Semua bacaan memakai bukti pengguna: OmniCRM sendiri yang menyaring percakapan yang boleh ia lihat.
    @api.model
    def _conversations(self, mapping):
        rows = self._request('GET', self.env['clickerp.wa.config']._path('conversations'), mapping=mapping, params={'limit': LIMIT, 'page': 1}).get('data')
        return [r for r in rows or [] if isinstance(r, dict) and r.get('id')]

    @api.model
    def _conversation(self, mapping, conversation_id):
        return self._request('GET', f"{self.env['clickerp.wa.config']._path('conversations')}/{quote(conversation_id, safe='')}", mapping=mapping).get('data') or {}

    @api.model
    def _conversation_messages(self, mapping, conversation_id):
        """Pesan terbaru, urut dari yang lama. Catatan internal staf tidak ikut."""
        path = f"{self.env['clickerp.wa.config']._path('conversations')}/{quote(conversation_id, safe='')}/messages"
        rows = self._request('GET', path, mapping=mapping, params={'limit': LIMIT, 'page': 1}).get('data')
        return [r for r in rows or [] if isinstance(r, dict) and r.get('id')][::-1]
