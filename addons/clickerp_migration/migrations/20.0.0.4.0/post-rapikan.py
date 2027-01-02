from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Migrasi yang sedang berjalan ikut dibetulkan, tanpa mengulang pengambilannya."""
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'id_ID'})
    for mine in env['clickerp.migration'].search([('state', '=', 'running')]):
        mine._repair_loaded()
