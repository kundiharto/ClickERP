"""Tindakan ▸ Minta Persetujuan memproses semua baris yang dipilih. Datanya noupdate, jadi yang belum diubah pengguna diperbarui di sini."""
from odoo import SUPERUSER_ID, api

OLD = 'action = records[:1].action_request_approval()'
NEW = 'action = records.action_request_approval_selected()'


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for name in ('po', 'batch', 'run', 'eco'):
        action = env.ref(f'clickerp_roles.action_server_request_approval_{name}', raise_if_not_found=False)
        if action and (action.code or '').strip() == OLD:
            action.code = NEW
