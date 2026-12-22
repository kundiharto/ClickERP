from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'zf2')
class TestNikShownOnce(TransactionCase):
    def test_nik_appears_once_on_contact_form(self):
        arch = self.env['res.partner'].get_view(self.env.ref('base.view_partner_form').id, 'form')['arch']
        self.assertEqual(arch.count('name="clickerp_nik"'), 1)
