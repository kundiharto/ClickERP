"""Alat Pelanggan dan hasil kalibrasinya menurut peran yang benar-benar dibagikan ke orang."""
from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

ROLES = ('sales', 'sales_admin', 'sales_manager', 'service', 'service_manager', 'production', 'production_manager', 'director', 'warehouse', 'accountant', 'hr', 'supply')


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCustomerCalibration(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {role: new_test_user(cls.env, f'alat_{role}', groups=f'clickerp_roles.role_{role}') for role in ROLES}
        cls.mate = new_test_user(cls.env, 'alat_rekan', groups='clickerp_roles.role_sales')
        partner = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'PT Alat Peran', 'is_company': True, 'user_id': cls.mate.id})
        product = cls.env['product.product'].create({'name': 'Alat Peran', 'type': 'consu'})
        product.product_tmpl_id.recal_months = 12
        cls.unit = cls.env['clickerp.customer.unit'].create({'partner_id': partner.id, 'product_id': product.id, 'serial': 'PERAN-1',
                                                             'last_calibrated': cls.env.company._clickerp_local_day() - timedelta(days=400)})
        cls.env['clickerp.recal.policy']._for(cls.env.company).write({'remind': True, 'ahead_days': 60})

    def may(self, role, model, operation, record=None):
        records = (record if record is not None else self.env[model]).with_user(self.users[role])
        return records.has_access(operation)

    def test_who_opens_the_units(self):
        readers = {role for role in ROLES if self.may(role, None, 'read', self.unit)}
        self.assertEqual(readers, {'sales', 'sales_admin', 'sales_manager', 'service', 'service_manager', 'production', 'production_manager', 'director'})
        writers = {role for role in ROLES if self.may(role, None, 'write', self.unit)}
        self.assertEqual(writers, readers - {'sales', 'director'}, 'staf sales tidak mengubah alat pelanggan rekannya')
        self.assertTrue(self.unit.with_user(self.mate).has_access('write'))

    def test_who_measures_and_who_issues(self):
        makers = {role for role in ROLES if self.may(role, 'clickerp.calibration.result', 'create')}
        self.assertEqual(makers, {'service', 'service_manager', 'production', 'production_manager'})
        issuers = {role for role in ROLES if self.users[role].has_group('clickerp_customer_calibration.group_issuer')}
        self.assertEqual(issuers, {'service_manager', 'production_manager'})
        with self.assertRaises(AccessError):
            self.env['clickerp.recal.policy']._for(self.env.company).with_user(self.users['sales_admin']).ahead_days = 10

    def test_every_reader_opens_the_form(self):
        self.env['clickerp.calibration.result'].browse(self.unit.with_user(self.users['service']).action_results()['res_id'])
        for role in ('sales', 'sales_admin', 'service', 'production', 'director'):
            for record in (self.unit, self.unit.result_ids):
                record = record.with_user(self.users[role])
                names = [n for n in record.get_view(view_type='form')['models'][record._name]['fields']] if isinstance(record.get_view(view_type='form')['models'][record._name], dict) else list(record.get_view(view_type='form')['models'][record._name])
                self.assertTrue(record.read(names), role)

    def test_a_colleague_does_not_quote_someone_elses_customer(self):
        """Kalau bisa, alatnya bertanda Sedang Ditawarkan dan hilang dari daftar sales yang memegangnya."""
        self.env['clickerp.recal.policy']._for(self.env.company).service_product_id = self.env['product.product'].create({'name': 'Jasa Kalibrasi Peran', 'type': 'service'})
        with self.assertRaisesRegex(UserError, 'alat_rekan'), self.env.cr.savepoint():
            self.unit.with_user(self.users['sales']).action_quote()
        self.assertEqual(self.unit.step, 'late')
        self.unit.with_user(self.users['sales_admin']).action_quote()
        self.assertEqual(self.unit.step, 'quoted')

    def test_card_reaches_only_sales(self):
        rule = self.env['clickerp.insight.rule']
        got = {role: rule.with_user(user)._summary_scope('recal_due') for role, user in self.users.items()}
        self.assertEqual({role for role, scope in got.items() if scope == []}, {'sales_admin', 'sales_manager', 'director'})
        self.assertEqual(got['sales'], [('user_id', '=', self.users['sales'].id)])
        self.assertTrue(all(got[role] is None for role in ('service', 'production', 'warehouse', 'hr')))

    def test_units_follow_the_customer_to_a_new_salesperson(self):
        self.unit.partner_id.user_id = self.users['sales']
        self.assertTrue(self.unit.with_user(self.users['sales']).has_access('write'))
        self.assertFalse(self.unit.with_user(self.mate).has_access('write'))
