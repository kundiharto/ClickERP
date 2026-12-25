from datetime import date, datetime

from lxml import etree

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_project')
class TestPlanning(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True, 'tz': 'Asia/Jakarta'})
        cls.lead = new_test_user(cls.env, 'pimpro.linimasa', groups='base.group_user,project.group_project_manager', tz='Asia/Jakarta')
        cls.staff = new_test_user(cls.env, 'staf.linimasa', groups='base.group_user', tz='Asia/Jakarta')
        cls.project = cls.env['project.project'].create({'name': 'Linimasa Uji', 'allow_task_dependencies': True, 'privacy_visibility': 'followers', 'user_id': cls.lead.id})
        cls.Timeline = cls.env['clickerp.task.timeline'].with_user(cls.lead).with_context(tz='Asia/Jakarta')

    def task(self, **vals):
        return self.env['project.task'].create({'name': 'Tugas', 'project_id': self.project.id, **vals})

    def rows(self):
        return {row['id']: row for row in self.Timeline.get_data(self.project.id)['tasks']}

    def test_dates_are_local(self):
        """Pukul 23.59 WIB masih hari yang sama walau tersimpan dalam UTC."""
        task = self.task(planned_start='2027-03-01', date_deadline=datetime(2027, 3, 5, 16, 59))
        self.assertEqual((self.rows()[task.id]['start'], self.rows()[task.id]['end']), ('2027-03-01', '2027-03-05'))

    def test_move_keeps_the_hour_and_the_empty_side(self):
        task = self.task(date_deadline=datetime(2027, 3, 5, 3, 0))
        self.Timeline.move(task.id, end='2027-03-08')
        self.assertEqual((task.date_deadline, task.planned_start), (datetime(2027, 3, 8, 3, 0), False))
        self.Timeline.move(task.id, start='2027-03-02')
        self.assertEqual((task.planned_start, task.date_deadline), (date(2027, 3, 2), datetime(2027, 3, 8, 3, 0)))

    def test_start_cannot_pass_deadline(self):
        task = self.task(date_deadline=datetime(2027, 3, 5, 3, 0))
        with self.assertRaises(ValidationError):
            self.Timeline.move(task.id, start='2027-03-06')

    def test_clash_with_blocker_is_flagged_not_moved(self):
        first = self.task(name='Pendahulu', planned_start='2027-03-01', date_deadline=datetime(2027, 3, 10, 3, 0))
        second = self.task(planned_start='2027-03-05', date_deadline=datetime(2027, 3, 12, 3, 0), depend_on_ids=[(6, 0, first.ids)])
        self.assertEqual(self.rows()[second.id]['clash'], ['Pendahulu'])
        self.Timeline.move(first.id, end='2027-03-04')
        self.assertFalse(self.rows()[second.id]['clash'])
        self.assertEqual(second.planned_start, date(2027, 3, 5))

    def test_outsiders_are_refused(self):
        task = self.task(planned_start='2027-03-01')
        Timeline = self.env['clickerp.task.timeline'].with_user(self.staff)
        with self.assertRaises(AccessError):
            Timeline.get_data(self.project.id)
        with self.assertRaises(AccessError):
            Timeline.move(task.id, start='2027-03-02')

    def test_task_limits(self):
        Stage = self.env['project.task.type']
        limited, free = Stage.create([{'name': 'Dikerjakan', 'task_limit': 3, 'project_ids': [(6, 0, self.project.ids)]}, {'name': 'Selesai', 'project_ids': [(6, 0, self.project.ids)]}])
        self.assertEqual(Stage.with_user(self.staff).task_limits((limited | free).ids), {}, 'mati sampai dinyalakan')
        self.staff.group_ids += self.env.ref('clickerp_project.group_project_planning')
        self.assertEqual(Stage.with_user(self.staff).task_limits((limited | free).ids), {limited.id: 3})

    def test_hidden_until_switched_on(self):
        View = {'project.task': 'planned_start', 'project.project': 'action_timeline'}
        for on in (False, True):
            if on:
                self.env['res.config.settings'].create({'group_project_planning': True}).execute()
                self.assertTrue(self.lead.has_group('clickerp_project.group_project_planning'))
            for model, name in View.items():
                arch = etree.fromstring(self.env[model].with_user(self.lead).get_view(view_type='form')['arch'])
                self.assertEqual(bool(arch.xpath(f"//*[@name='{name}']")), on, (model, on))
