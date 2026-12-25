from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_project')
class TestClosedProject(TransactionCase):
    """Proyek "Hanya anggota tim" tertutup juga bagi Administrator Proyek yang bukan anggotanya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        manager = 'base.group_user,project.group_project_manager'
        cls.outsider = new_test_user(cls.env, 'tutup.luar', groups=manager)
        cls.member = new_test_user(cls.env, 'tutup.anggota', groups=manager)
        cls.lead = new_test_user(cls.env, 'tutup.pimpro', groups='base.group_user,project.group_project_user')
        cls.overseer = new_test_user(cls.env, 'tutup.pengawas', groups=f'{manager},clickerp_project.group_project_see_all')
        cls.Project = cls.env['project.project']
        cls.closed = cls.Project.create({
            'name': 'Tertutup', 'privacy_visibility': 'followers', 'user_id': cls.lead.id, 'allow_milestones': True,
            'allowed_internal_user_ids': [Command.set((cls.member | cls.lead).ids)]})
        cls.open = cls.Project.create({'name': 'Terbuka', 'privacy_visibility': 'employees', 'user_id': cls.lead.id})
        cls.stage = cls.env['project.task.type'].create({'name': 'Tahap uji', 'project_ids': [Command.set(cls.closed.ids)]})
        cls.task = cls.env['project.task'].create({'name': 'Tugas tertutup', 'stage_id': cls.stage.id, 'project_id': cls.closed.id, 'user_ids': [Command.set(cls.lead.ids)]})
        cls.milestone = cls.env['project.milestone'].create({'name': 'Tonggak tertutup', 'project_id': cls.closed.id})
        cls.update = cls.env['project.update'].create({'name': 'Kabar tertutup', 'project_id': cls.closed.id, 'status': 'on_track', 'user_id': cls.lead.id})
        cls.env.flush_all()

    def sees(self, user, record):
        self.env.invalidate_all()
        return bool(record.with_user(user).search([('id', '=', record.id)]))

    def test_outsider_sees_nothing_of_a_closed_project(self):
        for record in (self.closed, self.task, self.milestone, self.update):
            with self.subTest(model=record._name):
                self.assertFalse(self.sees(self.outsider, record))
                self.assertTrue(self.sees(self.member, record))
                self.assertTrue(self.sees(self.overseer, record))
        for record, vals in ((self.closed, {'name': 'X'}), (self.task, {'name': 'X'})):
            with self.subTest(write=record._name), self.assertRaises(AccessError):
                record.with_user(self.outsider).write(vals)

    def test_invited_portal_project_is_closed_too(self):
        self.closed.privacy_visibility = 'invited_users'
        self.assertFalse(self.sees(self.outsider, self.closed))
        self.assertTrue(self.sees(self.member, self.closed))

    def test_reports_follow_the_project(self):
        for model, groupby in (('report.project.task.user', []), ('project.task.burndown.chart.report', ['date:month', 'stage_id'])):
            def count(user, model=model, groupby=groupby):
                return sum(row[-1] for row in self.env[model].with_user(user)._read_group([('project_id', '=', self.closed.id)], groupby, ['__count']))
            with self.subTest(model=model):
                self.env.invalidate_all()
                self.assertFalse(count(self.outsider))
                self.assertTrue(count(self.member))
                self.assertTrue(count(self.overseer))

    def test_open_project_is_still_managed_by_every_administrator(self):
        self.open.with_user(self.outsider).write({'name': 'Terbuka 2'})
        task = self.env['project.task'].with_user(self.outsider).create({'name': 'Tugas', 'project_id': self.open.id})
        task.with_user(self.member).write({'name': 'Tugas 2'})
        self.assertEqual((self.open.name, task.name), ('Terbuka 2', 'Tugas 2'))

    def test_assigned_task_stays_reachable(self):
        """Seperti pengguna biasa: tugas yang ditugaskan tetap bisa dikerjakan walau proyeknya tertutup."""
        self.task.user_ids = [Command.link(self.outsider.id)]
        self.assertTrue(self.sees(self.outsider, self.task))
        self.assertFalse(self.sees(self.outsider, self.closed))
        self.task.with_user(self.outsider).write({'state': '1_done'})
        self.assertEqual(self.task.state, '1_done')

    def test_task_without_project_stays_private(self):
        todo = self.env['project.task'].with_user(self.lead).create({'name': 'Catatan pribadi'})
        self.assertFalse(self.sees(self.outsider, todo))
        own = self.env['project.task'].with_user(self.outsider).create({'name': 'Catatan sendiri'})
        self.assertTrue(self.sees(self.outsider, own))

    def test_creator_joins_the_closed_project(self):
        """Membuat proyek tertutup untuk dipimpin orang lain tidak mengunci pembuatnya, dan pemimpinnya tetap menjadi anggota."""
        project = self.Project.with_user(self.outsider).create({'name': 'Baru', 'privacy_visibility': 'followers', 'user_id': self.lead.id})
        self.assertEqual(project.sudo().allowed_internal_user_ids, self.outsider | self.lead)
        with Form(self.Project.with_user(self.outsider)) as form:
            form.name = 'Lewat formulir'
            form.user_id = self.lead
            form.privacy_visibility = 'followers'
        self.assertEqual(form.record.sudo().allowed_internal_user_ids, self.outsider | self.lead)

    def test_closing_a_project_keeps_the_one_who_closes_it(self):
        self.open.with_user(self.outsider).write({'privacy_visibility': 'followers'})
        self.assertEqual(self.open.allowed_internal_user_ids, self.outsider | self.lead)
        self.assertTrue(self.sees(self.outsider, self.open))
        self.assertFalse(self.sees(self.member, self.open))

    def test_cannot_lock_oneself_out(self):
        with self.assertRaisesRegex(UserError, 'mengeluarkan diri sendiri'):
            self.closed.with_user(self.member).write({'allowed_internal_user_ids': [Command.unlink(self.member.id)]})
        self.closed.with_user(self.overseer).write({'allowed_internal_user_ids': [Command.unlink(self.member.id)]})
        self.assertFalse(self.sees(self.member, self.closed))

    def test_overseer_and_server_are_not_added(self):
        project = self.Project.with_user(self.overseer).create({'name': 'Pengawas', 'privacy_visibility': 'followers', 'user_id': self.lead.id})
        self.assertEqual(project.allowed_internal_user_ids, self.lead)
        project = self.Project.with_user(self.outsider).sudo().create({'name': 'Otomatis', 'privacy_visibility': 'followers', 'user_id': self.lead.id})
        self.assertEqual(project.allowed_internal_user_ids, self.lead)

    def test_right_changes_apply_at_once(self):
        self.assertFalse(self.sees(self.outsider, self.closed))
        self.outsider.group_ids = [Command.link(self.env.ref('clickerp_project.group_project_see_all').id)]
        self.assertTrue(self.sees(self.outsider, self.closed))
