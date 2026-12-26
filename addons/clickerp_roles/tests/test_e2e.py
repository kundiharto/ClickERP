"""Uji alur end-to-end lintas modul (gelombang 6 audit): satu proses bisnis menembus banyak modul."""
from datetime import date, timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

D = date(2033, 3, 10)


class E2ECase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        cls.approver = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Approver E2E', 'login': 'approver_e2e', 'email': 'a2e@example.com', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        cls.env.ref('clickerp_roles.category_transaction').approver_ids = [(0, 0, {'user_id': cls.approver.id, 'required': True})]

    def _approve(self, record):
        request = self.env['clickerp.approval.request'].browse(record.action_request_approval()['res_id'])
        request.with_user(self.approver).action_approve()
        record.invalidate_recordset()
        self.assertEqual(record._approval_state(), 'approved')
        return request


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestProcureToPay(E2ECase):

    def test_purchase_with_approvals_to_bank_batch(self):
        if not self.bank:
            self.skipTest('Tidak ada jurnal bank')
        self.bank.bank_account_id = self.env['res.partner.bank'].create({
            'account_number': '9990001999', 'partner_id': self.company.partner_id.id, 'bank_name': 'Bank Uji', 'bank_bic': 'BUJIIDJA'})
        vendor = self.env['res.partner'].create({'name': 'Pemasok E2E'})
        self.env['res.partner.bank'].create({'account_number': '5550009999', 'partner_id': vendor.id, 'bank_name': 'Bank Uji'})
        product = self.env['product.product'].create({'name': 'Barang E2E', 'type': 'consu', 'standard_price': 10000, 'purchase_method': 'purchase'})
        self.env.ref('clickerp_roles.gate_purchase').active = True
        self.env.ref('clickerp_roles.gate_batch').active = True

        # 1. pembelian dijaga persetujuan
        po = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [(0, 0, {
            'product_id': product.id, 'product_qty': 10, 'price_unit': 10000, 'name': 'x', 'tax_ids': [(5,)]})]})
        with self.assertRaises(UserError):
            po.button_confirm()
        self._approve(po)
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

        # 2. tagihan vendor dari PO, diposting, dibayar
        po.action_create_invoice()
        bill = po.invoice_ids
        self.assertEqual(len(bill), 1)
        bill.invoice_date = D
        bill.action_post()
        self.assertEqual(bill.amount_total, 100000)
        wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create(
            {'payment_date': D, 'amount': bill.amount_total, 'journal_id': self.bank.id})
        payments = wiz._create_payments()
        self.assertEqual(bill.payment_state, 'paid')

        # 3. batch pembayaran dijaga persetujuan sebelum file bank dibuat
        batch = self.env['account.batch.payment'].browse(payments.action_clickerp_create_batch()['res_id'])
        with self.assertRaises(UserError):
            batch.validate_batch()               # validasi membuat file bank → ikut dijaga
        with self.assertRaises(UserError):
            batch.action_generate_file()
        self._approve(batch)
        batch.validate_batch()
        batch.action_generate_file()
        self.assertTrue(batch.export_file or batch.state in ('sent', 'draft'))

        # 4. dokumen: lampiran PO terarsip di folder Pembelian
        att = self.env['ir.attachment'].create({'name': 'po-e2e.pdf', 'raw': b'x', 'res_model': 'purchase.order', 'res_id': po.id})
        doc = self.env['clickerp.documents.document'].search([('source_attachment_id', '=', att.id)])
        self.assertEqual(doc.folder_id, self.env.ref('clickerp_documents.folder_purchase'))

    def test_approver_sees_the_account_that_will_be_paid(self):
        """Rekening yang baru diisi di kontak ikut terbaca penyetuju, bukan menyusul sesudah batch-nya disetujui."""
        if not self.bank:
            self.skipTest('Tidak ada jurnal bank')
        self.bank.bank_account_id = self.env['res.partner.bank'].create({
            'account_number': '9990001888', 'partner_id': self.company.partner_id.id, 'bank_name': 'Bank Uji', 'bank_bic': 'BUJIIDJA'})
        self.env.ref('clickerp_roles.gate_batch').active = True
        vendor = self.env['res.partner'].create({'name': 'Pemasok Rekening Menyusul'})
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': vendor.id, 'invoice_date': D, 'date': D, 'invoice_line_ids': [
            (0, 0, {'name': 'Jasa', 'quantity': 1, 'price_unit': 250000, 'tax_ids': [(5,)]})]})
        bill.action_post()
        payment = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create(
            {'payment_date': D, 'amount': bill.amount_total, 'journal_id': self.bank.id})._create_payments()
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        with self.assertRaisesRegex(UserError, 'Pemasok Rekening Menyusul'), self.cr.savepoint():
            batch.action_request_approval()
        account = self.env['res.partner.bank'].create({'account_number': '88800012', 'partner_id': vendor.id, 'bank_name': 'Bank Uji'})
        request = self._approve(batch)
        self.assertEqual(payment.partner_bank_id, account)
        self.assertIn('88800012', str(request.record_snapshot))
        batch.validate_batch()
        self.assertEqual(batch.state, 'sent')


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSupportToCash(E2ECase):

    def test_ticket_to_field_task_to_paid_invoice(self):
        plan = self.env['account.analytic.plan'].search([], limit=1) or self.env['account.analytic.plan'].create({'name': 'Plan E2E'})
        analytic = self.env['account.analytic.account'].create({'name': 'Analitik E2E', 'plan_id': plan.id})
        project = self.env.ref('clickerp_field_service.project_fsm')
        labor = self.env['product.product'].create({'name': 'Jasa E2E', 'type': 'service', 'lst_price': 200000, 'sale_ok': True, 'invoice_policy': 'order'})
        part = self.env['product.product'].create({'name': 'Suku Cadang E2E', 'type': 'consu', 'lst_price': 50000, 'sale_ok': True, 'invoice_policy': 'order'})
        project.write({'account_id': analytic.id, 'fsm_labor_product_id': labor.id, 'fsm_confirm_order': True, 'fsm_track_stock': True})
        worker = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Teknisi E2E', 'login': 'teknisi_e2e', 'group_ids': [(6, 0, [self.env.ref('clickerp_roles.role_service').id])]})
        self.env['hr.employee'].create({'name': 'Teknisi E2E', 'user_id': worker.id})
        customer = self.env['res.partner']._clickerp_find_or_create('pelanggan.e2e@example.com', 'Pelanggan E2E', street='Jl. Uji 1', city='Bandung')

        # 1. pelanggan membuka tiket lewat jalur layanan kontak yang sama (tanpa duplikasi)
        self.assertEqual(self.env['res.partner']._clickerp_find_or_create('PELANGGAN.E2E@example.com'), customer)
        team = self.env.ref('clickerp_helpdesk.team_support')
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'AC tidak dingin', 'team_id': team.id, 'partner_id': customer.id})
        att = self.env['ir.attachment'].create({'name': 'foto-ac.jpg', 'raw': b'x', 'res_model': ticket._name, 'res_id': ticket.id})
        self.assertTrue(self.env['clickerp.documents.document'].search([('source_attachment_id', '=', att.id)]), 'lampiran tiket → Dokumen')

        # 2. tiket → tugas lapangan yang terjadwal di Planning
        task = self.env['project.task'].browse(ticket.action_create_fsm_task()['res_id'])
        self.assertTrue(task.is_fsm)
        task.write({'user_ids': [(6, 0, worker.ids)]})
        start = fields.Datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=3)
        task.write({'fsm_start': start, 'fsm_end': start + timedelta(hours=2)})
        task.action_schedule_planning()
        self.assertEqual(len(task.fsm_slot_ids), 1)

        # 3. kerja lapangan: timer, material, lembar kerja, validasi
        for line in task.fsm_worksheet_id.line_ids.filtered('required'):
            line.value = 'Selesai' if line.kind == 'select' else 'Freon diisi ulang'
        task.write({'fsm_material_ids': [(0, 0, {'product_id': part.id, 'quantity': 2})]})
        t = task.with_user(worker)
        t.action_fsm_timer_start()
        t.fsm_time_ids.start = fields.Datetime.now() - timedelta(hours=2)
        t.action_fsm_timer_stop()
        task.action_fsm_validate()
        self.assertEqual(task.state, '1_done')
        self.assertTrue(task.fsm_picking_id)
        self.assertTrue(self.env['account.analytic.line'].search_count([('account_id', '=', analytic.id)]))
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', ticket._name), ('res_id', '=', ticket.id), ('body', 'ilike', 'selesai')]))

        # 4. pesanan → faktur → pembayaran
        order = self.env['sale.order'].browse(task.action_fsm_create_invoice()['res_id'])
        self.assertEqual(order.state, 'sale')
        invoice = order._create_invoices()
        invoice.invoice_date = D
        invoice.action_post()
        self.assertEqual(invoice.partner_id, customer)
        self.assertEqual(invoice.amount_total, order.amount_total)
        if self.bank:
            wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=invoice.ids).create(
                {'payment_date': D, 'amount': invoice.amount_total, 'journal_id': self.bank.id})
            wiz._create_payments()
            self.assertEqual(invoice.payment_state, 'paid')

        # 5. faktur terarsip otomatis di Dokumen (Keuangan)
        att2 = self.env['ir.attachment'].create({'name': 'faktur-e2e.pdf', 'raw': b'x', 'res_model': 'account.move', 'res_id': invoice.id})
        doc = self.env['clickerp.documents.document'].search([('source_attachment_id', '=', att2.id)])
        self.assertEqual(doc.folder_id.parent_id, self.env.ref('clickerp_documents.folder_finance'))

        # 6. tutup tiket → peristiwa Pemasaran untuk survei kepuasan
        partner_model = self.env['ir.model']._get('res.partner')
        campaign = self.env['marketing.campaign'].create({'name': 'Survei E2E', 'model_id': partner_model.id, 'trigger_type': 'event', 'event_type': 'ticket_closed'})
        self.env['marketing.activity'].create({'campaign_id': campaign.id, 'name': 'Catat', 'activity_type': 'log_note', 'note_body': 'x'})
        campaign.action_start()
        ticket.action_close()
        self.assertEqual(campaign.participant_ids.res_id, customer.id)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestHireToPay(E2ECase):

    def test_payroll_with_approval_to_salary_batch(self):
        if not self.bank:
            self.skipTest('Tidak ada jurnal bank')
        st = self.env.ref('clickerp_payroll.structure_type_employee')
        calendar = self.env['resource.calendar'].create({
            'name': 'Kalender E2E', 'attendance_ids': [Command.create({'dayofweek': str(i), 'hour_from': 8, 'hour_to': 12}) for i in range(5)] +
                                                       [Command.create({'dayofweek': str(i), 'hour_from': 13, 'hour_to': 17}) for i in range(5)]})
        employee = self.env['hr.employee'].create({
            'name': 'Pegawai E2E', 'contract_date_start': date(2037, 1, 1), 'wage': 7000000, 'structure_type_id': st.id,
            'resource_calendar_id': calendar.id, 'work_email': 'pegawai.e2e@example.com'})
        run = self.env['hr.payslip.run'].create({'name': 'Gaji E2E'})
        slip = self.env['hr.payslip'].create({'employee_id': employee.id, 'date_from': date(2037, 1, 1), 'date_to': date(2037, 1, 31),
                                              'struct_id': st.default_struct_id.id, 'payslip_run_id': run.id})
        slip.action_compute_sheet()
        self.env.ref('clickerp_roles.gate_payslip_run').active = True

        with self.assertRaises(UserError):
            run.action_validate()                       # dijaga persetujuan
        self._approve(run)
        run.action_validate()
        self.assertEqual(slip.state, 'validated')
        batch = self.env['account.batch.payment'].browse(run.action_create_payment_batch()['res_id'])
        self.assertEqual(batch.payment_ids.partner_id, employee.work_contact_id)
        self.assertEqual(abs(batch.amount), slip.net_wage)
        # slip menjadi dasar insight "belum dibayar" dan tetap bisa ditandai dibayar
        slip.action_payslip_done()
        self.assertEqual(slip.state, 'paid')
        att = self.env['ir.attachment'].create({'name': 'slip.pdf', 'raw': b'x', 'res_model': 'hr.payslip', 'res_id': slip.id})
        doc = self.env['clickerp.documents.document'].search([('source_attachment_id', '=', att.id)])
        self.assertEqual(doc.folder_id.name, employee.name)
        self.assertEqual(doc.folder_id.parent_id, self.env.ref('clickerp_documents.folder_hr'))
