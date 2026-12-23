import re

from odoo import SUPERUSER_ID, api

OLD = re.compile(r'<t t-out="object\.start"\s*(?:/>|></t>)\s*–\s*<t t-out="object\.stop"\s*(?:/>|></t>)\s*UTC')


def migrate(cr, version):
    template = api.Environment(cr, SUPERUSER_ID, {}).ref('clickerp_appointment.mail_template_booking', raise_if_not_found=False)
    if template:
        template._clickerp_replace_in_body(OLD, '<t t-out="object.get_time_text()"></t>')
