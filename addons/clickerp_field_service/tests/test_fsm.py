from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_field_service')
class TestFieldService(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env.ref('clickerp_field_service.project_fsm')
        template = cls.env['clickerp.fsm.worksheet.template'].create({'name': 'Servis Uji', 'line_ids': [
            (0, 0, {'name': 'Kondisi awal', 'kind': 'text'}), (0, 0, {'name': 'Pekerjaan', 'kind': 'text', 'required': True}),
            (0, 0, {'name': 'Hasil', 'kind': 'select', 'options': 'Selesai, Perlu tindak lanjut', 'required': True})]})
        # Tugas dari tiket memakai proyek yang terakhir dipakai timnya, jadi semua proyek lapangan disamakan.
        (cls.project | cls.env['project.project'].search([('is_fsm', '=', True)])).write({'fsm_require_signature': False, 'fsm_worksheet_template_id': template.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Lapangan', 'street': 'Jl. Merdeka 1', 'city': 'Bandung', 'email': 'p@example.com'})
        cls.worker = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Teknisi Lapangan', 'login': 'teknisi_fsm', 'email': 't@example.com',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.env.ref('project.group_project_user').id])]})
        cls.employee = cls.env['hr.employee'].create({'name': 'Teknisi', 'user_id': cls.worker.id})
        cls.product = cls.env['product.product'].create({'name': 'Suku Cadang', 'type': 'consu', 'lst_price': 50000, 'sale_ok': True})
        cls.labor = cls.env['product.product'].create({'name': 'Jasa Teknisi', 'type': 'service', 'lst_price': 100000, 'sale_ok': True})

    def _task(self, **kw):
        vals = {'name': 'Servis AC', 'project_id': self.project.id, 'partner_id': self.customer.id, 'user_ids': [(6, 0, self.worker.ids)]}
        vals.update(kw)
        return self.env['project.task'].create(vals)

    def _fill(self, task):
        for line in task.fsm_worksheet_id.line_ids:
            line.value = 'Selesai' if line.kind == 'select' else 'Sudah dikerjakan'

    def test_01_task_defaults_and_worksheet(self):
        t = self._task()
        self.assertTrue(t.is_fsm)
        self.assertEqual(len(t.fsm_worksheet_id.line_ids), 3)
        self.assertEqual(t.fsm_address, 'Jl. Merdeka 1, Bandung')
        self.assertIn('destination=Jl.+Merdeka+1%2C+Bandung', t.fsm_navigation_url)
        self.customer.write({'partner_latitude': -6.9, 'partner_longitude': 107.6})
        t.invalidate_recordset()
        self.assertIn('-6.9%2C107.6', t.fsm_navigation_url)
        self.assertEqual(t.action_fsm_navigate()['type'], 'ir.actions.act_url')
        plain = self.env['project.task'].create({'name': 'Biasa', 'project_id': self.env['project.project'].create({'name': 'Proyek Biasa'}).id})
        self.assertFalse(plain.is_fsm)
        self.assertFalse(plain.fsm_worksheet_id)

    def test_02_timer(self):
        t = self._task()
        t = t.with_user(self.worker)
        t.action_fsm_timer_start()
        self.assertTrue(t.fsm_timer_running)
        with self.assertRaises(UserError):
            t.action_fsm_timer_start()
        t.fsm_time_ids.start = fields.Datetime.now() - timedelta(hours=2)
        t.action_fsm_timer_stop()
        self.assertFalse(t.fsm_timer_running)
        self.assertAlmostEqual(t.fsm_hours, 2.0, delta=0.05)
        with self.assertRaises(UserError):
            t.action_fsm_timer_stop()

    def test_03_validate_requirements(self):
        self.project.fsm_require_signature = True
        t = self._task()
        with self.assertRaises(UserError):
            t.action_fsm_validate()  # tanda tangan wajib
        t.action_fsm_sign('c2lnbmF0dXJl', 'Bu Sari')
        with self.assertRaises(UserError):
            t.action_fsm_validate()  # lembar kerja wajib belum terisi
        self._fill(t)
        t.action_fsm_timer_start()
        t.action_fsm_validate()
        self.assertEqual(t.state, '1_done')
        self.assertTrue(t.fsm_done_date)
        self.assertFalse(t.fsm_timer_running, 'timer dihentikan saat validasi')
        with self.assertRaises(UserError):
            t.action_fsm_validate()
        with self.assertRaises(UserError):
            t.write({'fsm_material_ids': [(0, 0, {'product_id': self.product.id})]})
        self.project.fsm_require_signature = False

    def test_04_sign_validation(self):
        t = self._task()
        with self.assertRaises(UserError):
            t.action_fsm_sign(False, 'X')
        with self.assertRaises(UserError):
            t.action_fsm_sign('c2ln', '  ')

    def test_05_materials_and_invoice(self):
        self.project.fsm_labor_product_id = self.labor
        t = self._task()
        t.write({'fsm_material_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 2})]})
        self.assertEqual(t.fsm_material_ids.price_unit, 50000)
        self.assertEqual(t.fsm_material_total, 100000)
        with self.assertRaises(ValidationError):
            t.write({'fsm_material_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 0})]})
        t.fsm_time_ids = [(0, 0, {'user_id': self.worker.id, 'start': fields.Datetime.now() - timedelta(hours=1, minutes=10), 'stop': fields.Datetime.now()})]
        res = t.action_fsm_create_invoice()
        order = self.env['sale.order'].browse(res['res_id'])
        self.assertEqual(len(order.order_line), 2)
        labor_line = order.order_line.filtered(lambda l: l.product_id == self.labor)
        self.assertEqual(labor_line.product_uom_qty, 1.25, 'jam dibulatkan ke atas per 15 menit')
        self.assertEqual(order.partner_id, self.customer)
        with self.assertRaises(UserError):
            t.action_fsm_create_invoice()
        empty = self._task(name='Kosong')
        with self.assertRaises(UserError):
            empty.action_fsm_create_invoice()

    def test_06_schedule_and_planning(self):
        t = self._task()
        with self.assertRaises(UserError):
            t.action_schedule_planning()
        start = fields.Datetime.now().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=5)
        t.write({'fsm_start': start, 'fsm_end': start + timedelta(hours=2)})
        with self.assertRaises(ValidationError):
            t.fsm_end = start - timedelta(hours=1)
        t.action_schedule_planning()
        slot = t.fsm_slot_ids
        self.assertEqual(len(slot), 1)
        self.assertEqual(slot.employee_id, self.employee)
        t.action_schedule_planning()
        self.assertEqual(len(t.fsm_slot_ids), 1, 'idempoten')

    def test_07_helpdesk_ticket_to_task(self):
        team = self.env['clickerp.helpdesk.team'].search([], limit=1)
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'AC bocor', 'team_id': team.id, 'partner_id': self.customer.id})
        res = ticket.action_create_fsm_task()
        task = self.env['project.task'].browse(res['res_id'])
        self.assertTrue(task.is_fsm)
        self.assertEqual(ticket.fsm_task_id, task)
        self.assertEqual(task.partner_id, self.customer)
        with self.assertRaises(UserError):
            ticket.action_create_fsm_task()
        self._fill(task)
        task.action_fsm_validate()
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', ticket._name), ('res_id', '=', ticket.id), ('body', 'ilike', 'selesai')]))

    def test_08_report_and_views(self):
        t = self._task()
        html, _kind = self.env['ir.actions.report']._render_qweb_html('clickerp_field_service.action_report_fsm', t.ids)
        self.assertIn(b'Servis AC', html)
        self.env['project.task'].get_views([(False, v) for v in ('form', 'list', 'calendar', 'search')])
        for model, views in (('project.project', ['form', 'list']), ('clickerp.fsm.worksheet.template', ['form', 'list']),
                             ('clickerp.fsm.worksheet', ['form']), ('clickerp.helpdesk.ticket', ['form'])):
            self.env[model].get_views([(False, v) for v in views])

    def test_09_worksheet_validation(self):
        t = self._task()
        select = t.fsm_worksheet_id.line_ids.filtered(lambda l: l.kind == 'select')
        with self.assertRaises(ValidationError):
            select.value = 'Ngawur'
        t.fsm_worksheet_id.line_ids[0].kind = 'number'
        with self.assertRaises(ValidationError):
            t.fsm_worksheet_id.line_ids[0].value = 'abc'
