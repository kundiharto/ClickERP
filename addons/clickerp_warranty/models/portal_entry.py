from odoo import models


class PortalEntry(models.Model):
    _inherit = 'portal.entry'

    def _filter_visible_portal_cards(self):
        """Kartu Alat Saya hanya tampil bagi pelanggan yang punya alat di perusahaan yang membuka portalnya."""
        entries = super()._filter_visible_portal_cards()
        mine = self.env.ref('clickerp_warranty.portal_entry_units', raise_if_not_found=False)
        if mine and mine in entries and not self.env['clickerp.customer.unit']._portal_units(self.env.user, limit=1):
            entries -= mine
        return entries
