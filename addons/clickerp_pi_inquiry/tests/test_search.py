from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestProductSearch(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        make = cls.env['product.template'].create
        cls.dash = make({'name': 'ZQ-7825G', 'pi_brand': 'Lutrofix', 'description_sale': 'Moisture Meter for Grain', 'sale_ok': True})
        cls.longer = make({'name': 'ZQ7825GP', 'pi_brand': 'Lutrofix', 'description_sale': 'Moisture Meter Pro'})
        cls.coded = make({'name': 'Alat Uji Serbuk', 'default_code': 'ZX 99.10/B'})
        cls.scale = make({'name': 'WQ-500', 'pi_brand': 'Ohaufix', 'description_sale': 'Analytical Balance 500 g'})
        cls.plain = make({'name': 'Kertas Uji Lakmus Zeta'})

    def find(self, text, model='product.template', domain=None):
        Model = self.env[model].with_user(self.sales)
        found = Model.browse([number for number, _name in Model.name_search(text, domain)])
        return found.product_tmpl_id if model == 'product.product' else found

    def test_punctuation_and_case_do_not_matter(self):
        for text in ('ZQ7825G', 'zq-7825g', 'ZQ 7825G', 'zq 7825 g', 'Zq.7825.G', 'ZQ_7825-G'):
            for model in ('product.template', 'product.product'):
                found = self.find(text, model)
                self.assertEqual(found[:1], self.dash, f'{text}: yang persis paling atas')
                self.assertIn(self.longer, found, text)
        for text in ('zx9910b', 'ZX 99.10/B', 'zx-99-10-b'):
            self.assertEqual(self.find(text)[:1], self.coded, text)

    def test_the_series_itself_comes_before_what_mentions_it(self):
        part = self.env['product.template'].create({'name': 'Kepala Ukur', 'description_sale': 'Untuk ZQ7825G', 'pi_brand': 'Lutrofix'})
        for text in ('zq7825g', 'zq 7825g lutrofix'):
            found = self.find(text)
            self.assertEqual(found[0], self.dash, text)
            self.assertIn(part, found)

    def test_brand_kind_and_any_order(self):
        self.assertEqual(self.find('moisture lutrofix'), self.dash | self.longer)
        self.assertEqual(self.find('grain zq7825'), self.dash)
        self.assertNotIn(self.scale, self.find('moisture ohaufix'), 'semua katanya harus cocok')

    def test_other_names_for_the_same_thing(self):
        self.env['clickerp.search.synonym'].search([]).unlink()
        self.assertFalse(self.find('timbangan ohaufix'))
        group = self.env['clickerp.search.synonym'].create({'name': 'timbangan, neraca, analytical balance'})
        for text in ('timbangan ohaufix', 'neraca ohaufix', 'ohaufix analytical balance'):
            self.assertEqual(self.find(text), self.scale, text)
        group.active = False
        self.assertFalse(self.find('timbangan ohaufix'))
        with self.assertRaises(ValidationError):
            self.env['clickerp.search.synonym'].create({'name': 'timbangan'})
        with self.assertRaises(AccessError):
            self.env['clickerp.search.synonym'].with_user(self.sales).create({'name': 'satu, dua'})

    def test_a_typo_is_forgiven_only_when_nothing_matches(self):
        self.assertEqual(self.find('moistur lutrofx')[:2], self.dash | self.longer)
        self.assertNotIn(self.plain, self.find('moisture lutrofix'))
        self.assertFalse(self.find('qqqqwwww'))

    def test_the_restrictions_of_the_list_still_apply(self):
        self.dash.sale_ok = False
        self.assertNotIn(self.dash, self.find('zq7825g', domain=[('sale_ok', '=', True)]))
        self.dash.active = False
        self.assertNotIn(self.dash, self.find('zq7825g'))

    def test_search_box_and_documents(self):
        Template = self.env['product.template'].with_user(self.sales)
        self.assertEqual(Template.search([('find_text', 'ilike', 'zq 7825g')]), self.dash | self.longer)
        self.assertIn(self.dash, Template.search([('find_text', 'ilike', 'moistur lutrofx')]), 'salah ketik di kotak pencarian')
        variant = self.env['product.product'].with_user(self.sales).search([('product_tmpl_id.find_text', 'ilike', 'zq7825g')])
        self.assertIn(self.dash.product_variant_id, variant)
        order = self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {'product_id': self.dash.product_variant_id.id})]})
        self.assertIn(order, self.env['sale.order'].search([('order_line.product_id', 'ilike', 'zq7825g')]), 'dokumennya ketemu lewat barangnya')

    def test_the_key_follows_the_product(self):
        self.plain.name = 'RT-1000X'
        self.assertEqual(self.find('rt1000x'), self.plain)
        self.assertFalse(self.find('lakmus zeta'))
