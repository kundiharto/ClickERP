from odoo import api, models


class MoneySummary(models.AbstractModel):
    _inherit = 'clickerp.money.summary'

    @api.model
    def _sees_patterns(self):
        """Pimpinan membaca seluruh bisnis tetapi tidak mengerjakan pengajuannya, jadi polanya memang untuk mereka."""
        return super()._sees_patterns() or self.env.user.has_group('clickerp_roles.group_business_view')
