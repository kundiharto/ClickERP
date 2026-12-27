from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

DONE = 'clickerp_field_service.activity_fsm_finished'


@tagged('post_install', '-at_install', 'clickerp_field_service', 'fsm_worksheet')
class TestWorksheet(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Lapangan', 'email': 'p@example.com'})
        cls.agent = new_test_user(cls.env, 'agen_fsm', 'base.group_user,clickerp_helpdesk.group_helpdesk_user')
        cls.worker = new_test_user(cls.env, 'teknisi_ws', 'base.group_user,project.group_project_user')
        cls.template = cls.env['clickerp.fsm.worksheet.template'].create({'name': 'Kalibrasi Lapangan', 'line_ids': [
            (0, 0, {'name': 'Catatan', 'kind': 'text'}), (0, 0, {'name': 'Tekanan', 'kind': 'number', 'required': True}), (0, 0, {'name': 'Aman', 'kind': 'checkbox', 'required': True}),
            (0, 0, {'name': 'Hasil', 'kind': 'select', 'options': 'Baik, Rusak'}), (0, 0, {'name': 'Kunjungan berikutnya', 'kind': 'date'})]})
        cls.project = cls.env['project.project'].create({'name': 'Lapangan Uji', 'is_fsm': True, 'fsm_worksheet_template_id': cls.template.id, 'privacy_visibility': 'employees'})
        cls.team = cls.env['clickerp.helpdesk.team'].search([], limit=1)
        cls.ticket = cls.env['clickerp.helpdesk.ticket'].create({'name': 'Alat tidak stabil', 'team_id': cls.team.id, 'partner_id': cls.customer.id, 'user_id': cls.agent.id})
        cls.task = cls.env['project.task'].create({'name': 'Kunjungan', 'project_id': cls.project.id, 'partner_id': cls.customer.id, 'user_ids': cls.worker.ids})
        cls.ticket.fsm_task_id = cls.task

    def line(self, name):
        return self.task.fsm_worksheet_line_ids.filtered(lambda l: l.name == name).with_user(self.worker)

    def finish(self):
        self.line('Tekanan').value = '10,5'
        self.line('Aman').value = 'Tidak'
        self.task.with_user(self.worker).action_fsm_validate()

    def activities(self):
        return self.ticket.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(DONE))

    def test_values_are_checked_and_uniform(self):
        for name, good, stored in (('Tekanan', ' 10,5 ', '10,5'), ('Tekanan', '1.250,75', '1.250,75'), ('Tekanan', '-3.2', '-3.2'), ('Aman', 'ya', 'Ya'), ('Aman', 'False', 'Tidak'),
                                   ('Hasil', 'Rusak', 'Rusak'), ('Kunjungan berikutnya', '05/03/2035', '2035-03-05')):
            self.line(name).value = good
            self.assertEqual(self.line(name).value, stored)
        self.assertEqual(self.line('Kunjungan berikutnya').display_value, '05/03/2035')
        for name, bad in (('Tekanan', 'nan'), ('Tekanan', '10 bar'), ('Tekanan', '1,2,3'), ('Aman', 'mungkin'), ('Hasil', 'baik'), ('Kunjungan berikutnya', '31/02/2035')):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.line(name).value = bad
        with self.assertRaises(ValidationError):
            self.template.line_ids[3].options = ' , '

    def test_answer_no_counts_as_answered(self):
        self.line('Tekanan').value = '10'
        with self.assertRaisesRegex(UserError, 'Aman'):
            self.task.with_user(self.worker).action_fsm_validate()
        self.finish()
        self.assertEqual(self.task.state, '1_done')

    def test_finished_worksheet_is_locked(self):
        self.finish()
        with self.assertRaises(UserError):
            self.line('Tekanan').value = '9'
        self.task.state = '01_in_progress'
        self.line('Tekanan').value = '9'

    def test_ticket_is_handed_back_once(self):
        self.finish()
        self.assertEqual((self.activities().user_id, len(self.activities())), (self.agent, 1))
        first = self.ticket.fsm_report_id
        self.assertTrue(first)
        self.task.state = '01_in_progress'
        self.assertFalse(self.ticket.fsm_done)
        self.finish()
        self.assertEqual((len(self.activities()), self.ticket.fsm_report_id), (1, first))
        self.assertEqual(self.env['ir.attachment'].search_count([('res_model', '=', self.ticket._name), ('res_id', '=', self.ticket.id)]), 1)
        self.assertFalse(self.ticket.closed, 'tiket tetap ditutup agen, bukan otomatis')

    def test_agent_sends_and_closes(self):
        self.finish()
        ticket = self.ticket.with_user(self.agent)
        self.assertTrue(ticket.fsm_done)
        mails = self.env['mail.mail'].search_count([])
        action = ticket.action_send_fsm_report()
        self.assertEqual(self.env['mail.mail'].search_count([]), mails, 'membuka draf belum mengirim apa pun')
        draft = self.env[action['res_model']].with_user(self.agent).with_context(action['context']).create({})
        self.assertEqual((draft.attachment_ids, draft.partner_ids), (self.ticket.fsm_report_id, self.customer))
        ticket.action_close()
        self.assertTrue(ticket.closed)
        self.assertFalse(self.activities())

    def test_no_report_before_done(self):
        with self.assertRaises(UserError):
            self.ticket.action_send_fsm_report()
