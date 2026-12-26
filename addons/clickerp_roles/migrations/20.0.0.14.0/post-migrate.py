"""Peran "Staf Pembelian & Gudang" dipecah dua. Pemegangnya diberi keduanya supaya pekerjaannya tidak terputus; Admin tinggal melepas yang tidak perlu.
Ringkasan Insights lama milik yang bukan penerimanya juga dikosongkan."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    supply, warehouse = env.ref('clickerp_roles.role_supply'), env.ref('clickerp_roles.role_warehouse')
    holders = env['res.users'].with_context(active_test=False).search([('group_ids', 'in', supply.ids)])
    holders.write({'group_ids': [(4, warehouse.id)]})
    env['clickerp.insight']._withhold_history()
