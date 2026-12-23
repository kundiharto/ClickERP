from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals')
class TestEmployeeFields(TransactionCase):
    """Field Appraisal di hr.employee tidak boleh mengganggu layar milik modul lain."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plain_user = new_test_user(cls.env, 'biasa_ap', groups='base.group_user')
        cls.manager_user = new_test_user(cls.env, 'atasan_ap', groups='base.group_user')
        cls.hr_user = new_test_user(cls.env, 'sdm_ap', groups='hr.group_hr_user')
        cls.manager = cls.env['hr.employee'].create({'name': 'Atasan', 'user_id': cls.manager_user.id})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Rekan', 'user_id': cls.plain_user.id, 'parent_id': cls.manager.id})

    def test_plain_user_reads_colleague(self):
        # membaca satu field mengambil semua field prefetch; field privat tanpa grup membuatnya gagal
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(self.manager.with_user(self.plain_user).name, 'Atasan')

    def test_no_unprotected_private_field(self):
        """Berlaku untuk semua modul terpasang: field prefetch harus publik atau dibatasi grup."""
        employee = self.env['hr.employee'].with_user(self.plain_user)
        public = self.env['hr.employee.public']._fields
        fetched = {f.name for f in employee._determine_fields_to_fetch()} - {'version_id', 'current_version_id'}
        self.assertFalse(fetched - set(public))

    def test_goal_field_does_not_shadow_gamification(self):
        fields_ = self.env['hr.employee']._fields
        self.assertEqual(fields_['appraisal_goal_ids'].comodel_name, 'hr.appraisal.goal')
        if 'goal_ids' in fields_:   # milik hr_gamification, bila terpasang
            self.assertEqual(fields_['goal_ids'].comodel_name, 'gamification.goal')

    def test_new_employee_form(self):
        with Form(self.env['hr.employee'].with_user(self.hr_user)) as form:
            form.name = 'Karyawan Baru'
        employee = form.record.with_env(self.env)
        self.assertEqual(employee.goal_count, 0)
        self.env['hr.appraisal.goal'].create({'name': 'Sasaran', 'employee_id': employee.id})
        self.assertEqual(employee.goal_count, 1)
        self.assertEqual(employee.appraisal_goal_ids.name, 'Sasaran')

    def test_next_date_stays_visible_on_own_appraisal(self):
        appraisal = self.env['hr.appraisal'].create({'employee_id': self.employee.id})
        appraisal.action_confirm()
        appraisal.action_done()
        self.env.flush_all()
        self.env.invalidate_all()
        for user in (self.plain_user, self.manager_user):
            data = appraisal.with_user(user).read(['next_appraisal_date'])[0]
            self.assertEqual(data['next_appraisal_date'], self.employee.next_appraisal_date)
            self.assertTrue(data['next_appraisal_date'])

    def test_manager_completes_appraisal(self):
        appraisal = self.env['hr.appraisal'].create({'employee_id': self.employee.id})
        appraisal.action_confirm()
        self.env.flush_all()
        self.env.invalidate_all()
        appraisal.with_user(self.manager_user).action_done()
        self.assertEqual(appraisal.state, 'done')
        self.assertTrue(self.employee.next_appraisal_date)
