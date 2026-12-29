import io

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfReader

from .test_quotation import png


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestCatalogIdentity(TransactionCase):

    def test_brochure_uses_the_quotation_layout(self):
        """Brosur dan surat penawaran memakai identitas yang sama."""
        company = self.env['res.company'].create({'name': 'PT Contoh Alat', 'phone': '021-111', 'street': 'Jl. Perusahaan 9', 'email': 'halo@contoh.example', 'primary_color': '#aa3300'})
        product = self.env['product.template'].create({'name': 'Alat Contoh', 'type': 'consu', 'pi_state': 'approved'})
        catalog = self.env['pi.catalog'].with_company(company).create({'title': 'Brosur', 'company_id': company.id, 'product_ids': [(6, 0, product.ids)]})
        plain = catalog._pdf_identity()
        self.assertEqual((plain['name'], plain['color'], plain['address'][0]), ('PT Contoh Alat', '#aa3300', 'Jl. Perusahaan 9'))
        self.assertIn('021-111', ' '.join(plain['contacts']))
        layout = self.env['clickerp.quotation.layout'].create({'company_id': company.id, 'tagline': 'Slogan Uji', 'footer_name': 'PT Kaki Uji', 'footer_address': 'Jl. Kaki 1\nKota Uji', 'footer_phone': '021-999'})
        found = catalog._pdf_identity()
        self.assertEqual((found['name'], found['tagline'], found['address']), ('PT Kaki Uji', 'Slogan Uji', ['Jl. Kaki 1', 'Kota Uji']))
        self.assertIn('021-999', ' '.join(found['contacts']))
        self.assertIn('halo@contoh.example', ' '.join(found['contacts']), 'yang kosong tetap memakai data perusahaan')
        layout.logo = png('red')
        self.assertEqual(catalog._pdf_identity()['logo'], layout.logo.content)
        catalog.action_compile()
        text = PdfReader(io.BytesIO(catalog._render_pdf())).pages[0].extract_text()
        for expected in ('PT Kaki Uji', 'Jl. Kaki 1', '021-999'):
            self.assertIn(expected, text)
