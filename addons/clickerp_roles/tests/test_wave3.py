from datetime import date, datetime, timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


def next_monday(days_ahead=10):
    d = fields.Date.context_today(None) if False else date.today() + timedelta(days=days_ahead)
    return d + timedelta(days=(7 - d.weekday()) % 7)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPlanningIntegration(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Host Planning', 'login': 'host_plan', 'email': 'hp@example.com', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        cls.employee = cls.env['hr.employee'].create({'name': 'Host Planning', 'user_id': cls.user.id})
        cls.monday = next_monday()

    def _shift(self, hour_utc, hours=8, state='published'):
        start = datetime.combine(self.monday, datetime.min.time()) + timedelta(hours=hour_utc)
        slot = self.env['clickerp.planning.slot'].create({
            'resource_id': self.employee.resource_id.id, 'start_datetime': start, 'end_datetime': start + timedelta(hours=hours),
            'role_id': self.env.ref('clickerp_planning.role_general').id})
        if state == 'published':
            slot.action_publish()
        return slot

    def _leave_type(self):
        WorkType = self.env['hr.work.entry.type']
        found = WorkType.search([('requires_allocation', '=', False), ('time_off_selectable', '=', True)], limit=1)
        return found or WorkType.create({'name': 'Cuti Uji', 'code': 'CUTIUJI', 'requires_allocation': False, 'time_off_selectable': True})

    def test_01_employee_form_shows_planning_fields(self):
        arch = self.env['hr.employee'].get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('planning_role_ids', arch)

    def test_02_approved_leave_opens_overlapping_shifts(self):
        slot = self._shift(2)
        other = self._shift(2, state='draft') if False else None
        leave_type = self._leave_type()
        leave = self.env['hr.leave'].with_context(mail_notrack=True, leave_skip_state_check=True).create({
            'employee_id': self.employee.id, 'work_entry_type_id': leave_type.id,
            'request_date_from': self.monday, 'request_date_to': self.monday})
        leave.sudo().write({'state': 'validate'})
        self.assertFalse(slot.resource_id, 'shift menjadi terbuka karena cuti')
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', slot._name), ('res_id', '=', slot.id), ('body', 'ilike', 'cuti')]))
        self.assertTrue(slot.is_open)

    def test_03_leave_can_keep_shifts_with_note_only(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_planning.leave_opens_shifts', False)
        slot = self._shift(2)
        leave_type = self._leave_type()
        leave = self.env['hr.leave'].with_context(mail_notrack=True, leave_skip_state_check=True).create({
            'employee_id': self.employee.id, 'work_entry_type_id': leave_type.id,
            'request_date_from': self.monday, 'request_date_to': self.monday})
        leave.sudo().write({'state': 'validate'})
        self.assertEqual(slot.resource_id, self.employee.resource_id)

    def test_04_appointment_respects_planning(self):
        slot_start = datetime.combine(self.monday, datetime.min.time()) + timedelta(hours=2)   # 09:00 WIB
        self._shift(2, hours=3)                                                              # 09:00–12:00 WIB
        appt = self.env['clickerp.appointment.type'].create({
            'name': 'Uji Planning', 'published': True, 'duration': 1, 'slot_interval': 1, 'tz': 'Asia/Jakarta',
            'user_ids': [(6, 0, self.user.ids)], 'max_schedule_days': 60, 'min_schedule_hours': 1,
            'slot_ids': [(0, 0, {'weekday': '0', 'start_hour': 8, 'end_hour': 14})]})
        hours = lambda: sorted(s['start'][11:13] for s in appt.get_slots(self.monday, self.monday))
        appt.planning_mode = 'none'
        self.assertEqual(len(hours()), 6)
        appt.planning_mode = 'in_shift'
        self.assertEqual(hours(), ['02', '03', '04'])           # 09, 10, 11 WIB
        appt.planning_mode = 'out_of_shift'
        self.assertEqual(hours(), ['01', '05', '06'])           # 08, 12, 13 WIB
        arch = self.env['clickerp.appointment.type'].get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('planning_mode', arch)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestFieldServiceIntegration(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        plan = cls.env['account.analytic.plan'].search([], limit=1) or cls.env['account.analytic.plan'].create({'name': 'Plan Uji'})
        cls.analytic = cls.env['account.analytic.account'].create({'name': 'Analitik FSM', 'plan_id': plan.id})
        cls.project = cls.env['project.project'].create({
            'name': 'FSM Terintegrasi', 'is_fsm': True, 'account_id': cls.analytic.id, 'fsm_confirm_order': True, 'fsm_track_stock': True})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan FSM', 'email': 'fsm@example.com'})
        cls.worker = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Teknisi Integrasi', 'login': 'teknisi_int', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.env.ref('project.group_project_user').id])]})
        cls.env['hr.employee'].create({'name': 'Teknisi Integrasi', 'user_id': cls.worker.id})
        cls.part = cls.env['product.product'].create({'name': 'Suku Cadang Uji', 'type': 'consu', 'lst_price': 25000, 'sale_ok': True})
        cls.labor = cls.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'lst_price': 100000, 'sale_ok': True})
        cls.project.fsm_labor_product_id = cls.labor

    def test_01_hours_to_analytic_stock_and_order(self):
        task = self.env['project.task'].create({'name': 'Servis Terpadu', 'project_id': self.project.id, 'partner_id': self.customer.id,
                                                'user_ids': [(6, 0, self.worker.ids)]})
        task.fsm_worksheet_id.line_ids.filtered(lambda l: l.kind == 'select').value = 'Selesai'
        for line in task.fsm_worksheet_id.line_ids.filtered(lambda l: l.required and l.kind != 'select'):
            line.value = 'Selesai dikerjakan'
        task.write({'fsm_material_ids': [(0, 0, {'product_id': self.part.id, 'quantity': 2})]})
        t = task.with_user(self.worker)
        t.action_fsm_timer_start()
        t.fsm_time_ids.start = fields.Datetime.now() - timedelta(hours=1.5)
        t.action_fsm_timer_stop()
        lines = self.env['account.analytic.line'].search([('account_id', '=', self.analytic.id)])
        self.assertEqual(len(lines), 1)
        self.assertAlmostEqual(lines.unit_amount, 1.5, delta=0.05)
        task.action_fsm_validate()
        self.assertTrue(task.fsm_picking_id, 'material tercatat di stok')
        self.assertEqual(task.fsm_picking_id.move_ids.product_uom_qty, 2)
        self.assertIn(task.fsm_picking_id.state, ('confirmed', 'assigned', 'waiting'))
        res = task.action_fsm_create_invoice()
        order = self.env['sale.order'].browse(res['res_id'])
        self.assertEqual(order.state, 'sale', 'pesanan dikonfirmasi otomatis')
        self.assertEqual(order.partner_id, self.customer)

    def test_02_options_off_keep_previous_behavior(self):
        self.project.write({'fsm_confirm_order': False, 'fsm_track_stock': False, 'account_id': False})
        task = self.env['project.task'].create({'name': 'Tanpa Opsi', 'project_id': self.project.id, 'partner_id': self.customer.id})
        for line in task.fsm_worksheet_id.line_ids.filtered('required'):
            line.value = 'Selesai' if line.kind == 'select' else 'ok'
        task.write({'fsm_material_ids': [(0, 0, {'product_id': self.part.id, 'quantity': 1})]})
        task.fsm_time_ids = [(0, 0, {'user_id': self.worker.id, 'start': fields.Datetime.now() - timedelta(hours=1), 'stop': fields.Datetime.now()})]
        task.action_fsm_validate()
        self.assertFalse(task.fsm_picking_id)
        order = self.env['sale.order'].browse(task.action_fsm_create_invoice()['res_id'])
        self.assertEqual(order.state, 'draft')


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPayrollToBatch(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        st = cls.env.ref('clickerp_payroll.structure_type_employee')
        cls.struct = st.default_struct_id
        calendar = cls.env['resource.calendar'].create({
            'name': 'Tes 5 hari', 'attendance_ids': [Command.create({'dayofweek': str(i), 'hour_from': 8, 'hour_to': 12}) for i in range(5)] +
                                                      [Command.create({'dayofweek': str(i), 'hour_from': 13, 'hour_to': 17}) for i in range(5)]})
        cls.emp = cls.env['hr.employee'].create({'name': 'Pegawai Gaji', 'contract_date_start': date(2037, 1, 1), 'wage': 6000000,
                                                 'structure_type_id': st.id, 'resource_calendar_id': calendar.id, 'work_email': 'gaji@example.com'})
        cls.payrun = cls.env['hr.payslip.run'].create({'name': 'Gaji Januari 2037'})
        cls.slip = cls.env['hr.payslip'].create({'employee_id': cls.emp.id, 'date_from': date(2037, 1, 1), 'date_to': date(2037, 1, 31),
                                                 'struct_id': cls.struct.id, 'payslip_run_id': cls.payrun.id})
        cls.slip.action_compute_sheet()

    def test_01_batch_created_from_validated_slips(self):
        self.payrun.action_validate()
        self.assertEqual(self.slip.state, 'validated')
        bank = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        if not bank:
            self.skipTest('Tidak ada jurnal bank pada database uji')
        res = self.payrun.action_create_payment_batch()
        batch = self.env['account.batch.payment'].browse(res['res_id'])
        self.assertEqual(self.payrun.payment_batch_id, batch)
        self.assertEqual(len(batch.payment_ids), 1)
        payment = batch.payment_ids
        self.assertEqual(payment.amount, self.slip.net_wage)
        self.assertEqual(payment.partner_id, self.emp.work_contact_id)
        self.assertEqual(self.slip.payment_id, payment)
        with self.assertRaises(UserError):
            self.payrun.action_create_payment_batch()  # tidak ganda

    def test_02_requires_validated_slips_and_manager(self):
        with self.assertRaises(UserError):
            self.payrun.action_create_payment_batch()   # belum divalidasi
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Petugas Gaji', 'login': 'petugas_gaji', 'group_ids': [(6, 0, [self.env.ref('clickerp_roles.role_hr').id])]})
        self.payrun.action_validate()
        with self.assertRaises(UserError):
            self.payrun.with_user(user).action_create_payment_batch()  # hanya Administrator Payroll

    def _correct(self, wage):
        self.emp.wage = wage
        self.env['hr.payslip.correction.wizard'].create({'payslip_ids': [Command.set(self.slip.ids)]}).action_correct()
        run = self.env['hr.payslip'].search([('refund_of_id', '=', self.slip.id)]).payslip_run_id
        run.slip_ids.filtered(lambda s: s.state == 'draft').action_validate()
        return run

    def test_03_batch_of_a_correction_pays_the_net_amount(self):
        self.slip.action_validate()
        self.slip.action_payslip_done()
        paid = self.slip.net_wage
        run = self._correct(7000000)
        new = run.slip_ids.filtered(lambda s: not s.refund_of_id)
        self.assertGreater(new.net_wage, paid)
        batch = self.env['account.batch.payment'].browse(run.action_create_payment_batch()['res_id'])
        self.assertEqual(batch.payment_ids.mapped('amount'), [new.net_wage - paid])
        self.assertEqual(run.slip_ids.payment_id, batch.payment_ids)

    def test_04_overpaid_correction_has_no_batch(self):
        self.slip.action_validate()
        self.slip.action_payslip_done()
        run = self._correct(5000000)
        with self.assertRaisesRegex(UserError, 'Pegawai Gaji'):
            run.action_create_payment_batch()

    def test_05_slip_already_in_a_batch_counts_as_transferred(self):
        self.slip.action_validate()
        self.payrun.action_create_payment_batch()
        first = self.slip.net_wage
        run = self._correct(7000000)
        batch = self.env['account.batch.payment'].browse(run.action_create_payment_batch()['res_id'])
        self.assertEqual(sum(batch.payment_ids.mapped('amount')), sum(run.slip_ids.mapped('net_wage')))
        self.assertLess(batch.payment_ids.amount, first)
