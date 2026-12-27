from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_barcode')
class TestBarcodeImage(TransactionCase):
    """Label, surat jalan, dan daftar pengambilan memuat gambar barcode. Pustakanya dipasang di Dockerfile."""

    def test_barcode_and_qr_can_be_drawn(self):
        for kind in ('Code128', 'QR'):
            self.assertTrue(self.env['ir.actions.report'].barcode(kind, 'WH/OUT/00001').startswith(b'\x89PNG'), kind)
