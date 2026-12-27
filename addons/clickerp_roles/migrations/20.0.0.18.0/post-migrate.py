from odoo import SUPERUSER_ID, api

FOLDERS = {
    'folder_hr': ['hr.group_hr_user'],
    'folder_finance': ['account.group_account_invoice', 'account.group_account_readonly'],
    'folder_legal': ['clickerp_roles.role_director'],
}


def migrate(cr, version):
    """Folder SDM, Keuangan, dan Legal dibatasi per peran, kecuali aksesnya sudah pernah diatur sendiri."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    for name, groups in FOLDERS.items():
        folder = env.ref(f'clickerp_documents.{name}', raise_if_not_found=False)
        if folder and folder.access_internal == 'view' and not folder.group_ids:
            folder.group_ids = env['res.groups'].union(*(env.ref(group) for group in groups))
