from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from .common import J, ControlCommon


@tagged('post_install', '-at_install', 'clickerp_finance_control')
class TestPayment(ControlCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.control.write({'payment_on': True, 'payment_min': 10 * J})

    # ------------------------------------------------------------------ dari tagihan
    def test_01_below_the_limit_runs_as_usual(self):
        bill = self.bill(9 * J)
        payment = self.pay(bill)
        self.assertIn(payment.state, ('paid', 'reconciled'))
        self.assertFalse(bill.amount_residual or payment._approval_requests())

    def test_02_at_the_limit_waits_as_a_draft(self):
        bill = self.bill(10 * J)
        action = self.register(bill).action_create_payments()
        payment = self.env['account.payment'].browse(action['res_id'])
        self.assertEqual((payment.state, bill.amount_residual, bill.payment_state), ('draft', 10 * J, 'not_paid'))
        self.assertFalse(payment.move_id.filtered(lambda move: move.state == 'posted'))
        request = payment._approval_requests()
        self.assertEqual((len(request), request.state, request.request_owner_id), (1, 'pending', self.payer), 'diajukan sendiri, tanpa klik tambahan')
        self.assertRegex(request.name, 'Pembayaran ke Pemasok Satu, .*10.000.000')
        for text in (bill.name, 'Pemasok Satu', '7770000', self.bank.name):
            self.assertIn(text, request.reason)
        self.assertIn('Jangan ditransfer dulu', payment.with_user(self.payer).approval_wait)
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            payment.action_post()
        self.approve(payment)
        self.assertEqual((payment.state, bill.amount_residual), ('draft', 10 * J), 'uangnya belum dicatat keluar sebelum benar-benar ditransfer')
        self.assertIn('Lakukan transfernya', payment.with_user(self.payer).approval_wait)
        self.assertEqual(payment.activity_ids.user_id, self.payer)
        payment.with_user(self.payer).action_post()
        self.assertFalse(bill.amount_residual or payment.approval_line_ids or payment.activity_ids)
        self.assertIn(payment.state, ('paid', 'reconciled'))

    def test_03_refused(self):
        bill = self.bill(10 * J)
        payment = self.pay(bill)
        self.refuse(payment)
        with self.assertRaises(UserError):
            payment.action_post()
        self.assertEqual(self.pay(bill, amount=4 * J).amount, 4 * J, 'tagihannya bisa dibayar dengan cara lain')
        payment.action_cancel()
        self.assertEqual(payment.state, 'canceled')

    def test_04_waiting_bill_is_not_paid_twice(self):
        bill = self.bill(12 * J)
        payment = self.pay(bill)
        with self.assertRaisesRegex(UserError, 'sudah punya pembayaran'):
            self.pay(bill, amount=2 * J)
        self.approve(payment)
        with self.assertRaisesRegex(UserError, 'sudah punya pembayaran'):
            self.pay(bill)
        payment.action_cancel()
        self.assertTrue(self.pay(bill))

    def test_05_bill_settled_elsewhere_in_the_meantime(self):
        bill = self.bill(12 * J)
        payment = self.pay(bill)
        self.approve(payment)
        refund = self.bill(12 * J, move_type='in_refund')
        (bill.line_ids | refund.line_ids).filtered(lambda line: line.account_type == 'liability_payable').reconcile()
        with self.assertRaisesRegex(UserError, 'berkurang sejak pembayaran ini dibuat'):
            payment.action_post()

    def test_06_partial_and_write_off(self):
        bill = self.bill(12 * J)
        payment = self.pay(bill, amount=11 * J, payment_difference_handling='reconcile', writeoff_account_id=self.income.id, writeoff_label='Potongan')
        self.assertEqual((payment.state, bill.amount_residual), ('draft', 12 * J))
        self.assertNotIn('posted', payment.move_id.mapped('state'))
        with self.assertRaises(UserError):
            payment.move_id.action_post()
        self.approve(payment)
        payment.action_post()
        self.assertFalse(bill.amount_residual)
        self.assertEqual(-sum(payment.move_id.line_ids.filtered(lambda line: line.account_id == self.income).mapped('balance')), 1 * J)
        half = self.bill(30 * J)
        payment = self.pay(half, amount=20 * J)
        self.approve(payment)
        payment.action_post()
        self.assertEqual(half.amount_residual, 10 * J)

    def test_07_customers_paying_us_are_untouched(self):
        invoice = self.bill(90 * J, move_type='out_invoice')
        payment = self.pay(invoice)
        self.assertFalse(invoice.amount_residual or payment.approval_needed)

    # ------------------------------------------------------------------ jalan lain untuk mencatat uang keluar
    def test_10_every_way_out_is_guarded(self):
        ways = {
            'tombol': lambda p: p.action_post(),
            'status': lambda p: p.write({'state': 'paid'}),
            'selesai': lambda p: p.write({'state': 'reconciled'}),
            'langsung selesai': lambda p: self.direct(50 * J, state='paid').action_post(),
            'nilai menyusul': lambda p: self.direct(1 * J).write({'state': 'paid', 'amount': 50 * J}),
            'status jurnalnya': lambda p: self.direct(50 * J, write_off_line_vals=[]).move_id.write({'state': 'posted'}),
            'jurnalnya': lambda p: self.env['account.payment'].with_user(self.payer).create({
                'payment_type': 'outbound', 'partner_id': self.vendor.id, 'amount': 50 * J, 'journal_id': self.bank.id, 'write_off_line_vals': []}).move_id.action_post(),
            'context': lambda p: p.with_context(payment_covered=True).action_post(),
        }
        for name, way in ways.items():
            with self.subTest(name), self.assertRaisesRegex(UserError, 'memerlukan persetujuan'), self.cr.savepoint():
                way(self.direct(50 * J))

    def test_11_changed_after_approval(self):
        changes = {
            'nilai': {'amount': 60 * J},
            'penerima': {'partner_id': self.other.id},
            'rekening': {'partner_bank_id': self.env['res.partner.bank'].create({'account_number': '6660001', 'partner_id': self.vendor.id}).id},
        }
        for name, vals in changes.items():
            with self.subTest(name):
                payment = self.direct(50 * J)
                payment.action_request_approval()
                self.approve(payment)
                payment.write(vals)
                with self.assertRaisesRegex(UserError, 'berubah sejak'):
                    payment.action_post()
        payment = self.direct(50 * J)
        payment.action_request_approval()
        self.approve(payment)
        self.account.account_number = '8880001'
        with self.assertRaisesRegex(UserError, 'berubah sejak'):
            payment.action_post()
        self.account.account_number = '7770000'
        payment.amount = 45 * J
        payment.action_post()
        self.assertEqual(payment.state, 'paid', 'nilai yang turun tidak perlu dinilai ulang')

    def test_11b_canceled_payment_journal(self):
        for stop in ('action_reject', lambda p: p.write({'state': 'canceled'})):
            payment = self.pay(self.bill(50 * J))
            payment.action_reject() if stop == 'action_reject' else stop(payment)
            with self.assertRaisesRegex(UserError, 'ditolak atau dibatalkan'):
                payment.move_id.action_post()

    def test_12_raised_after_leaving(self):
        """Yang sudah tercatat keluar tidak bisa dinaikkan diam-diam."""
        payment = self.direct(5 * J)
        payment.action_post()
        thief = self.env['res.partner.bank'].create({'account_number': '6660009', 'partner_id': self.vendor.id})
        for vals in ({'amount': 80 * J}, {'partner_bank_id': thief.id}, {'partner_id': self.other.id}):
            with self.subTest(vals), self.assertRaisesRegex(UserError, 'sudah tercatat keluar'), self.cr.savepoint():
                payment.write(vals)
        payment.write({'amount': 5 * J, 'memo': 'Keterangan boleh berubah'})

    def test_13_own_request_is_not_self_approved(self):
        self.category.approver_ids = [Command.clear(), Command.create({'user_id': self.payer.id}), Command.create({'user_id': self.boss.id})]
        payment = self.direct(50 * J)
        payment.action_request_approval()
        for decide in ('action_approve', 'action_force_approve'):
            with self.assertRaisesRegex(UserError, 'pengajunya sendiri'):
                getattr(payment._approval_requests().with_user(self.payer), decide)()
        self.approve(payment)
        self.category.approver_ids = [Command.clear(), Command.create({'user_id': self.payer.id})]
        with self.assertRaisesRegex(UserError, 'hanya Anda sendiri'):
            self.direct(50 * J).action_request_approval()

    def test_14_split_payments_count_together(self):
        self.control.payment_days = 1
        first = self.direct(6 * J)
        first.action_post()
        second = self.direct(6 * J)
        self.assertIn(first.name, second.approval_note)
        with self.assertRaisesRegex(UserError, first.name):
            second.action_post()
        self.direct(6 * J, self.other).action_post()
        old = self.direct(6 * J, self.env['res.partner'].create({'name': 'Pemasok Lama'}), date=self.today - timedelta(days=9))
        old.action_post()
        self.env.flush_all()
        self.env.cr.execute("UPDATE account_payment SET create_date = create_date - interval '9 days' WHERE id = %s", [old.id])
        self.env.invalidate_all()
        self.direct(6 * J, old.partner_id).action_post()
        second.action_request_approval()
        self.approve(second)
        second.action_post()
        third = self.direct(3 * J)
        third.action_post()
        self.assertEqual(third.state, 'paid', 'yang sudah disetujui tidak dihitung lagi')

    def test_15_split_bills_at_once(self):
        self.control.payment_days = 1
        self.assertEqual(self.pay(self.bill(6 * J)).state, 'reconciled')
        bill = self.bill(6 * J)
        self.assertEqual(self.pay(bill).state, 'draft')

    def test_16_foreign_currency(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        self.env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': self.env.company.id, 'name': '2020-01-01', 'inverse_company_rate': 16000})
        self.assertFalse(self.direct(600, currency_id=usd.id).approval_needed)
        self.assertTrue(self.direct(700, currency_id=usd.id).approval_needed)

    def test_17_switched_off(self):
        self.control.payment_on = False
        payment = self.pay(self.bill(900 * J))
        self.assertEqual(payment.state, 'reconciled')

    def test_18_plan_is_written_by_the_system(self):
        payment = self.pay(self.bill(50 * J)).with_user(self.payer)
        for vals in ({'approval_line_ids': [Command.clear()]}, {'approval_move_ids': [Command.clear()]}, {'approval_open': 0}):
            with self.assertRaises(AccessError):
                payment.write(vals)
        with self.assertRaises(AccessError):
            self.direct(1 * J, move_id=self.bill(1 * J).id)

    def test_19_without_a_payee_and_backdated(self):
        self.control.payment_days = 1
        nobody = lambda **vals: self.env['account.payment'].with_user(self.payer).create({'payment_type': 'outbound', 'amount': 6 * J, 'journal_id': self.bank.id, **vals})
        nobody().action_post()
        with self.assertRaisesRegex(UserError, 'Digabung'):
            nobody().action_post()
        self.direct(6 * J, date=self.today - timedelta(days=40)).action_post()
        with self.assertRaisesRegex(UserError, 'Digabung'):
            self.direct(6 * J, date=self.today - timedelta(days=80)).action_post()

    def test_19b_bill_reopened_meanwhile(self):
        bill = self.bill(12 * J)
        payment = self.pay(bill)
        self.approve(payment)
        bill.button_draft()
        with self.assertRaisesRegex(UserError, 'dikembalikan ke draf'):
            payment.action_post()

    def test_19c_branch_follows_its_parent(self):
        branch = self.env['res.company'].create({'name': 'Cabang', 'parent_id': self.env.company.id})
        payment = self.direct(50 * J).sudo()
        payment.company_id = branch
        self.assertTrue(payment._approval_gate())

    # ------------------------------------------------------------------ banyak sekaligus dan batch
    def test_20_many_bills_become_one_batch(self):
        self.control.batch_on = True
        bills = self.bill(20 * J) | self.bill(30 * J, self.other)
        wizard = self.register(bills)
        action = wizard.action_create_payments()
        self.assertEqual(action['res_model'], 'account.batch.payment')
        batch = self.env['account.batch.payment'].browse(action['res_id'])
        self.assertEqual((batch.state, batch.payment_count, set(batch.payment_ids.mapped('state'))), ('draft', 2, {'draft'}))
        self.assertEqual(len(batch._approval_requests()), 1)
        self.assertFalse(any(payment._approval_state() != 'pending' for payment in batch.payment_ids))
        self.assertFalse(self.Request.search([('res_model', '=', 'account.payment'), ('res_id', 'in', batch.payment_ids.ids)]), 'satu keputusan untuk semuanya')
        with self.assertRaises(UserError):
            batch.payment_ids[0].action_post()
        with self.assertRaises(UserError):
            batch.validate_batch()
        self.approve(batch)
        batch.with_user(self.payer).validate_batch()
        self.assertEqual(batch.state, 'sent')
        self.assertFalse(any(bills.mapped('amount_residual')))

    def test_21_without_batch_gate_each_is_asked(self):
        payments = self.pay(self.bill(20 * J) | self.bill(30 * J, self.other) | self.bill(1 * J, self.env['res.partner'].create({'name': 'Kecil'})))
        self.assertEqual(sorted(payments.mapped('state')), ['draft', 'draft', 'reconciled'])
        self.assertEqual(len(self.Request.search([('res_model', '=', 'account.payment'), ('res_id', 'in', payments.ids)])), 2)
        self.assertFalse(payments.batch_payment_id)

    def test_22_single_payment_joins_a_batch(self):
        self.control.batch_on = True
        payment = self.pay(self.bill(20 * J))
        single = payment._approval_requests()
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        batch.with_user(self.payer).action_request_approval()
        self.approve(batch)
        batch.validate_batch()
        self.assertEqual((batch.state, single.state), ('sent', 'cancel'))

    def test_23_removed_from_an_approved_batch(self):
        self.control.batch_on = True
        batch = self.pay(self.bill(20 * J) | self.bill(30 * J, self.other)).batch_payment_id
        self.approve(batch)
        payment = batch.payment_ids[0]
        payment.batch_payment_id = False
        with self.assertRaises(UserError):
            payment.action_post()

    def test_25_batch_approval_is_not_reused(self):
        self.control.batch_on = True
        first = self.pay(self.bill(50 * J))
        batch = self.env['account.batch.payment'].browse(first.action_clickerp_create_batch()['res_id'])
        batch.with_user(self.payer).action_request_approval()
        self.approve(batch)
        first.action_post()
        first.batch_payment_id = False
        second = self.direct(50 * J)
        second.batch_payment_id = batch
        with self.assertRaisesRegex(UserError, 'isi baru'):
            second.action_post()
        with self.assertRaisesRegex(UserError, 'isi baru'):
            batch.validate_batch()

    def test_25b_account_changed_before_the_bank_file(self):
        payment = self.pay(self.bill(50 * J))
        self.approve(payment)
        payment.action_post()
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        self.account.account_number = '8880002'
        with self.assertRaisesRegex(UserError, 'Rekening tujuan'):
            batch.validate_batch()
        self.account.account_number = '7770000'
        batch.validate_batch()

    def test_26_approved_one_by_one_then_batched(self):
        self.control.batch_on = True
        payment = self.pay(self.bill(50 * J))
        self.approve(payment)
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        self.assertFalse(batch.approval_needed, 'isinya sudah disetujui')
        batch.validate_batch()
        self.assertEqual(batch.state, 'sent')

    def test_24_batch_without_payment_gate(self):
        self.control.write({'payment_on': False, 'batch_on': True})
        payments = self.pay(self.bill(20 * J) | self.bill(30 * J, self.other))
        self.assertEqual(set(payments.mapped('state')), {'reconciled'}, 'cara lama: dibukukan dulu, batch-nya yang disetujui')
        batch = self.env['account.batch.payment'].browse(payments.action_clickerp_create_batch()['res_id'])
        with self.assertRaises(UserError):
            batch.validate_batch()

    # ------------------------------------------------------------------ sudah disetujui lewat jalurnya sendiri
    def test_30_salary(self):
        """Pay run yang sudah disetujui dibayar tanpa persetujuan kedua per orang; yang belum tetap draf di batch-nya."""
        Run = self.env['hr.payslip.run']
        run = Run.create({'name': 'Gaji Uji', 'date_start': self.today.replace(day=1), 'date_end': self.today})
        gate = self.env.ref('clickerp_roles.gate_payslip_run')
        gate.active = False
        payment = self.direct(50 * J)
        run._post_salary_payment(payment)
        self.assertEqual(payment.state, 'draft')
        gate.active = True
        run.with_user(self.payer).sudo().action_request_approval()
        self.approve(run)
        run._post_salary_payment(payment)
        self.assertEqual(payment.state, 'paid')
        self.control.batch_on = True
        batch = self.env['account.batch.payment'].browse(payment.action_clickerp_create_batch()['res_id'])
        self.assertFalse(batch.approval_needed, 'pay run-nya sudah disetujui')
        payment.action_draft()
        payment.amount = 49 * J
        self.env.invalidate_all()
        self.assertTrue(batch.approval_needed, 'nilainya bukan lagi yang disetujui')

    def test_31_employee_advance(self):
        employee = self.env['hr.employee'].create({'name': 'Karyawan Kasbon', 'work_contact_id': self.vendor.id})
        advance = self.env['hcm.cash.advance'].sudo().create({'employee_id': employee.id, 'amount': 15 * J, 'reason': 'Uji'})
        payment = self.direct(15 * J, hcm_advance_id=advance.id)
        self.assertTrue(payment._approval_required(), 'kasbonnya sendiri belum disetujui')
        advance.state = 'approved'
        self.assertFalse(payment._approval_required())
        self.assertTrue(self.direct(15 * J, self.other, hcm_advance_id=advance.id)._approval_required(), 'penerimanya orang lain')
        self.assertTrue(self.direct(16 * J, hcm_advance_id=advance.id)._approval_required())
        payment.action_post()
        self.assertTrue(self.direct(15 * J, hcm_advance_id=advance.id)._approval_required(), 'satu kasbon dibayar sekali')

    def test_32_company_card_expense(self):
        employee = self.env['hr.employee'].create({'name': 'Pemegang Kartu', 'user_id': self.payer.id})
        method = self.bank.outbound_payment_method_line_ids[:1]
        product = self.env['product.product'].create({'name': 'Perjalanan', 'can_be_expensed': True, 'type': 'service', 'property_account_expense_id': self.expense.id, 'supplier_taxes_id': [Command.clear()]})
        expense = self.env['hr.expense'].create({'name': 'Tiket', 'employee_id': employee.id, 'product_id': product.id, 'total_amount_currency': 25 * J, 'payment_mode': 'company_account', 'payment_method_line_id': method.id, 'date': self.today})
        expense.action_submit()
        if expense.state != 'approved':
            expense.action_approve()
        expense.account_move_id.with_user(self.payer).action_post()
        self.assertEqual((expense.account_move_id.state, expense.account_move_id.origin_payment_id.approval_needed), ('posted', False))

    # ------------------------------------------------------------------ layar
    def test_40_form(self):
        payment = self.pay(self.bill(10 * J)).with_user(self.payer)
        with Form(payment) as form:
            self.assertEqual(form.approval_status, 'pending')
        arch = payment.get_view(view_type='form')['arch']
        self.assertIn('approval_wait', arch)
        self.assertEqual(arch.count('name="action_request_approval"'), 1)

    def test_41_approver_without_accounting_access(self):
        payment = self.pay(self.bill(10 * J))
        with self.assertRaises(AccessError):
            payment.with_user(self.boss).read(['amount'])
        request = payment._approval_requests().with_user(self.boss)
        self.assertEqual(request.amount, 10 * J)
        self.assertIn('Pemasok Satu', request.reason)
        self.approve(payment)

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def test_50_approver_pays_part_of_the_bill(self):
        bill = self.bill(20 * J)
        payment = self.pay(bill)
        request = payment._approval_requests()
        mine = request.with_user(self.boss)
        mine.item_ids.ok_amount = 12 * J
        self.approve(payment)
        self.assertEqual((payment.amount, payment.state, request.amount), (12 * J, 'draft', 12 * J))
        payment.with_user(self.payer).action_post()
        self.assertEqual((bill.amount_residual, bill.payment_state), (8 * J, 'partial'))
        change = self.env['clickerp.approval.change'].search([('res_model', '=', 'account.payment'), ('res_id', '=', payment.id)])
        self.assertEqual((change.move, change.owner_id), ('down', self.payer))

    def test_51_never_more_and_never_elsewhere(self):
        payment = self.pay(self.bill(20 * J))
        item = payment._approval_requests().with_user(self.boss).item_ids
        for vals in ({'ok_amount': 21 * J}, {'source_id': 1}, {'currency_id': self.env.ref('base.USD').id}, {'name': 'x'}):
            with self.subTest(vals=vals), self.assertRaises(UserError), self.cr.savepoint():
                item.write(vals)
        item.ok_amount = 15 * J
        payment.partner_bank_id = self.account2        # rekeningnya diganti sesudah diajukan
        with self.assertRaises(UserError), self.cr.savepoint():
            payment._approval_requests().with_user(self.boss).action_approve()

    def test_52_amount_changed_meanwhile(self):
        payment = self.pay(self.bill(20 * J))
        payment._approval_requests().with_user(self.boss).item_ids.ok_amount = 15 * J
        payment.amount = 12 * J
        with self.assertRaisesRegex(UserError, 'sudah berubah sejak diajukan'), self.cr.savepoint():
            payment._approval_requests().with_user(self.boss).action_approve()

    def test_53_write_off_is_all_or_nothing(self):
        bill = self.bill(20 * J)
        payment = self.pay(bill, amount=19 * J, payment_difference_handling='reconcile', writeoff_account_id=self.expense.id, writeoff_label='Potongan')
        self.assertFalse(payment._approval_requests().item_ids)
        self.assertFalse(payment._approval_requests().with_user(self.boss).can_adjust)
        self.approve(payment)

    def test_54_hold_back_one_payment_of_the_batch(self):
        self.control.batch_on = True
        first, second = self.bill(20 * J), self.bill(30 * J, self.other)
        batch = self.env['account.batch.payment'].browse(self.register(first | second).action_create_payments()['res_id'])
        request = batch._approval_requests()
        mine = request.with_user(self.boss)
        self.assertEqual(set(mine.item_ids.mapped('kind')), {'pick'})
        mine.item_ids.write({'keep': False})
        with self.assertRaisesRegex(UserError, 'Semua pembayarannya'), self.cr.savepoint():
            mine.action_approve()
        mine.item_ids[0].keep = True
        held = self.env['account.payment'].browse(mine.item_ids[1].source_id)
        self.approve(batch)
        self.assertEqual((batch.payment_count, batch.approval_status, request.amount), (1, 'approved', batch.payment_ids.amount))
        batch.with_user(self.payer).validate_batch()
        self.assertEqual(batch.state, 'sent')
        self.assertEqual((held.state, held.batch_payment_id.id, held.approval_status), ('draft', False, 'none'))
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            held.action_post()
        self.assertEqual(self.env['clickerp.approval.change'].search([('res_model', '=', batch._name), ('res_id', '=', batch.id)]).approved, 'ditunda')
        self.assertTrue(held.message_ids.filtered(lambda m: 'Ditunda dari batch' in (m.body or '')))
