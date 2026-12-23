"""Pencarian data perusahaan ke layanan luar: mati sampai Administrator menyalakannya di Pengaturan."""
from odoo import api, fields, models

PARAMETER = 'clickerp_roles.partner_lookup_enabled'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_partner_lookup = fields.Boolean('Cari Data Perusahaan di Layanan Luar', config_parameter=PARAMETER)


class IapAutocompleteApi(models.AbstractModel):
    _inherit = 'iap.autocomplete.api'

    @api.model
    def _is_enabled(self):
        return self.env['ir.config_parameter'].sudo().get_bool(PARAMETER)

    @api.model
    def _request_partner_autocomplete(self, action, params, timeout=15):
        if not self._is_enabled():
            return False, self.env._('Pencarian data perusahaan di layanan luar dimatikan. Administrator dapat menyalakannya di Pengaturan ▸ Pengaturan Umum.')
        return super()._request_partner_autocomplete(action, params, timeout=timeout)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def autocomplete_by_vat(self, vat, query_country_id, timeout=15):
        # Bawaan inti: bila layanan pertama kosong, nomor pajak dikirim ke layanan VIES. Tutup juga jalur itu.
        if not self.env['iap.autocomplete.api']._is_enabled():
            return []
        return super().autocomplete_by_vat(vat, query_country_id, timeout=timeout)
