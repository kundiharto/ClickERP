from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_invoice_ai', 'zf2')
class TestVendorTaxId(TransactionCase):
    def test_old_and_new_npwp_find_the_same_vendor(self):
        vendor = self.env['res.partner'].with_context(no_vat_validation=True).create({'name': 'Vendor NPWP ZF', 'vat': '012345678901000'})
        found, _similar = self.env['account.move']._clickerp_find_partner({'vendor_tax_id': '00.123.456.7890.1000', 'vendor_name': 'Nama Lain'})
        self.assertEqual(found, vendor)
