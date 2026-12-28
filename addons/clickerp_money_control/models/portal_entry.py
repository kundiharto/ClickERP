from odoo import models


class PortalEntry(models.Model):
    _inherit = 'portal.entry'

    def _filter_visible_portal_cards(self):
        """Kartunya hanya tampil bagi yang diundang, selama portalnya terbuka."""
        cards, mine = super()._filter_visible_portal_cards(), self.env.ref('clickerp_money_control.portal_entry_refund', raise_if_not_found=False)
        return cards - mine if mine and not self.env['clickerp.refund.contact']._for_user(self.env.user) else cards
