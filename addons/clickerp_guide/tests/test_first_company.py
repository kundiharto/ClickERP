from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestFirstCompany(TransactionCase):

    def test_a_company_in_use_is_never_changed(self):
        """Penyiapannya hanya untuk database baru. Begitu akuntansi terpasang, negara dan mata uangnya milik perusahaan itu."""
        companies = self.env['res.company'].search([])
        before = [(company.country_id, company.currency_id) for company in companies]
        companies._start_in_indonesia()
        self.assertEqual([(company.country_id, company.currency_id) for company in companies], before)
