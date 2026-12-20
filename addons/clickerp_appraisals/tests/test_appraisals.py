from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals')
class TestAppraisals(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        base_group = env.ref('base.group_user').id
        cls.mgr_user = Users.create({'name': 'Manajer AP', 'login': 'mgr_ap', 'email': 'mgr_ap@example.com',
                                     'group_ids': [(6, 0, [base_group])]})
        cls.emp_user = Users.create({'name': 'Staf AP', 'login': 'emp_ap', 'email': 'emp_ap@example.com',
                                     'group_ids': [(6, 0, [base_group])]})
        cls.officer_user = Users.create({
            'name': 'Petugas AP', 'login': 'off_ap', 'email': 'off_ap@example.com',
            'group_ids': [(6, 0, [base_group, env.ref('clickerp_appraisals.group_appraisal_user').id])]})
        cls.dept = env['hr.department'].create({'name': 'Dept AP'})
        cls.job = env['hr.job'].create({'name': 'Staf Analis AP'})
        cls.manager = env['hr.employee'].create({'name': 'Manajer AP', 'user_id': cls.mgr_user.id, 'department_id': cls.dept.id})
        cls.employee = env['hr.employee'].create({
            'name': 'Staf AP', 'user_id': cls.emp_user.id, 'parent_id': cls.manager.id,
            'department_id': cls.dept.id, 'job_id': cls.job.id})
        # keterampilan
        cls.stype = env['hr.skill.type'].create({'name': 'Teknis AP'})
        cls.lv = [env['hr.skill.level'].create({'name': n, 'skill_type_id': cls.stype.id, 'level_progress': p})
                  for n, p in (('Dasar', 25), ('Menengah', 60), ('Mahir', 90))]
        cls.skill = env['hr.skill'].create({'name': 'Excel AP', 'skill_type_id': cls.stype.id})
        env['hr.employee.skill'].create({'employee_id': cls.employee.id, 'skill_type_id': cls.stype.id,
                                         'skill_id': cls.skill.id, 'skill_level_id': cls.lv[0].id})
        env['hr.job.skill'].create({'job_id': cls.job.id, 'skill_type_id': cls.stype.id,
                                    'skill_id': cls.skill.id, 'skill_level_id': cls.lv[2].id})

    def _appraisal(self, **kw):
        return self.env['hr.appraisal'].create({'employee_id': self.employee.id, **kw})

    def test_01_defaults(self):
        a = self._appraisal()
        self.assertEqual(a.manager_ids, self.manager)
        self.assertEqual(a.template_id, self.env.ref('clickerp_appraisals.template_default'))
        self.assertEqual(a.state, 'draft')
        self.assertEqual(a.date_close, fields.Date.context_today(a) + relativedelta(months=1))
        self.assertIn('Appraisal', a.name)

    def test_02_confirm_populates_feedback_and_skills(self):
        a = self._appraisal()
        a.action_confirm()
        self.assertEqual(a.state, 'pending')
        self.assertIn('Pekerjaan saya', a.employee_feedback)
        self.assertIn('Evaluasi', a.manager_feedback)
        line = a.skill_ids
        self.assertEqual(len(line), 1)
        self.assertEqual(line.level_id, self.lv[0])
        self.assertEqual(line.target_level_id, self.lv[2])
        self.assertEqual(line.met, 'low')
        self.assertTrue(a.activity_ids)

    def test_03_done_applies_skill_and_locks(self):
        a = self._appraisal()
        a.action_confirm()
        a.skill_ids.level_id = self.lv[2]
        a.action_done()
        self.assertEqual(a.state, 'done')
        self.assertEqual(self.employee.employee_skill_ids.skill_level_id, self.lv[2])
        with self.assertRaises(UserError):
            a.with_user(self.mgr_user).manager_feedback = 'ubah'
        a.action_reopen()
        self.assertEqual(a.state, 'pending')

    def test_04_next_date_plan(self):
        start = self.employee.sudo().first_contract_date or self.employee.create_date.date()
        self.assertEqual(self.employee.next_appraisal_date, start + relativedelta(months=6))
        a = self._appraisal(date_close=fields.Date.context_today(self.env['hr.appraisal']))
        self.assertFalse(self.employee.next_appraisal_date)   # ada appraisal aktif
        a.action_confirm()
        a.action_done()
        self.assertEqual(self.employee.next_appraisal_date, a.date_close + relativedelta(months=6))
        b = self._appraisal(date_close=a.date_close + relativedelta(months=6))
        b.action_confirm()
        b.action_done()
        self.assertEqual(self.employee.next_appraisal_date, b.date_close + relativedelta(months=12))

    def test_05_visibility_rules(self):
        a = self._appraisal()
        a.action_confirm()
        a.write({'note_id': self.env.ref('clickerp_appraisals.note_meets').id, 'private_note': 'rahasia',
                 'manager_feedback': '<p>Manajer bilang bagus</p>', 'employee_feedback': '<p>Saya senang</p>'})
        as_emp = a.with_user(self.emp_user)
        data = as_emp.read(['note_id', 'private_note', 'manager_feedback', 'employee_feedback'])[0]
        self.assertFalse(data['note_id'])
        self.assertFalse(data['private_note'])
        self.assertFalse(data['manager_feedback'])
        self.assertIn('Saya senang', data['employee_feedback'])
        a.manager_feedback_published = True
        data = as_emp.read(['manager_feedback'])[0]
        self.assertIn('Manajer bilang bagus', data['manager_feedback'])
        as_mgr = a.with_user(self.mgr_user)
        data = as_mgr.read(['employee_feedback', 'private_note', 'note_id'])[0]
        self.assertFalse(data['employee_feedback'])        # belum dibagikan
        self.assertEqual(data['private_note'], 'rahasia')
        a.employee_feedback_published = True
        self.assertIn('Saya senang', as_mgr.read(['employee_feedback'])[0]['employee_feedback'])
        off = a.with_user(self.officer_user).read(['employee_feedback', 'note_id'])[0]
        self.assertTrue(off['note_id'])

    def test_06_write_permissions(self):
        a = self._appraisal()
        a.action_confirm()
        a.with_user(self.emp_user).employee_feedback = '<p>isi sendiri</p>'
        with self.assertRaises(AccessError):
            a.with_user(self.emp_user).note_id = self.env.ref('clickerp_appraisals.note_meets')
        a.with_user(self.mgr_user).write({'note_id': self.env.ref('clickerp_appraisals.note_exceeds').id})
        with self.assertRaises(AccessError):
            a.with_user(self.mgr_user).employee_feedback = 'menimpa'
        stranger = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Asing', 'login': 'asing_ap', 'email': 'asing@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            a.with_user(stranger).read(['name'])

    def test_07_reset_clears(self):
        a = self._appraisal()
        a.action_confirm()
        a.write({'note_id': self.env.ref('clickerp_appraisals.note_meets').id, 'employee_feedback': 'x',
                 'manager_feedback_published': True})
        a.action_reset()
        self.assertEqual(a.state, 'draft')
        self.assertFalse(a.note_id)
        self.assertFalse(a.manager_feedback_published)
        self.assertIn('Pekerjaan saya', a.employee_feedback)

    def test_08_campaign_and_reuse(self):
        no_boss = self.env['hr.employee'].create({'name': 'Tanpa Atasan AP'})
        tmpl = self.env.ref('clickerp_appraisals.template_default')
        wiz = self.env['hr.appraisal.campaign'].create({
            'employee_ids': [(6, 0, (self.employee | no_boss).ids)], 'template_id': tmpl.id})
        self.assertIn('Tanpa Atasan AP', wiz.warning)
        wiz.action_schedule()
        self.assertEqual(self.env['hr.appraisal'].search_count([('employee_id', '=', self.employee.id)]), 1)
        wiz.action_schedule()      # dipakai ulang, tidak menggandakan
        self.assertEqual(self.env['hr.appraisal'].search_count([('employee_id', '=', self.employee.id)]), 1)
        again = self.env['hr.appraisal.campaign'].create({
            'employee_ids': [(6, 0, self.employee.ids)], 'template_id': tmpl.id, 'date_close': wiz.date_close})
        self.assertIn('Staf AP', again.warning)

    def test_09_mass_actions(self):
        a, b = self._appraisal(), self.env['hr.appraisal'].create({'employee_id': self.manager.id})
        (a | b).action_confirm()
        self.assertEqual((a | b).mapped('state'), ['pending', 'pending'])
        res = (a | b).action_confirm()       # sudah berjalan -> dilewati dengan peringatan
        self.assertEqual(res['tag'], 'display_notification')
        (a | b).action_done()
        self.assertEqual((a | b).mapped('state'), ['done', 'done'])

    def test_10_cron_creates_due_appraisals(self):
        self.employee.next_appraisal_date = fields.Date.context_today(self.employee) - timedelta(days=1)
        created = self.env['hr.appraisal']._cron_create_appraisals()
        mine = created.filtered(lambda x: x.employee_id == self.employee)
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine.state, 'pending')
        self.assertEqual(mine.manager_ids, self.manager)
        mine.action_done()
        self.employee.next_appraisal_date = fields.Date.context_today(self.employee) - timedelta(days=1)
        self.employee.company_id.appraisal_auto = False
        again = self.env['hr.appraisal']._cron_create_appraisals()
        self.assertFalse(again.filtered(lambda x: x.employee_id == self.employee))

    def test_11_goals_hierarchy_and_templates(self):
        tmpl = self.env['hr.appraisal.goal.template'].create({'name': 'Kuasai Excel', 'typical_months': 4})
        self.env['hr.appraisal.goal.template'].create({'name': 'Rumus', 'parent_id': tmpl.id, 'typical_months': 2})
        self.env['hr.appraisal.goal.template'].create({'name': 'Pivot', 'parent_id': tmpl.id, 'typical_months': 2})
        wiz = self.env['hr.appraisal.goal.assign'].create({
            'template_ids': [(6, 0, tmpl.ids)], 'employee_ids': [(6, 0, self.employee.ids)]})
        wiz.action_assign()
        parent = self.env['hr.appraisal.goal'].search([('employee_id', '=', self.employee.id), ('name', '=', 'Kuasai Excel')])
        self.assertEqual(len(parent.child_ids), 2)
        self.assertEqual(parent.manager_id, self.manager)
        self.assertEqual(parent.deadline, fields.Date.context_today(parent) + relativedelta(months=4))
        parent.child_ids[0].progress = '100'
        self.assertEqual(parent.progress_value, 50)
        self.assertFalse(parent.done)
        with self.assertRaises(UserError):
            parent.progress = '25'
        parent.child_ids[1].progress = '100'
        self.assertTrue(parent.done)
        goal = self.env['hr.appraisal.goal'].create({'name': 'Mandiri', 'employee_id': self.employee.id})
        goal.action_mark_done()
        self.assertEqual(goal.progress_value, 100)
        new_t = goal.action_save_as_template()
        self.assertEqual(self.env['hr.appraisal.goal.template'].browse(new_t).name, 'Mandiri')

    def test_12_recommend_goal_from_skill(self):
        a = self._appraisal()
        a.action_confirm()
        a.skill_ids.action_recommend_goal()
        self.assertTrue(a.skill_ids.goal_id)
        self.assertIn('Excel AP', a.skill_ids.goal_id.name)

    def test_13_feedback_360(self):
        a = self._appraisal()
        survey = self.env['survey.survey'].create({'title': 'Survei 360 AP'})
        partner = self.env['res.partner'].create({'name': 'Kolega AP', 'email': 'kolega_ap@example.com'})
        wiz = self.env['hr.appraisal.feedback.wizard'].create({
            'appraisal_id': a.id, 'survey_id': survey.id, 'partner_ids': [(6, 0, partner.ids)], 'subject': 'Mohon umpan balik'})
        with self.assertRaises(UserError):
            wiz.action_send()          # masih draft
        a.action_confirm()
        with self.assertRaises(UserError):
            wiz.action_send()          # 360 belum aktif
        a.company_id.appraisal_360 = True
        wiz.action_send()
        self.assertEqual(a.feedback_total, 1)
        self.assertEqual(a.feedback_done, 0)
        answer = a.feedback_ids
        self.assertEqual(answer.partner_id, partner)
        self.assertTrue(answer.deadline)
        answer.action_resend_appraisal_feedback()
        self.assertTrue(a.action_view_feedback()['domain'])

    def test_14_settings_save(self):
        wiz = self.env['hr.appraisal.settings'].create({})
        self.assertEqual(wiz.plan_first, 6)
        wiz.write({'plan_first': 3, 'plan_second': 4, 'plan_every': 9, 'auto': False, 'feedback_360': True})
        wiz.action_save()
        c = self.env.company
        self.assertEqual((c.appraisal_plan_first, c.appraisal_plan_second, c.appraisal_plan_every), (3, 4, 9))
        self.assertTrue(c.appraisal_360)
        self.assertFalse(c.appraisal_auto)

    def test_15_meeting_and_email_actions(self):
        a = self._appraisal()
        ctx = a.action_schedule_meeting()['context']
        self.assertIn('Staf AP', ctx['default_name'])
        self.assertTrue(ctx['default_partner_ids'])
        self.assertEqual(a.action_send_by_email()['res_model'], 'mail.compose.message')

    def test_16_views_load_for_plain_employee(self):
        for model, modes in (('hr.appraisal', ['form', 'list', 'kanban', 'search']), ('hr.appraisal.goal', ['form', 'list', 'search'])):
            views = self.env[model].with_user(self.emp_user).get_views([(False, m) for m in modes])
            self.assertTrue(views['views'])
        a = self._appraisal()
        a.action_confirm()
        data = a.with_user(self.emp_user).web_read({'employee_id': {}, 'state': {}, 'note_id': {}, 'skill_ids': {'fields': {'skill_id': {}}}})
        self.assertEqual(data[0]['state'], 'pending')
        self.assertFalse(data[0]['note_id'])
        self.assertTrue(self.env['hr.appraisal'].with_user(self.emp_user).search([]))
        goal = self.env['hr.appraisal.goal'].with_user(self.emp_user).create({'name': 'Sasaran saya', 'employee_id': self.employee.id})
        goal.progress = '50'
        self.assertEqual(goal.progress_value, 50)
