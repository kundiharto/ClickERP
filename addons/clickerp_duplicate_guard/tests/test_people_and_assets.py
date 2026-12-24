from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import Form, GuardCommon

NIK = '3174012305900001'


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestEmployee(GuardCommon):

    def employee(self, name, **vals):
        return self.env['hr.employee'].create({'name': name, **vals})

    def test_same_nik_is_held(self):
        self.employee('Rina Uji', identification_id=NIK)
        with self.assertRaisesRegex(UserError, 'Rina Uji'):
            self.save(self.env['hr.employee'], {'name': 'Rina U.', 'identification_id': '3174 0123 0590 0001'})
        other = self.employee('Budi Uji')
        with self.assertRaisesRegex(UserError, 'Rina Uji'):
            self.save(other, {'identification_id': NIK})

    def test_archived_employee_is_offered_not_held(self):
        old = self.employee('Rina Uji', identification_id=NIK)
        old.active = False
        again = self.save(self.env['hr.employee'], {'name': 'Rina Uji', 'identification_id': NIK})
        self.assertEqual([i['id'] for i in again.clickerp_duplicates['items']], old.ids)

    def test_same_work_email_only_warns(self):
        self.employee('Rina Uji', work_email='rina.uji@contoh.test')
        form = Form(self.env['hr.employee'])
        form.name = 'Rina Dua'
        form.work_email = 'Rina.Uji@contoh.test'
        self.assertEqual(form.clickerp_duplicates['items'][0]['name'], 'Rina Uji')
        self.assertFalse(form.clickerp_duplicates['hold'])
        form.save()

    def test_placeholder_is_ignored(self):
        self.employee('Rina Uji', identification_id='-')
        self.assertFalse(self.found(self.save(self.env['hr.employee'], {'name': 'Budi Uji', 'identification_id': '-'})))

    def test_other_company_is_ignored(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Dua Uji'})
        self.employee('Rina Uji', identification_id=NIK, company_id=other.id)
        self.assertFalse(self.found(self.save(self.env['hr.employee'], {'name': 'Rina Uji', 'identification_id': NIK})))

    def test_only_hr_sees_the_warning(self):
        self.employee('Rina Uji', identification_id=NIK)
        with self.assertRaises(AccessError):
            self.employee('Budi Uji').with_user(self.new_user('staf_biasa')).read(['clickerp_duplicates'])


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestBankAccount(GuardCommon):

    def test_number_owned_by_someone_else_warns_while_typing(self):
        self.env['res.partner.bank'].create({'account_number': '1234567890', 'partner_id': self.vendor.id})
        form = Form(self.env['res.partner.bank'].with_context(default_partner_id=self.other_vendor.id))
        form.account_number = '123-456-7890'
        self.assertIn(self.vendor.name, form.clickerp_duplicates['items'][0]['info'])
        self.assertFalse(form.clickerp_duplicates['hold'])
        form.save()

    def test_same_owner_is_reported_before_saving(self):
        self.env['res.partner.bank'].create({'account_number': '1234567890', 'partner_id': self.vendor.id})
        form = Form(self.env['res.partner.bank'].with_context(default_partner_id=self.vendor.id))
        form.account_number = '1234567890'
        self.assertTrue(form.clickerp_duplicates['hold'])


@tagged('post_install', '-at_install', 'clickerp_duplicate_guard')
class TestAsset(GuardCommon):

    def asset(self, name='Laptop Uji', **vals):
        return self.env['account.asset'].create({'name': name, 'original_value': 15000000.0, 'acquisition_date': '2026-02-01', **vals})

    def test_same_code_is_held(self):
        self.asset(code='AT-001')
        with self.assertRaisesRegex(UserError, 'Laptop Uji'):
            self.save(self.env['account.asset'], {'name': 'Meja', 'original_value': 1.0, 'code': 'at-001 '})

    def test_same_name_value_and_date_warns(self):
        first = self.asset()
        self.assertEqual([i['id'] for i in self.save(self.env['account.asset'], {
            'name': 'laptop  uji', 'original_value': 15000000.0, 'acquisition_date': '2026-02-01'}).clickerp_duplicates['items']], first.ids)

    def test_units_of_one_purchase_are_not_duplicates(self):
        line = self.env['account.move.line'].search([], limit=1) or self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_line_ids': [(0, 0, {'product_id': self.product.id})]}).line_ids[:1]
        first, second = (self.asset(original_move_line_ids=[(6, 0, line.ids)]) for _i in range(2))
        self.assertFalse(self.found(first) or self.found(second))

    def test_copy_does_not_carry_the_code(self):
        self.assertFalse(self.asset(code='AT-001').copy().code)
