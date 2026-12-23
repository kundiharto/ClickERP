from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Lead buatan Inquiry dulu selalu berjenis lead, sehingga tidak tampil di Pipeline bila fitur Lead mati."""
    env = api.Environment(cr, SUPERUSER_ID, {'tracking_disable': True})
    if env.ref('crm.group_use_lead') in env.ref('base.group_user').all_implied_ids:
        return
    leads = env['pi.inquiry'].with_context(active_test=False).search([('lead_id.type', '=', 'lead')]).lead_id
    leads.write({'type': 'opportunity'})
