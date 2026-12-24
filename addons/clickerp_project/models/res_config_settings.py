from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    group_project_planning = fields.Boolean('Perencanaan Proyek', implied_group='clickerp_project.group_project_planning')
