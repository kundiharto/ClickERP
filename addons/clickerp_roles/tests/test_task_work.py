"""Tugas proyek ikut diukur Kinerja Kerja dan dikenal Rekomendasi."""
from datetime import timedelta

from odoo import fields
from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_performance.models.setup import OFF
from odoo.addons.clickerp_roles.tests.test_insights_adapter import AdapterCase
from odoo.addons.clickerp_roles.tests.test_work_performance import WorkCase, at
from odoo.tests import tagged

TAGS = ('post_install', '-at_install', 'clickerp_roles', 'task_work')


@tagged(*TAGS)
class TestTaskWork(WorkCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['clickerp.work.process'].with_context(active_test=False).search([('code', '=', 'task')]).active = True
        cls.project = cls.env['project.project'].create({'name': 'Proyek Uji Kerja', 'allow_task_dependencies': True, 'company_id': cls.company.id})

    def task(self, moment=None, **vals):
        with self.clock(moment or at(1, 8)):
            return self.env['project.task'].create({'name': 'Tugas Uji', 'project_id': self.project.id, 'user_ids': [(6, 0, self.staff.ids)], **vals})

    def works(self, task):
        return self.Instance.search([('res_model', '=', 'project.task'), ('res_id', '=', task.id)])

    def test_task_is_measured_until_done(self):
        task = self.task(date_deadline=at(2, 17))
        work = self.sla(task)
        self.assertEqual((work.process_code, work.owner_id, work.phase, work.target_seconds), ('task', self.staff, 'active', 16 * 3600), 'targetnya mengikuti tenggat tugas')
        with self.clock(at(1, 11)):
            task.state = '1_done'
        self.assertEqual((work.phase, work.active_seconds, work.breached), ('done', 3 * 3600, False))

    def test_off_until_switched_on(self):
        """Bawaannya tugas tidak menambah beban siapa pun di Kinerja Kerja."""
        self.assertIn('task', OFF)
        self.env['clickerp.work.process'].search([('code', '=', 'task')]).active = False
        self.assertFalse(self.works(self.task()))

    def test_reassign_keeps_hours_with_each_person(self):
        task = self.task()
        with self.clock(at(1, 10)):
            task.user_ids = [(6, 0, self.boss.ids)]
        self.assertEqual(self.sla(task).owner_id, self.boss)

    def test_dependency_pauses_and_resumes(self):
        """Status penerus berubah lewat hitungan, bukan ditulis langsung."""
        first = self.task()
        second = self.task()
        with self.clock(at(1, 8)):
            second.depend_on_ids = first
        self.assertEqual(self.sla(second).phase, 'handoff')
        with self.clock(at(1, 12)):
            first.state = '1_done'
        with self.clock(at(1, 15)):
            second.state = '1_done'
        work = self.sla(second)
        self.assertEqual((work.phase, work.handoff_seconds, work.active_seconds), ('done', 4 * 3600, 2 * 3600))

    def test_waiting_stage_pauses(self):
        stage = self.env.ref('clickerp_project.stage_waiting')
        task = self.task()
        with self.clock(at(1, 10)):
            task.stage_id = stage
        self.assertEqual(self.sla(task).phase, 'external')

    def test_split_task_counts_only_the_steps(self):
        parent = self.task()
        step = self.task(moment=at(1, 9), parent_id=parent.id)
        self.assertEqual(self.sla(parent).phase, 'cancelled')
        self.assertEqual(self.sla(step).phase, 'active')

    def test_not_counted(self):
        with self.clock(at(1, 8)):
            private = self.env['project.task'].with_user(self.staff).create({'name': 'Pribadi'})
            template = self.task(is_template=True)
            request = self.env['pi.creative.request'].sudo().search([], limit=1)
        self.assertFalse(self.works(private) | self.works(template))
        automatic = self.task(pi_origin_model='pi.creative.request', pi_origin_id=request.id or 1, pi_task_code='creative.produce')
        self.assertFalse(self.works(automatic), 'dokumen kreatifnya sudah diukur')

    def test_same_thread_as_its_document(self):
        order = self.order()
        task = self.env['clickerp.task.service'].with_user(self.staff).create_task(order, 'Kirim contoh barang')
        self.assertEqual(self.sla(task).correlation_id, self.sla(order).correlation_id)

    def test_activity_on_task_is_not_a_second_load(self):
        task = self.task()
        activity = task.activity_schedule('mail.mail_activity_data_todo', user_id=self.staff.id, summary='Ingat')
        self.assertFalse(self.Instance.search([('res_model', '=', 'mail.activity'), ('res_id', '=', activity.id)]))

    def test_deleted_task_leaves_no_load(self):
        task = self.task()
        work = self.sla(task)
        task.unlink()
        self.assertEqual(work.phase, 'cancelled')


@tagged(*TAGS)
class TestTaskInsights(AdapterCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.process = cls.env['clickerp.work.process'].with_context(active_test=False).search([('code', '=', 'task')])
        cls.process.active = True
        cls.env['clickerp.insight.rule'].sudo().search([('code', 'in', ('task_late', 'task_unowned', 'task_blocked'))]).action_activate()
        cls.project = cls.env['project.project'].create({'name': 'Proyek Rekomendasi', 'user_id': cls.head.id, 'allow_task_dependencies': True, 'company_id': cls.company.id, 'privacy_visibility': 'followers'})
        cls.project.message_subscribe(cls.head.partner_id.ids)

    def task(self, **vals):
        return self.env['project.task'].create({'name': 'Siapkan contoh', 'project_id': self.project.id, 'user_ids': [(6, 0, self.sales.ids)], **vals})

    def judge(self, task):
        self.env.flush_all()
        self.queue(task).filtered(lambda e: e.state == 'pending')._process()

    def test_late_task(self):
        task = self.task(date_deadline=fields.Datetime.now() - timedelta(days=2))
        self.judge(task)
        rows = self.rows('task_late', task)
        self.assertIn(self.sales, rows.user_id)
        self.assertNotIn(self.supply, rows.user_id)
        task.state = '1_done'
        self.judge(task)
        self.assertFalse(self.rows('task_late', task), 'rekomendasinya tutup begitu tugas selesai')

    def test_reminders_work_without_measuring_tasks(self):
        """Pengingat bisa dinyalakan sendiri; Kinerja Kerja tidak harus ikut."""
        self.process.active = False
        task = self.task(date_deadline=fields.Datetime.now() - timedelta(days=2))
        self.assertFalse(self.queue(task))
        rule = self.rule('task_late')
        self.assertEqual(rule.current_version_id.definition['trigger'], 'both')
        self.Engine._evaluate(rule)
        self.assertIn(self.sales, self.rows('task_late', task).user_id)

    def test_field_visits_keep_their_own_rule(self):
        base = registry.SUBJECTS['project.task'].base
        self.assertIn(('is_fsm', '=', False), base)

    def test_blocked_task_reaches_the_other_side(self):
        first = self.task(name='Cari pemasok', user_ids=[(6, 0, self.supply.ids)])
        second = self.task()
        second.depend_on_ids = first
        facts = self.Engine._facts(second, ['blockers', 'has_owner'])[second.id]
        self.assertEqual((facts['blockers'], facts['has_owner']), (1, True))
        self.assertEqual(registry.SUBJECTS['project.task'].people['counterpart'](second), self.supply)
        self.aged(second, 4)
        self.judge(second)
        self.assertIn(self.sales, self.rows('task_blocked', second).user_id)

    def test_unowned_task_goes_to_the_project_lead(self):
        task = self.task(user_ids=False)
        self.assertEqual(registry.SUBJECTS['project.task'].people['requester'](task), self.head)

    def test_create_task_action(self):
        order = self.purchase()
        handler = registry.ACTIONS['task']
        env = self.env(user=self.supply)
        record = order.with_env(env)
        self.assertFalse(handler.check(env, record, {}))
        result = handler.run(env, record, {'summary': 'Telepon pemasok', 'date': fields.Date.to_string(fields.Date.today()), 'user_id': self.supply.id})
        self.assertIn(self.supply.name, result['text'])
        task = self.env['project.task'].search([('pi_origin_model', '=', 'purchase.order'), ('pi_origin_id', '=', order.id)])
        self.assertEqual((task.name, task.user_ids), ('Telepon pemasok', self.supply))
        self.assertTrue(handler.check(env, self.supply.partner_id.with_env(env), {}), 'dokumen tanpa dukungan tugas ditolak dengan alasan')
