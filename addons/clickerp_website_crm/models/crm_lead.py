from odoo import fields, models


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    web_form_path = fields.Char('Halaman Formulir', readonly=True, copy=False, index='btree_not_null', help='Halaman situs tempat permintaan ini dikirim. Kosong untuk permintaan lama atau yang bukan dari formulir situs.')
    web_form_website_id = fields.Many2one('website', 'Situs Formulir', readonly=True, copy=False, ondelete='set null')

    def website_form_input_filter(self, request, values):
        """Permintaan dari situs selalu punya penanggung jawab, supaya tidak menunggu ditemukan orang."""
        website = self.env.website
        if not values.get('team_id') and not website.crm_default_team_id:
            values['team_id'] = website._contact_form_team().id
        values = super().website_form_input_filter(request, values)
        if not values.get('user_id'):
            values['user_id'] = website._contact_form_person(self.env['crm.team'].browse(values.get('team_id') or [])).id
        # Halaman pengirimnya dari peramban, bukan dari isian formulir, supaya tidak bisa dititipi.
        values.update(web_form_path=website._sender_path(request), web_form_website_id=website.id)
        return values

    def _merge_get_fields(self):
        return [*super()._merge_get_fields(), 'web_form_path', 'web_form_website_id']
