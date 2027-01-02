from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Migrasi yang sedang berjalan mengambil ongkir, asal barang, garansi, dan bukti penawaran pemasok yang dulu tertinggal."""
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'id_ID'})
    for mine in env['clickerp.migration'].search([('state', '=', 'running')]):
        mine._fetch_again('supplier')
        mine._plan()
        mine._wake()
