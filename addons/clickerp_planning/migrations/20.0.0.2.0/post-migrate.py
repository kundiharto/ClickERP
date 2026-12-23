import re

from odoo import SUPERUSER_ID, api

OLD = re.compile(r'<t t-out="slot\.start_datetime"\s*(?:/>|></t>)\s*–\s*<t t-out="slot\.end_datetime"\s*(?:/>|></t>)')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    template = env.ref('clickerp_planning.mail_template_schedule', raise_if_not_found=False)
    if template:
        template._clickerp_replace_in_body(OLD, '<t t-out="slot.get_time_text()"></t>')
    env['clickerp.planning.slot'].search([])._compute_allocated_hours()
