from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals')
class TestApplySkills(TransactionCase):
    """Penilai tanpa hak SDM menerapkan level keterampilan lewat Tandai Selesai."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.boss_user = new_test_user(cls.env, 'atasan_sk', groups='base.group_user')
        cls.other_user = new_test_user(cls.env, 'rekan_sk', groups='base.group_user')
        Emp = cls.env['hr.employee']
        cls.boss = Emp.create({'name': 'Atasan SK', 'user_id': cls.boss_user.id})
        cls.other = Emp.create({'name': 'Rekan SK', 'user_id': cls.other_user.id})
        cls.employee = Emp.create({'name': 'Staf SK', 'parent_id': cls.boss.id})
        stype = cls.env['hr.skill.type'].create({'name': 'Teknis SK'})
        cls.low, cls.high = cls.env['hr.skill.level'].create([
            {'name': 'Dasar', 'skill_type_id': stype.id, 'level_progress': 25},
            {'name': 'Mahir', 'skill_type_id': stype.id, 'level_progress': 90}])
        cls.known, cls.new = cls.env['hr.skill'].create([
            {'name': 'Las SK', 'skill_type_id': stype.id}, {'name': 'Pipa SK', 'skill_type_id': stype.id}])
        cls.env['hr.employee.skill'].create({
            'employee_id': cls.employee.id, 'skill_type_id': stype.id,
            'skill_id': cls.known.id, 'skill_level_id': cls.low.id})

    def _raise_and_finish(self, appraisal, user):
        appraisal = appraisal.with_user(user)
        appraisal.action_confirm()
        appraisal.skill_ids.level_id = self.high
        appraisal.skill_ids = [(0, 0, {'skill_type_id': self.new.skill_type_id.id, 'skill_id': self.new.id,
                                       'level_id': self.high.id})]
        self.env.flush_all()
        self.env.invalidate_all()
        appraisal.action_done()

    def _levels(self):
        return {s.skill_id: s.skill_level_id for s in self.employee.current_employee_skill_ids}

    def test_direct_manager(self):
        appraisal = self.env['hr.appraisal'].with_user(self.boss_user).create({'employee_id': self.employee.id})
        self._raise_and_finish(appraisal, self.boss_user)
        self.assertEqual(self._levels(), {self.known: self.high, self.new: self.high})

    def test_appointed_appraiser(self):
        appraisal = self.env['hr.appraisal'].create({
            'employee_id': self.employee.id, 'manager_ids': [(6, 0, self.other.ids)]})
        self._raise_and_finish(appraisal, self.other_user)
        self.assertEqual(self._levels(), {self.known: self.high, self.new: self.high})

    def test_self_appointed_colleague_is_refused(self):
        with self.assertRaises(AccessError):
            appraisal = self.env['hr.appraisal'].with_user(self.other_user).create({
                'employee_id': self.employee.id, 'manager_ids': [(6, 0, self.other.ids)]})
            self._raise_and_finish(appraisal, self.other_user)
        self.assertEqual(self._levels(), {self.known: self.low})
