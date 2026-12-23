"""Pengayaan lead otomatis lewat layanan luar: mati sampai Administrator menyalakannya di Pengaturan.

Modul inti menganggap parameternya yang kosong sebagai "otomatis", dan menyimpan Pengaturan apa pun ikut menulis "auto". Nilai itu
bukan bukti persetujuan, jadi pilihan Administrator disimpan di parameter sendiri dan hanya parameter itu yang membuka pengiriman.
"""
from odoo import api, fields, models

PARAMETER = 'clickerp_roles.lead_enrichment_enabled'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_lead_enrichment = fields.Boolean('Lengkapi Data Lead Secara Otomatis', config_parameter=PARAMETER)

    def set_values(self):
        # Pilihan inti (parameter dan cron) mengikuti saklar ini.
        for settings in self:
            settings.lead_enrich_auto = 'auto' if settings.clickerp_lead_enrichment else 'manual'
        return super().set_values()


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    @api.model
    def _iap_enrich_leads_cron(self, *args, **kwargs):
        if not self.env['ir.config_parameter'].sudo().get_bool(PARAMETER):
            return None
        return super()._iap_enrich_leads_cron(*args, **kwargs)
