from odoo import models


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    def website_form_input_filter(self, request, values):
        """Permintaan dari situs selalu punya penanggung jawab, supaya tidak menunggu ditemukan orang."""
        website = self.env.website
        if not values.get('team_id') and not website.crm_default_team_id:
            values['team_id'] = website._contact_form_team().id
        values = super().website_form_input_filter(request, values)
        if not values.get('user_id'):
            values['user_id'] = website._contact_form_person(self.env['crm.team'].browse(values.get('team_id') or [])).id
        return values
