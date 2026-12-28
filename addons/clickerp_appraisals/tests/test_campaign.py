from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals')
class TestCampaign(TransactionCase):
    """Jadwalkan & Kabari: sekali klik sampai penilainya punya tugas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = lambda login: new_test_user(cls.env, login, groups='base.group_user')
        Employee = cls.env['hr.employee']
        cls.officer = new_test_user(cls.env, 'kampanye_petugas', groups='base.group_user,clickerp_appraisals.group_appraisal_user')
        cls.top = Employee.create({'name': 'Pimpinan Kampanye', 'user_id': user('kampanye_pimpinan').id})
        cls.boss = Employee.create({'name': 'Atasan Kampanye', 'user_id': user('kampanye_atasan').id, 'parent_id': cls.top.id})
        cls.staff = Employee.create({'name': 'Staf Kampanye', 'user_id': user('kampanye_staf').id, 'parent_id': cls.boss.id})
        cls.loose = Employee.create({'name': 'Tanpa Atasan Kampanye'})

    def campaign(self, people, **vals):
        return self.env['hr.appraisal.campaign'].with_user(self.officer).create({'employee_ids': [(6, 0, people.ids)], **vals})

    def result(self, wizard, button='action_schedule_notify'):
        return self.env['hr.appraisal'].search(getattr(wizard, button)()['domain'])

    def test_confirmed_with_a_task_for_the_appraiser(self):
        rows = self.result(self.campaign(self.staff | self.boss))
        self.assertEqual(set(rows.mapped('state')), {'pending'})
        found = {r.employee_id: (r.manager_ids, r.activity_ids.user_id) for r in rows}
        self.assertEqual(found, {self.staff: (self.boss, self.boss.user_id), self.boss: (self.top, self.top.user_id)})

    def test_without_a_boss_a_substitute_is_needed(self):
        wizard = self.campaign(self.staff | self.loose)
        self.assertTrue(wizard.needs_substitute)
        with self.assertRaisesRegex(UserError, 'Tanpa Atasan Kampanye') as caught:
            wizard.action_schedule_notify()
        self.assertNotIn('Staf Kampanye', str(caught.exception))
        self.assertFalse((self.staff | self.loose).sudo().appraisal_ids, 'yang gagal tidak meninggalkan draf')
        wizard.substitute_id = self.top
        rows = self.result(wizard)
        mine = rows.filtered(lambda r: r.employee_id == self.loose)
        self.assertEqual((mine.manager_ids, mine.activity_ids.user_id, mine.state), (self.top, self.top.user_id, 'pending'))
        self.assertEqual((rows - mine).manager_ids, self.boss, 'yang punya atasan tetap dinilai atasannya')

    def test_boss_without_an_account_is_replaced_by_the_next_one(self):
        self.boss.user_id = False
        wizard = self.campaign(self.staff)
        self.assertFalse(wizard.needs_substitute)
        self.assertIn('Pimpinan Kampanye', wizard.warning)
        self.assertEqual(self.result(wizard).activity_ids.user_id, self.top.user_id)

    def test_nobody_judges_himself_while_he_has_a_boss(self):
        """Penilai pilihan yang ikut dinilai digantikan atasannya; tanpa atasan, ia sendiri."""
        rows = self.result(self.campaign(self.staff | self.boss, manager_mode='other', manager_id=self.boss.id))
        self.assertEqual({r.employee_id: r.manager_ids for r in rows}, {self.staff: self.boss, self.boss: self.top})
        rows = self.result(self.campaign(self.top, substitute_id=self.top.id))
        self.assertEqual((rows.manager_ids, rows.activity_ids.user_id), (self.top, self.top.user_id))

    def test_chosen_appraiser_must_be_able_to_open_it(self):
        with self.assertRaisesRegex(UserError, 'Tanpa Atasan Kampanye'):
            self.campaign(self.staff, manager_mode='other', manager_id=self.loose.id).action_schedule_notify()

    def test_earlier_draft_is_finished_not_doubled(self):
        first = self.campaign(self.staff | self.loose)
        drafts = self.result(first, 'action_schedule')
        self.assertEqual(set(drafts.mapped('state')), {'draft'})
        again = self.campaign(self.staff | self.loose, substitute_id=self.top.id, date_close=first.date_close)
        self.assertEqual(self.result(again), drafts)
        self.assertEqual(set(drafts.mapped('state')), {'pending'})
        self.assertEqual(drafts.filtered(lambda r: r.employee_id == self.loose).manager_ids, self.top)
        self.assertEqual(self.result(again), drafts)
        self.assertEqual([len(r.activity_ids) for r in drafts], [1, 1])
