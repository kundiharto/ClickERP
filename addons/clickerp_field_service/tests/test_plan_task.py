from datetime import datetime

from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

VISIT = 'clickerp_field_service.activity_fsm_visit'


@tagged('post_install', '-at_install', 'clickerp_field_service')
class TestPlanFieldTask(TransactionCase):
    """Tugas lapangan dari tiket langsung punya teknisi dan jadwal; agen tiket tidak otomatis menjadi pelaksana."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env.ref('clickerp_field_service.project_fsm')
        cls.project.write({'fsm_worksheet_template_id': False, 'fsm_require_signature': False, 'fsm_track_stock': False, 'privacy_visibility': 'employees'})
        cls.agent = new_test_user(cls.env, 'fsm_agen', 'base.group_user,clickerp_helpdesk.group_helpdesk_user,project.group_project_user')
        cls.tech = new_test_user(cls.env, 'fsm_teknisi', 'base.group_user,project.group_project_user', name='Teknisi Uji', tz='Asia/Jakarta')
        cls.customer = cls.env['res.partner'].create({'name': 'PT Pelanggan Lapangan', 'is_company': True})
        cls.site = cls.env['res.partner'].create({'name': 'Lokasi Pabrik', 'parent_id': cls.customer.id})
        cls.team = cls.env['clickerp.helpdesk.team'].search([], limit=1)

    def _ticket(self, partner=None):
        return self.env['clickerp.helpdesk.ticket'].create({'name': 'Alat mati', 'team_id': self.team.id, 'partner_id': (partner or self.customer).id, 'user_id': self.agent.id})

    def _wizard(self, ticket):
        action = ticket.with_user(self.agent).action_plan_fsm_task()
        return self.env[action['res_model']].with_user(self.agent).browse(action['res_id'])

    def test_technician_schedule_and_single_activity(self):
        ticket = self._ticket()
        wizard = self._wizard(ticket)
        self.assertFalse(wizard.user_id, 'belum ada riwayat, jadi tidak menebak')
        with Form(wizard) as form:
            form.user_id = self.tech
            form.start = datetime(2041, 3, 4, 18, 0)     # 5 Maret pukul 01.00 WIB
            self.assertEqual(form.end, datetime(2041, 3, 4, 20, 0))
        wizard.action_create_task()
        task = ticket.fsm_task_id
        self.assertEqual((task.user_ids, task.fsm_start, task.fsm_end), (self.tech, datetime(2041, 3, 4, 18, 0), datetime(2041, 3, 4, 20, 0)))
        visit = task.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(VISIT))
        self.assertEqual((len(visit), visit.user_id, str(visit.date_deadline)), (1, self.tech, '2041-03-05'))
        self.assertEqual(len(task.activity_ids), 1)
        with self.assertRaises(UserError):
            ticket.action_plan_fsm_task()
        task.with_user(self.tech).action_fsm_validate()
        self.assertFalse(task.activity_ids, 'aktivitas ikut selesai')

    def test_last_technician_of_the_customer_is_suggested(self):
        self.env['project.task'].create({'name': 'Kunjungan lama', 'project_id': self.project.id, 'partner_id': self.site.id, 'user_ids': [(6, 0, self.tech.ids)]})
        wizard = self._wizard(self._ticket())
        self.assertEqual(wizard.user_id, self.tech)
        self.assertIn('Kunjungan lama', wizard.suggestion)
        self.tech.active = False
        self.assertFalse(self._wizard(self._ticket()).user_id, 'teknisi yang sudah keluar tidak diusulkan')

    def test_without_technician(self):
        ticket = self._ticket()
        self._wizard(ticket).action_create_task()
        self.assertFalse(ticket.fsm_task_id.user_ids, 'agen tiket tidak menjadi pelaksana')
        self.assertFalse(ticket.fsm_task_id.activity_ids)
