from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {'tracking_disable': True, 'active_test': False})
    tickets = env['clickerp.helpdesk.ticket'].search([('closed', '=', False), ('delivered_on', '!=', False)])
    for company, group in tickets.grouped(lambda t: t.company_id or env.company).items():
        group = group.with_context(tz=company.tz or 'Asia/Jakarta')      # hari tiketnya menurut jam perusahaan, bukan UTC
        group._compute_warranty_start()
        group._compute_warranty()
