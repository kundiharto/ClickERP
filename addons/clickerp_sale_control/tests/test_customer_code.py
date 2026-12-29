from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestCustomerCode(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'tracking_disable': True})
        Control = cls.env['clickerp.sale.control']
        cls.control = Control._for(cls.env.company) or Control.create({'company_id': cls.env.company.id})
        cls.control = cls.control.with_env(cls.env)
        cls.control.write({'code_mode': 'order', 'code_prefix': 'UJK-', 'code_digits': 4, 'code_next': 7})
        cls.seller = new_test_user(cls.env, 'kode_sales', 'base.group_user,sales_team.group_sale_salesman,base.group_partner_manager', email='kode_sales@example.com')

    def setUp(self):
        super().setUp()
        self.control.code_next = 7      # nomor urut database tidak ikut mundur di antara tes

    def partner(self, name, **vals):
        return self.env['res.partner'].create({'name': name, 'is_company': True, **vals})

    def quote(self, partner):
        return self.env['sale.order'].with_user(self.seller).create({'partner_id': partner.id})

    def test_01_first_quotation_gives_the_code(self):
        a, b = self.partner('PT Kode Satu'), self.partner('PT Kode Dua')
        self.assertFalse(a.ref, 'belum menjadi pelanggan')
        self.assertEqual(self.control.code_sample, 'UJK-0007')
        self.quote(a)
        self.quote(b)
        self.quote(a)
        self.assertEqual((a.ref, b.ref), ('UJK-0007', 'UJK-0008'))
        self.assertIn(a, self.env['res.partner'].browse([i for i, _n in self.env['res.partner'].name_search('UJK-0007')]))

    def test_02_people_share_their_company_code(self):
        company = self.partner('PT Kode Induk')
        person = self.env['res.partner'].create({'name': 'Budi Kode', 'parent_id': company.id})
        self.quote(person)
        self.assertEqual((company.ref, person.ref), ('UJK-0007', False))

    def test_03_existing_codes_stay_and_taken_numbers_are_skipped(self):
        old, taken = self.partner('PT Kode Lama', ref='LAMA-1'), self.partner('PT Kode Terpakai', ref='UJK-0007')
        self.quote(old)
        new = self.partner('PT Kode Baru')
        self.quote(new)
        self.assertEqual((old.ref, taken.ref, new.ref), ('LAMA-1', 'UJK-0007', 'UJK-0008'))
        with self.assertRaisesRegex(ValidationError, 'sudah dipakai'), self.cr.savepoint():
            new.ref = 'ujk-0007'

    def test_04_when_recorded_as_a_customer(self):
        self.control.code_mode = 'contact'
        Partner = self.env['res.partner'].with_context(res_partner_search_mode='customer')
        self.assertEqual(Partner.create({'name': 'PT Kode Menu', 'is_company': True}).ref, 'UJK-0007')
        self.assertFalse(self.partner('PT Bukan Pelanggan').ref)

    def test_05_off_by_default(self):
        self.control.code_mode = 'off'
        partner = self.partner('PT Tanpa Kode')
        self.quote(partner)
        self.assertFalse(partner.ref)
        self.partner('PT Kembar A', ref='SAMA')
        self.partner('PT Kembar B', ref='SAMA')

    def test_06_old_customers_at_once(self):
        self.control.code_mode = 'off'
        partners = [self.partner(f'PT Lama {i}') for i in range(3)]
        for partner in partners:
            self.quote(partner)
        self.control.code_mode = 'order'
        self.control.invalidate_recordset(['code_missing'])
        self.assertGreaterEqual(self.control.code_missing, 3)
        self.control.action_code_missing()
        self.assertTrue(all(p.ref for p in partners))
        self.assertEqual(self.control.code_missing if not self.control.invalidate_recordset(['code_missing']) else 0, 0)

    def test_07_pattern_is_guessed_from_existing_codes(self):
        for number in (11, 12, 40):
            self.partner(f'PT Pola {number}', ref=f'ZZQ/{number:06d}', customer_rank=1)
        for number in range(41, 60):
            self.partner(f'PT Pola {number}', ref=f'ZZQ/{number:06d}', customer_rank=1)
        prefix, digits, following = self.control._code_guess()
        self.assertEqual((prefix, digits, following), ('ZZQ/', 6, 60))

    def test_09_case_and_odd_references(self):
        self.partner('PT Kode Kecil', ref='ujk-0007')
        new = self.partner('PT Kode Setelahnya')
        self.quote(new)
        self.assertEqual(new.ref, 'UJK-0008')
        self.partner('PT Ref Telepon', ref='081234567890123', customer_rank=1)
        self.assertLess(self.control._code_guess()[2], 10 ** 9)

    def test_08_only_the_appointed_change_it(self):
        with self.assertRaises(AccessError):
            self.control.with_user(self.seller).write({'code_mode': 'off'})
