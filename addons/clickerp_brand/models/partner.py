from odoo import api, models
from odoo.tools import email_normalize


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _clickerp_find_or_create(self, email, name=None, **vals):
        """Satu-satunya cara modul ClickERP mencari/membuat kontak dari email (hindari kontak ganda).
        Pencocokan memakai email ternormalisasi (tanpa beda huruf/nama tampilan). Mengembalikan res.partner (sudo)."""
        normalized = email_normalize(email or '')
        Partner = self.sudo()
        if normalized:
            partner = Partner.search([('email_normalized', '=', normalized)], limit=1)
            if partner:
                return partner
        if not (name or normalized):
            return Partner.browse()
        return Partner.create(dict(vals, name=(name or normalized or '')[:120], email=email or False))
