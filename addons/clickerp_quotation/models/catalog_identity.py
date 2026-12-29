from odoo import models


class Catalog(models.Model):
    _inherit = 'pi.catalog'

    def _pdf_identity(self):
        """Brosur dan katalog memakai Format Penawaran, sehingga pelanggan melihat identitas yang sama. Bagian yang kosong tetap dari data perusahaan."""
        found, layout = super()._pdf_identity(), self.env['clickerp.quotation.layout']._for(self.company_id)
        if not layout:
            return found
        company = self.company_id.sudo()
        address = [line.strip() for line in (layout.footer_address or '').splitlines() if line.strip()]
        contacts = (layout.footer_phone or company.phone, layout.footer_email or company.email, layout.footer_website or company.website)
        return {**found, 'name': layout.footer_name or found['name'], 'tagline': layout.tagline or '', 'address': address or found['address'],
                'contacts': [text for text in contacts if text], 'logo': layout.logo.content if layout.logo else found['logo']}
