import base64
import io

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfWriter


def make_pdf(pages=1):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=300, height=400)
    buf = io.BytesIO()
    writer.write(buf)
    return base64.b64encode(buf.getvalue()).decode()


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.approver = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Approver Gerbang', 'login': 'approver_gate', 'email': 'ag@example.com',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        cls.category = cls.env.ref('clickerp_roles.category_transaction')
        cls.category.approver_ids = [(0, 0, {'user_id': cls.approver.id, 'required': True})]

    def _gate(self, xmlid, **vals):
        gate = self.env.ref(xmlid)
        gate.write(dict({'active': True}, **vals))
        return gate


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPartnerService(TransactionCase):

    def test_find_or_create_is_idempotent_and_normalized(self):
        Partner = self.env['res.partner']
        first = Partner._clickerp_find_or_create('Budi.Santoso@Example.com', 'Budi')
        again = Partner._clickerp_find_or_create('  budi.santoso@example.com ', 'Nama Lain')
        spaced = Partner._clickerp_find_or_create('"Budi S" <BUDI.SANTOSO@example.com>', 'Lain Lagi')
        self.assertEqual(first, again)
        self.assertEqual(first, spaced)
        self.assertEqual(Partner.search_count([('email_normalized', '=', 'budi.santoso@example.com')]), 1)
        self.assertFalse(Partner._clickerp_find_or_create('', ''))
        named = Partner._clickerp_find_or_create(False, 'Tanpa Email')
        self.assertEqual(named.name, 'Tanpa Email')

    def test_helpdesk_and_appointment_do_not_duplicate_contacts(self):
        Partner = self.env['res.partner']
        existing = Partner.create({'name': 'Pelanggan Lama', 'email': 'lama@example.com'})
        team = self.env.ref('clickerp_helpdesk.team_support')
        from odoo.addons.clickerp_helpdesk.controllers.main import HelpdeskController  # noqa: F401  (jalur diuji lewat layanan)
        self.assertEqual(Partner._clickerp_find_or_create('LAMA@example.com', 'Nama Berbeda'), existing)
        self.assertTrue(team)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestApprovalGate(Common):

    def _po(self, amount_qty=2):
        vendor = self.env['res.partner'].create({'name': 'Vendor Gerbang'})
        product = self.env['product.product'].create({'name': 'Barang Gerbang', 'type': 'consu', 'standard_price': 1000})
        return self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [(0, 0, {
            'product_id': product.id, 'product_qty': amount_qty, 'price_unit': 50000, 'name': 'x'})]})

    def test_01_gate_inactive_by_default(self):
        po = self._po()
        self.assertFalse(po._approval_required())
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

    def test_02_purchase_blocked_until_approved(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        self.assertTrue(po._approval_required())
        with self.assertRaises(UserError):
            po.button_confirm()
        self.assertEqual(po.approval_status, 'none')
        action = po.action_request_approval()
        request = self.env['clickerp.approval.request'].browse(action['res_id'])
        self.assertEqual((request.res_model, request.res_id, request.state), ('purchase.order', po.id, 'pending'))
        self.assertEqual(request.amount, po.amount_total)
        po.invalidate_recordset()
        self.assertEqual(po.approval_status, 'pending')
        with self.assertRaises(UserError):
            po.button_confirm()
        with self.assertRaises(UserError):
            po.action_request_approval()  # sudah menunggu
        self.assertEqual(request.action_open_linked()['res_id'], po.id)
        request.with_user(self.approver).action_approve()
        po.invalidate_recordset()
        self.assertEqual(po.approval_status, 'approved')
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', 'purchase.order'), ('res_id', '=', po.id), ('body', 'ilike', 'disetujui')]))
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

    def test_attachments_follow_to_request(self):
        """ZF-034: berkas pada transaksi terbawa, sehingga aturan "dokumen wajib" terpenuhi tanpa unggah ulang."""
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        po._approval_gate().category_id.has_document = 'required'
        self.env['ir.attachment'].create({'name': 'penawaran.txt', 'res_model': po._name, 'res_id': po.id, 'raw': b'x'})
        request = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        self.assertEqual((request.state, request.attachment_count), ('pending', 1))

    def _from_list(self, records):
        """Seperti memilih beberapa baris, lalu Tindakan ▸ Minta Persetujuan."""
        action = self.env.ref('clickerp_roles.action_server_request_approval_po')
        return action.with_context(active_model=records._name, active_ids=records.ids, active_id=records[:1].id).run()

    def test_list_action_handles_every_selected_row(self):
        self._gate('clickerp_roles.gate_purchase', min_amount=500000)
        first, second, waiting = self._po(20), self._po(20), self._po(20)
        small = self._po(2)
        waiting.action_request_approval()
        result = self._from_list(first | second | waiting | small)
        self.assertEqual([r._approval_state() for r in (first, second, waiting, small)], ['pending', 'pending', 'pending', 'none'])
        self.assertEqual([len(r._approval_requests()) for r in (first, second, waiting)], [1, 1, 1])
        message = result['params']['message']
        self.assertEqual(result['tag'], 'display_notification')
        self.assertIn('2 permintaan', message)
        self.assertIn(waiting.name, message)
        self.assertIn(small.name, message)
        self.assertNotIn(first.name, message)

    def test_list_action_with_one_row_opens_the_request(self):
        self._gate('clickerp_roles.gate_purchase')
        self.assertEqual(self._from_list(self._po())['res_model'], 'clickerp.approval.request')

    def test_list_action_explains_when_nothing_can_be_sent(self):
        with self.assertRaisesRegex(UserError, 'gerbang'):
            self._from_list(self._po() | self._po())

    def test_every_list_action_covers_all_rows(self):
        for name in ('po', 'batch', 'run', 'eco'):
            self.assertNotIn('[:1]', self.env.ref(f'clickerp_roles.action_server_request_approval_{name}').code, name)

    def test_03_refusal_allows_new_request(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        request = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        request.with_user(self.approver).action_refuse('Belum lengkap')
        self.assertEqual(po._approval_state(), 'refused')
        with self.assertRaises(UserError):
            po.button_confirm()
        again = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        self.assertNotEqual(again, request)

    def test_04_minimum_amount(self):
        self._gate('clickerp_roles.gate_purchase', min_amount=500000)
        small = self._po(amount_qty=2)   # ±115.000 (termasuk pajak)
        small.button_confirm()
        self.assertEqual(small.state, 'purchase')
        big = self._po(amount_qty=20)    # ±1.150.000
        with self.assertRaises(UserError):
            big.button_confirm()

    def _foreign(self, rate=0.0001):
        """Mata uang uji. Bawaannya 1 satuan bernilai 10.000 mata uang perusahaan."""
        currency = self.env['res.currency'].create({'name': 'XUJ', 'symbol': 'XUJ'})
        if rate:
            self.env['res.currency.rate'].create({'currency_id': currency.id, 'rate': rate, 'name': '2020-01-01', 'company_id': self.env.company.id})
        return currency

    def test_foreign_currency_is_converted_before_the_limit(self):
        """Batas ditulis dalam mata uang perusahaan, jadi PO valuta asing dikonversi dulu."""
        self._gate('clickerp_roles.gate_purchase', min_amount=500000)
        po = self._po()
        po.currency_id = self._foreign()
        po.order_line.write({'price_unit': 100, 'tax_ids': [(5, 0, 0)]})  # 200 XUJ = 2.000.000
        self.assertEqual(po.amount_total, 200)
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            po.button_confirm()
        request = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        self.assertAlmostEqual(request.amount, 2000000, msg='penyetuju melihat nilainya dalam mata uang perusahaan')
        small = self._po()
        small.currency_id = po.currency_id
        small.order_line.write({'price_unit': 10, 'tax_ids': [(5, 0, 0)]})  # 20 XUJ = 200.000
        small.button_confirm()
        self.assertEqual(small.state, 'purchase')

    def test_foreign_currency_without_rate_needs_approval(self):
        """Tanpa kurs nilainya tidak diketahui, jadi tidak boleh dianggap kecil."""
        self._gate('clickerp_roles.gate_purchase', min_amount=500000)
        po = self._po()
        po.currency_id = self._foreign(rate=None)
        po.order_line.write({'price_unit': 1, 'tax_ids': [(5, 0, 0)]})
        self.assertTrue(po._approval_required())

    def test_batch_with_foreign_payments_is_converted(self):
        self._gate('clickerp_roles.gate_batch', min_amount=500000)
        journal = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        method = journal.outbound_payment_method_line_ids[:1]
        partner, foreign = self.env['res.partner'].create({'name': 'Vendor Batch Uji'}), self._foreign()
        payments = self.env['account.payment'].create([{
            'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': partner.id, 'amount': amount, 'currency_id': foreign.id,
            'journal_id': journal.id, 'payment_method_line_id': method.id} for amount in (60, 1)])
        batch = self.env['account.batch.payment'].create({
            'batch_type': 'outbound', 'journal_id': journal.id, 'payment_method_line_id': method.id, 'payment_ids': [(6, 0, payments.ids)]})
        self.assertAlmostEqual(batch._approval_amount(batch._approval_gate()), 610000)
        self.assertTrue(batch._approval_required())

    def test_05_gate_without_rule_and_missing_approvers(self):
        po = self._po()
        with self.assertRaises(UserError):
            po.action_request_approval()  # gerbang nonaktif
        self._gate('clickerp_roles.gate_purchase')
        self.category.approver_ids.unlink()
        self.category.invalidate_recordset()
        with self.assertRaises(UserError):
            po.action_request_approval()  # kategori tanpa approver
        with self.assertRaises(Exception):
            self.env['clickerp.approval.gate'].create({'model_id': self.env.ref('purchase.model_purchase_order').id,
                                                       'category_id': self.category.id, 'amount_field': 'tidak_ada'})

    def test_06_other_adopters_are_guarded(self):
        self._gate('clickerp_roles.gate_payslip_run')
        run = self.env['hr.payslip.run'].create({'name': 'Run Gerbang'})
        with self.assertRaises(UserError) as ctx:
            run.action_validate()
        self.assertIn('persetujuan', str(ctx.exception))
        self.assertTrue(hasattr(self.env['account.batch.payment'], '_approval_check'))
        self.assertTrue(hasattr(self.env['clickerp.eco'], '_approval_check'))

    # ------------------------------------------------------------------ isi berubah setelah diajukan atau disetujui
    def _ask(self, record):
        return self.env['clickerp.approval.request'].browse(record.action_request_approval()['res_id'])

    def _approved(self, record):
        request = self._ask(record)
        request.with_user(self.approver).action_approve()
        record.invalidate_recordset()
        self.assertEqual(record.approval_status, 'approved')
        return request

    def test_07_purchase_total_rises_after_approval(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        first = self._approved(po)
        po.order_line.price_unit = 90000
        po.invalidate_recordset()
        self.assertEqual(po.approval_status, 'none')
        self.assertRegex(po.approval_note, 'total naik dari .+ menjadi .+')
        with self.assertRaisesRegex(UserError, 'total naik dari'):
            po.button_confirm()
        second = self._ask(po)
        self.assertNotEqual(first, second)
        self.assertIn('total naik dari', second.reason)
        second.with_user(self.approver).action_approve()
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

    def test_08_purchase_harmless_changes_keep_the_approval(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        self._approved(po)
        po.order_line.write({'price_unit': 40000, 'product_qty': 1})
        po.write({'note': 'Kirim pagi', 'partner_ref': 'V-1'})
        self.assertFalse(po.approval_note)
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

    def test_09_purchase_other_vendor_item_or_currency_needs_approval(self):
        self._gate('clickerp_roles.gate_purchase')
        other = self._po()
        for change, text in ((lambda po: po.write({'partner_id': other.partner_id.id}), 'kontak berganti'),
                             (lambda po: po.order_line.write({'product_id': other.order_line.product_id.id, 'price_unit': 10}), 'isi baru'),
                             (lambda po: po.write({'currency_id': self._foreign().id}), 'mata uang berganti')):
            po = self._po()
            self._approved(po)
            change(po)
            with self.assertRaisesRegex(UserError, text):
                po.button_confirm()

    def test_10_change_while_waiting(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        request = self._ask(po)
        po.order_line.price_unit = 90000
        with self.assertRaisesRegex(UserError, 'berubah sejak diajukan'), self.cr.savepoint():
            request.with_user(self.approver).action_approve()
        again = self._ask(po)
        self.assertEqual((request.state, again.state), ('cancel', 'pending'), 'yang lama ditutup, jadi penyetuju hanya melihat satu')
        self.assertFalse(request.activity_ids)

    def test_11_approved_content_cannot_be_rewritten(self):
        self._gate('clickerp_roles.gate_purchase')
        request = self._approved(self._po())
        with self.assertRaises(AccessError):
            request.with_user(self.approver).write({'record_snapshot': False})
        with self.assertRaises(AccessError):
            self.env['clickerp.approval.request'].with_user(self.approver).create({'category_id': self.category.id, 'record_snapshot': {}})

    def test_12_request_from_before_the_update_still_counts(self):
        self._gate('clickerp_roles.gate_purchase')
        po = self._po()
        self._approved(po).sudo().record_snapshot = False
        po.order_line.price_unit = 90000
        self.assertEqual(po._approval_state(), 'approved')

    def test_13_batch_payment_changes_after_approval(self):
        self._gate('clickerp_roles.gate_batch')
        journal = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        method = journal.outbound_payment_method_line_ids[:1]
        partner = self.env['res.partner'].create({'name': 'Penerima Uji'})
        bank = self.env['res.partner.bank'].create({'account_number': 'UJI-001', 'partner_id': partner.id})
        pay = lambda amount: self.env['account.payment'].create({
            'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': partner.id, 'amount': amount, 'journal_id': journal.id,
            'payment_method_line_id': method.id, 'partner_bank_id': bank.id})
        batch = self.env['account.batch.payment'].create({
            'batch_type': 'outbound', 'journal_id': journal.id, 'payment_method_line_id': method.id, 'payment_ids': [(6, 0, pay(1000).ids)]})
        self._approved(batch)
        batch._approval_check()
        extra = pay(500)
        batch.payment_ids = [(4, extra.id)]
        with self.assertRaisesRegex(UserError, 'total naik dari'):
            batch.action_generate_file()
        batch.payment_ids = [(3, extra.id)]
        batch._approval_check()
        batch.payment_ids.partner_bank_id = self.env['res.partner.bank'].create({'account_number': 'UJI-002', 'partner_id': partner.id})
        with self.assertRaisesRegex(UserError, 'isi baru: .*UJI-002'):
            batch.action_generate_file()

    def test_13b_batch_without_a_bank_file_is_guarded_too(self):
        """Tanpa format file pun batchnya menjadi Dikirim, jadi gerbangnya diperiksa saat divalidasi."""
        self._gate('clickerp_roles.gate_batch')
        journal = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        partner = self.env['res.partner'].create({'name': 'Penerima Tanpa File'})
        self.env['res.partner.bank'].create({'account_number': 'UJI-003', 'partner_id': partner.id})

        def batch(kind):
            method = journal[f'{kind}_payment_method_line_ids'][:1]
            payment = self.env['account.payment'].create({
                'payment_type': kind, 'partner_type': 'supplier' if kind == 'outbound' else 'customer', 'partner_id': partner.id, 'amount': 1000,
                'journal_id': journal.id, 'payment_method_line_id': method.id})
            payment.action_post()
            return self.env['account.batch.payment'].create({
                'batch_type': kind, 'journal_id': journal.id, 'payment_method_line_id': method.id, 'export_format': False, 'payment_ids': [(6, 0, payment.ids)]})
        outbound, inbound = batch('outbound'), batch('inbound')
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            outbound.validate_batch()
        self.assertEqual(outbound.state, 'draft')
        self._approved(outbound)
        outbound.validate_batch()
        inbound.validate_batch()    # uang masuk tidak dijaga gerbang
        self.assertEqual((outbound.state, inbound.state), ('sent', 'sent'))

    def test_14_pay_run_changes_after_approval(self):
        self._gate('clickerp_roles.gate_payslip_run')
        structure = self.env.ref('clickerp_payroll.structure_type_employee')
        employee = self.env['hr.employee'].create({'name': 'Karyawan Gerbang', 'contract_date_start': '2037-01-01', 'wage': 5000000, 'structure_type_id': structure.id})
        run = self.env['hr.payslip.run'].create({'name': 'Run Uji', 'date_start': '2037-01-01', 'date_end': '2037-01-31', 'struct_id': structure.default_struct_id.id})
        slip = self.env['hr.payslip'].create({'employee_id': employee.id, 'date_from': '2037-01-01', 'date_to': '2037-01-31', 'payslip_run_id': run.id,
                                              'struct_id': structure.default_struct_id.id})
        slip.action_compute_sheet()
        self._approved(run)
        employee.wage = 6000000
        slip.action_compute_sheet()
        with self.assertRaisesRegex(UserError, 'total naik dari'):
            run.action_validate()
        self._ask(run).with_user(self.approver).action_approve()
        run.action_validate()
        self.assertEqual(run.state, 'validated')

    def _buyer(self):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pembeli Gerbang', 'login': 'pembeli_gate', 'email': 'pg@example.com', 'group_ids': [(6, 0, [self.env.ref('clickerp_roles.role_supply').id])]})

    def test_15_requester_cannot_open_the_gate(self):
        self._gate('clickerp_roles.gate_purchase')
        buyer = self._buyer()
        po = self._po().with_user(buyer)
        request = self._ask(po).with_user(buyer)
        self.assertEqual((request.create_uid, request.request_owner_id, request.state), (buyer, buyer, 'pending'))
        line = request.sudo().approver_ids.with_user(buyer)
        for record, vals in ((request, {'state': 'approved'}), (line, {'status': 'approved'}), (line, {'user_id': buyer.id})):
            with self.subTest(vals=vals), self.assertRaises(AccessError):
                record.write(vals)
        loose = self.env['clickerp.approval.category'].create({'name': 'Longgar', 'approver_ids': [(0, 0, {'user_id': buyer.id})]})
        with self.assertRaises(AccessError):
            self.env['clickerp.approval.request'].with_user(buyer).create({'category_id': loose.id, 'res_model': po._name, 'res_id': po.id})
        with self.assertRaises(UserError):
            po.button_confirm()
        request.with_user(self.approver).action_approve()
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')

    def test_16_request_ignores_defaults_from_the_client(self):
        self._gate('clickerp_roles.gate_purchase')
        buyer = self._buyer()
        po = self._po().with_user(buyer).with_context(default_state='approved', default_status='approved', default_approver_ids=[(0, 0, {'user_id': buyer.id})])
        request = self._ask(po).sudo()
        self.assertEqual((request.state, request.approver_ids.user_id, request.approver_ids.status), ('pending', self.approver, 'pending'))

    def test_17_approver_asking_goes_to_the_superior(self):
        """Penyetuju yang mengajukan order pembeliannya sendiri: atasannya yang memutuskan, juga bila permintaan lama dikirim ulang."""
        self._gate('clickerp_roles.gate_purchase')
        buyer = self._buyer()
        self.category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': buyer.id, 'required': True})]
        po = self._po().with_user(buyer)
        request = self._ask(po).with_user(buyer)
        self.assertEqual(request.sudo().approver_ids.user_id, buyer, 'belum punya atasan')
        request.action_refuse('Belum lengkap')
        head = self.env['hr.employee'].create({'name': 'Atasan', 'user_id': self.approver.id})
        self.env['hr.employee'].create({'name': 'Pembeli', 'user_id': buyer.id, 'parent_id': head.id})
        request.action_draft()
        request.action_confirm()
        self.assertEqual(request.sudo().approver_ids.user_id, self.approver)
        with self.assertRaises(UserError):
            request.action_approve()
        with self.assertRaises(UserError):
            po.button_confirm()
        request.with_user(self.approver).action_approve()
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSignMixin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan TTD', 'email': 'ttd@example.com'})
        role = cls.env.ref('clickerp_sign.role_party1')
        cls.template = cls.env['clickerp.sign.template'].create({
            'name': 'Persetujuan Penawaran', 'datas': make_pdf(),
            'item_ids': [(0, 0, {'name': 'TTD', 'type': 'signature', 'role_id': role.id, 'page': 1, 'pos_x': 10, 'pos_y': 80, 'width': 30, 'height': 10})]})
        cls.png = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='

    def _flow(self, record):
        action = record.action_request_signature()
        wiz = self.env[action['res_model']].browse(action['res_id'])
        self.assertEqual(wiz.res_model, record._name)
        self.assertEqual(wiz.res_id, record.id)
        wiz.template_id = self.template
        wiz._onchange_template_id()
        if not wiz.line_ids[:1].partner_id:
            wiz.line_ids[:1].partner_id = self.customer
        res = wiz.action_send()
        request = self.env['clickerp.sign.request'].browse(res['res_id'])
        signer = request.signer_ids
        signer.submit({str(i.id): self.png for i in self.template.item_ids})
        return request

    def test_01_sale_order_signature_and_callback(self):
        order = self.env['sale.order'].create({'partner_id': self.customer.id})
        request = self._flow(order)
        self.assertEqual(request.state, 'signed')
        self.assertEqual(request.signer_ids.partner_id, self.customer, 'penandatangan diambil dari pelanggan pesanan')
        order.invalidate_recordset()
        self.assertEqual(order.sign_request_count, 1)
        self.assertEqual(order.state, 'draft', 'konfirmasi otomatis nonaktif secara bawaan')
        self.assertTrue(self.env['mail.message'].search_count([('model', '=', 'sale.order'), ('res_id', '=', order.id), ('body', 'ilike', 'ditandatangani')]))
        self.assertEqual(order.action_open_sign_requests()['domain'], [('res_model', '=', 'sale.order'), ('res_id', '=', order.id)])

    def test_02_auto_confirm_on_signed(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_sign.confirm_order_on_signed', True)
        product = self.env['product.product'].create({'name': 'Produk TTD', 'type': 'consu', 'list_price': 10})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 1})]})
        self._flow(order)
        self.assertEqual(order.state, 'sale')

    def test_03_partner_employee_task(self):
        self._flow(self.customer)
        employee = self.env['hr.employee'].create({'name': 'Pegawai TTD', 'work_email': 'pegawai@example.com'})
        self.assertTrue(employee.sudo().work_contact_id)
        self._flow(employee)
        project = self.env['project.project'].create({'name': 'Proyek TTD', 'partner_id': self.customer.id})
        task = self.env['project.task'].create({'name': 'Tugas TTD', 'project_id': project.id, 'partner_id': self.customer.id})
        self._flow(task)

    def _from_list(self, xmlid, records):
        """Menu Tindakan ▸ Minta Tanda Tangan pada baris-baris yang dicentang di daftar."""
        action = self.env.ref(xmlid).with_context(active_model=records._name, active_ids=records.ids, active_id=records[:1].id).run()
        wizard = self.env[action['res_model']].browse(action['res_id'])
        wizard.template_id = self.template
        wizard._onchange_template_id()
        return wizard

    def test_03b_every_selected_row_gets_its_own_request(self):
        partners = self.customer | self.env['res.partner'].create([{'name': f'Pelanggan TTD {n}', 'email': f'ttd{n}@example.com'} for n in (2, 3)])
        orders = self.env['sale.order'].create([{'partner_id': partner.id} for partner in partners])
        wizard = self._from_list('clickerp_roles.action_server_sign_order', orders)
        self.assertEqual(wizard.record_count, 3)
        self.assertFalse(wizard.line_ids.partner_id, 'kosong: diisi dari kontak tiap dokumen')
        result = wizard.action_send()
        requests = self.env['clickerp.sign.request'].search([('res_model', '=', 'sale.order'), ('res_id', 'in', orders.ids)])
        self.assertEqual({(r.res_id, r.signer_ids.partner_id, r.name, r.state) for r in requests}, {(o.id, o.partner_id, o.display_name, 'sent') for o in orders})
        self.assertEqual(set(self.env[result['res_model']].search(result['domain']).ids), set(requests.ids))

    def test_03c_rows_without_contact_are_named_and_nothing_is_sent(self):
        good = self.env['project.task'].create({'name': 'Tugas Lengkap', 'partner_id': self.customer.id})
        bad = self.env['project.task'].create({'name': 'Tugas Tanpa Kontak'})
        no_mail = self.env['project.task'].create({'name': 'Tugas Tanpa Email', 'partner_id': self.env['res.partner'].create({'name': 'Tanpa Surel'}).id})
        wizard = self._from_list('clickerp_roles.action_server_sign_task', good | bad | no_mail)
        with self.assertRaises(UserError) as caught:
            wizard.action_send()
        self.assertIn('Tugas Tanpa Kontak', str(caught.exception))
        self.assertIn('Tugas Tanpa Email', str(caught.exception))
        self.assertNotIn('Tugas Lengkap', str(caught.exception))
        self.assertFalse(self.env['clickerp.sign.request'].search_count([('res_model', '=', 'project.task'), ('res_id', 'in', (good | bad | no_mail).ids)]))

    def test_03d_one_selected_row_stays_as_before(self):
        order = self.env['sale.order'].create({'partner_id': self.customer.id})
        wizard = self._from_list('clickerp_roles.action_server_sign_order', order)
        self.assertEqual((wizard.record_count, wizard.res_id, wizard.name, wizard.line_ids.partner_id), (1, order.id, order.display_name, self.customer))
        self.assertEqual(self.env['clickerp.sign.request'].browse(wizard.action_send()['res_id']).res_id, order.id)

    def test_04_requires_sign_group_and_template(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Tanpa Sign', 'login': 'tanpa_sign', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('sales_team.group_sale_salesman').id])]})
        order = self.env['sale.order'].create({'partner_id': self.customer.id})
        with self.assertRaises(UserError):
            order.with_user(user).action_request_signature()
        wiz = self.env['clickerp.sign.send.wizard'].with_context(default_res_model='sale.order', default_res_id=order.id).create({})
        with self.assertRaises(UserError):
            wiz.action_send()  # templat belum dipilih


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCentralizationAndActions(TransactionCase):

    def test_01_new_attachments_become_documents(self):
        Doc = self.env['clickerp.documents.document']
        partner = self.env['res.partner'].create({'name': 'Pelanggan Sentral', 'email': 'sentral@example.com'})
        lead = self.env['crm.lead'].create({'name': 'Lead Sentral'})
        project = self.env['project.project'].create({'name': 'Proyek Sentral'})
        task = self.env['project.task'].create({'name': 'Tugas Sentral', 'project_id': project.id})
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Tiket Sentral', 'partner_id': partner.id,
                                                              'team_id': self.env.ref('clickerp_helpdesk.team_support').id})
        for record in (lead, task, ticket):
            att = self.env['ir.attachment'].create({'name': 'bukti.txt', 'raw': b'x', 'res_model': record._name, 'res_id': record.id})
            doc = Doc.search([('source_attachment_id', '=', att.id)])
            self.assertEqual(len(doc), 1, record._name)
        sub = Doc.search([('res_model', '=', 'project.task'), ('res_id', '=', task.id)]).folder_id
        self.assertEqual(sub.name, 'Proyek Sentral')
        self.assertEqual(sub.parent_id, self.env.ref('clickerp_roles.folder_service'))

    def test_02_central_rules_registered(self):
        models = set(self.env['clickerp.documents.central'].search([]).mapped('res_model'))
        expected = {'account.move', 'hr.employee', 'sale.order', 'purchase.order', 'crm.lead', 'project.task',
                    'clickerp.helpdesk.ticket', 'hr.payslip', 'hr.appraisal', 'clickerp.eco', 'clickerp.quality.alert'}
        self.assertTrue(expected <= models, expected - models)

    def test_03_server_actions_are_bound(self):
        names = {}
        for action in self.env['ir.actions.server'].search([('binding_model_id', '!=', False)]):
            names.setdefault(action.binding_model_id.model, set()).add(action.name)
        for model in ('purchase.order', 'account.batch.payment', 'hr.payslip.run', 'clickerp.eco'):
            self.assertIn('Minta Persetujuan', names.get(model, ()), model)
        for model in ('sale.order', 'hr.employee', 'res.partner', 'project.task'):
            self.assertIn('Minta Tanda Tangan', names.get(model, ()), model)
