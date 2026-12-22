"""Tugas lintas departemen memakai orkestrator Studio Kreatif (templat tugas yang dapat diubah admin)."""
from odoo import fields, models

from odoo.addons.clickerp_pi_creative.models.tasks import GROUPS
from odoo.addons.clickerp_pi_core.models.util import internal

GROUPS['content_manager'] = 'clickerp_pi_content.group_pi_content_manager'


class TaskTemplate(models.Model):
    _inherit = 'pi.creative.task.template'

    assignee_mode = fields.Selection(selection_add=[('content_manager', 'Manajer Konten & Web')], ondelete={'content_manager': 'set default'})


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('content_approval', 'Persetujuan Konten')], ondelete={'content_approval': 'cascade'})
