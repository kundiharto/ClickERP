import io

from odoo.tests import TransactionCase, tagged
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes
from odoo.tools.pdf import PdfFileReader, PdfFileWriter

from ..models import company as brand


@tagged('post_install', '-at_install')
class TestReportBrand(TransactionCase):
    """Dokumen cetak yang dibaca pelanggan tidak menyebut Odoo dan memakai logo yang utuh."""

    def test_pdf_metadata(self):
        writer, out = PdfFileWriter(), io.BytesIO()
        writer.add_blank_page(100, 100)
        writer.write(out)
        info = PdfFileReader(out).metadata
        self.assertEqual((info['/Creator'], info['/Producer']), ('ClickERP', 'ClickERP'))

    def test_report_title(self):
        report = self.env.ref('base.report_ir_model_overview')
        html = self.env['ir.actions.report']._render_qweb_html(report.report_name, self.env.ref('base.model_res_partner').ids)[0].decode()
        self.assertIn('<title>Dokumen</title>', html)
        self.assertNotIn('Odoo Report', html)

    def test_only_cropped_default_logo_is_replaced(self):
        with file_open('clickerp_brand/static/img/logo_perusahaan.png', 'rb') as handle:
            new = handle.read()
        with file_open('base/static/img/logo_white.png', 'rb') as handle:
            own_logo = handle.read()
        own, cropped = self.env['res.company'].create([{'name': 'Punya Logo'}, {'name': 'Logo Lama'}])
        with file_open('base/static/img/demo_logo_report.png', 'rb') as handle:
            cropped.logo = BinaryBytes(handle.read(), filename='logo.png')
        own.logo = BinaryBytes(own_logo, filename='logo.png')
        attachment = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'res.partner'), ('res_field', '=', 'image_1920'), ('res_id', '=', cropped.partner_id.id)])
        self.patch(brand, 'CROPPED_LOGO', attachment.checksum)
        self.env['res.company']._clickerp_replace_cropped_logo()
        self.assertEqual(cropped.logo.content, new)
        self.assertEqual(own.logo.content, own_logo)
