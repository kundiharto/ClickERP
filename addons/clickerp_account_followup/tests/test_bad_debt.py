from datetime import timedelta

from odoo import SUPERUSER_ID, Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install', 'clickerp_account_followup', 'clickerp_bad_debt')
class TestBadDebt(AccountTestInvoicingCommon):
    """Piutang tak tertagih dihapus setelah disetujui, dan tidak pernah terbaca sebagai uang yang diterima (BAD-01)."""

    @classmethod
    def get_default_groups(cls):
        return super().get_default_groups() | (cls.env.ref('clickerp_pi_core.group_pi_product_admin', raise_if_not_found=False) or cls.env['res.groups'])

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.env = cls.env(user=SUPERUSER_ID, context={**cls.env.context, 'allowed_company_ids': cls.company.ids})
        cls.company = cls.company.with_env(cls.env)
        cls.today = fields.Date.context_today(cls.env.user)
        cls.expense = cls.env['account.account'].create({'name': 'Beban Piutang Uji', 'code': '699801', 'account_type': 'expense'})
        cls.company.clickerp_bad_debt_account_id = cls.expense
        finance = 'base.group_user,account.group_account_user'
        cls.staff = cls._user('hapus_staf', finance)
        cls.manager = cls._user('hapus_manajer', finance + ',account.group_account_manager')
        cls.boss = cls._user('hapus_direktur', 'base.group_user')
        Employee = cls.env['hr.employee']
        top = Employee.create({'name': 'Direktur Uji', 'user_id': cls.boss.id, 'company_id': cls.company.id})
        cls.chief = Employee.create({'name': 'Manajer Uji', 'user_id': cls.manager.id, 'company_id': cls.company.id, 'parent_id': top.id})
        cls.customer = cls.env['res.partner'].create({'name': 'PT Hilang Uji', 'email': 'hilang@contoh.test'})

    @classmethod
    def _user(cls, login, groups):
        return new_test_user(cls.env, login, groups=groups, email=f'{login}@example.com', company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

    def _invoice(self, amount=1000.0, days=60, **vals):
        due = self.today - timedelta(days=days)
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': due - timedelta(days=30), 'invoice_date_due': due, 'invoice_payment_term_id': False,
                                                'invoice_line_ids': [Command.create({'name': 'Barang', 'quantity': 1, 'price_unit': amount, 'tax_ids': [Command.clear()]})], **vals})
        move.action_post()
        return move

    def _pay(self, move, amount=None, day=None):
        wizard = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=move.ids).create({'payment_date': day or self.today})
        if amount:
            wizard.write({'amount': amount, 'payment_difference_handling': 'open'})
        return wizard._create_payments()

    def _ask(self, move, user=None, evidence=True, **vals):
        user = user or self.manager
        action = move.with_user(user).action_clickerp_bad_debt()
        Debt = self.env['clickerp.bad.debt'].with_user(user).with_context(action['context'])
        if evidence:
            file = self.env['ir.attachment'].with_user(user).create({'name': 'bukti.txt', 'raw': b'alamat kosong', 'res_model': 'clickerp.bad.debt', 'res_id': 0})
            vals['attachment_ids'] = [Command.set(file.ids)]
        debt = Debt.create({'reason': 'gone', **vals})
        debt.action_submit()
        return debt

    def _request(self, debt):
        return self.env['clickerp.approval.request'].search([('res_model', '=', 'clickerp.bad.debt'), ('res_id', '=', debt.id)])

    def _approve(self, debt, user=None):
        self._request(debt).with_user(user or self.boss).action_approve()
        self.env.invalidate_all()

    def _balance(self, account):
        return sum(self.env['account.move.line'].search([('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    # ------------------------------------------------------------------ alur
    def test_nothing_is_booked_before_the_decision(self):
        move = self._invoice()
        debt = self._ask(move)
        self.assertEqual((debt.state, move.amount_residual, self._balance(self.expense)), ('waiting', 1000, 0))
        self.assertFalse(debt.entry_id)
        self.assertEqual(self._request(debt).approver_ids.user_id, self.boss)
        with self.assertRaisesRegex(UserError, 'menunggu'):
            self._ask(move)
        with self.assertRaises(UserError):
            self._request(debt).with_user(self.manager).action_approve()
        with self.assertRaises(UserError):
            self._request(debt).with_user(self.env.ref('base.user_admin')).action_force_approve()
        self.assertEqual(self._balance(self.expense), 0)

    def test_approved_entry_names_the_customer_and_settles_the_invoice(self):
        move = self._invoice()
        debt = self._ask(move, note='Kantornya sudah kosong')
        self._approve(debt)
        entry = debt.entry_id
        self.assertEqual((debt.state, entry.state, move.amount_residual), ('posted', 'posted', 0))
        self.assertEqual(entry.line_ids.partner_id, self.customer)
        self.assertEqual(self._balance(self.expense), 1000)
        self.assertEqual(entry.bad_debt_origin_id.move_id, move)
        self.assertEqual((move.bad_debt_id, move.bad_debt_state, move.status_in_payment), (debt, 'posted', 'written_off'))
        self.assertNotIn(move.payment_state, ('paid', 'in_payment'), 'uangnya tidak pernah diterima')
        self.assertFalse(entry.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_cash' or l.tax_line_id))

    def test_only_the_open_part_is_written_off(self):
        move = self._invoice()
        self._pay(move, 400)
        debt = self._ask(move)
        self.assertEqual(debt.amount, 600)
        self._pay(move, 100)            # dibayar sebagian lagi selagi menunggu: yang dihapus hanya sisanya
        self._approve(debt)
        self.assertEqual((debt.amount, self._balance(self.expense), move.amount_residual), (500, 500, 0))
        self.assertNotIn(move.payment_state, ('paid', 'in_payment'))

    def test_paid_while_waiting_leaves_nothing_to_write_off(self):
        move = self._invoice()
        debt = self._ask(move)
        self._pay(move)
        self._approve(debt)
        self.assertEqual((debt.state, self._balance(self.expense)), ('canceled', 0))
        self.assertIn(move.payment_state, ('paid', 'in_payment'))

    def test_refusal_and_cancellation_leave_the_invoice_open(self):
        move = self._invoice()
        debt = self._ask(move)
        self._request(debt).with_user(self.boss).action_refuse('Coba somasi dulu')
        self.assertEqual((debt.state, move.amount_residual, move.bad_debt_state), ('refused', 1000, False))
        again = self._ask(move)
        self._request(again).with_user(self.manager).action_cancel()
        self.assertEqual((again.state, move.amount_residual), ('canceled', 1000))
        self._ask(move)

    def test_no_superior_decides_alone_and_is_marked(self):
        self.chief.parent_id = False
        move = self._invoice()
        debt = self._ask(move)
        self.assertEqual(self._request(debt).approver_ids.user_id, self.manager)
        self.assertTrue(debt.self_decided)
        self._approve(debt, self.manager)
        self.assertEqual(debt.state, 'posted')
        self.assertIn('memutuskan', ' '.join(debt.message_ids.mapped('body')))
        with self.assertRaisesRegex(UserError, 'Penyetuju'):
            self._ask(self._invoice(), self.staff)       # staf tanpa atasan tidak memutuskan sendiri

    def test_category_approver_is_used_when_filled(self):
        director = self._user('hapus_komisaris', 'base.group_user')
        self.env.ref('clickerp_account_followup.approval_category_bad_debt').approver_ids = [Command.create({'user_id': director.id, 'required': True})]
        self.assertEqual(self._request(self._ask(self._invoice())).approver_ids.user_id, director)

    # ------------------------------------------------------------------ penjagaan
    def test_guards(self):
        with self.assertRaisesRegex(UserError, 'jatuh tempo'):
            self._ask(self._invoice(days=-5))
        paid = self._invoice()
        self._pay(paid)
        with self.assertRaises(UserError):
            self._ask(paid)
        move = self._invoice()
        with self.assertRaisesRegex(UserError, 'dokumen'):
            self._ask(move, evidence=False)
        unsent = self.env['clickerp.bad.debt'].with_user(self.manager).create({'move_id': move.id, 'reason': 'gone'})
        unsent.write({'note': 'Bukti menyusul'})        # jendelanya masih terbuka sesudah ditolak karena buktinya kurang
        self.assertFalse(move.bad_debt_id)
        with self.assertRaises(AccessError):
            unsent.write({'amount': 1})
        with self.assertRaisesRegex(UserError, 'penjelasan'):
            self._ask(move, reason='other')
        with self.assertRaises(AccessError):
            self._ask(move, self.boss)
        with self.assertRaises(AccessError):
            self.env['clickerp.bad.debt'].with_user(self.manager).create({'move_id': move.id, 'reason': 'gone', 'state': 'posted'})
        with self.assertRaises(AccessError):
            self._ask(move).with_user(self.manager).write({'state': 'posted'})

    def test_account_is_chosen_once_and_never_created(self):
        self.company.clickerp_bad_debt_account_id = False
        before = self.env['account.account'].search_count([])
        with self.assertRaisesRegex(UserError, 'belum dipilih'):
            self._ask(self._invoice())
        self.assertEqual(self.env['account.account'].search_count([]), before)
        named = self.expense.copy({'name': 'Beban Piutang Tak Tertagih', 'code': '699802'})
        debt = self._ask(self._invoice())        # tepat satu akun yang namanya memang itu
        self._approve(debt)
        self.assertEqual(self._balance(named), 1000)

    def test_entry_cannot_be_undone_from_the_side(self):
        move = self._invoice()
        debt = self._ask(move)
        self._approve(debt)
        for wrong in (lambda: debt.entry_id.with_user(self.manager).button_draft(), lambda: debt.entry_id.with_user(self.manager)._reverse_moves(cancel=True),
                      lambda: move.line_ids.with_user(self.manager).remove_move_reconcile()):
            with self.assertRaisesRegex(UserError, 'Pulihkan'):
                wrong()

    # ------------------------------------------------------------------ dipulihkan
    def test_restored_when_the_customer_pays_after_all(self):
        move = self._invoice()
        debt = self._ask(move)
        self._approve(debt)
        with self.assertRaises(UserError):
            self._pay(move)
        move.with_user(self.manager).action_clickerp_bad_debt_restore()
        self.env.invalidate_all()
        self.assertEqual((debt.state, move.amount_residual, move.payment_state, self._balance(self.expense)), ('restored', 1000, 'not_paid', 0))
        self.assertEqual(debt.restore_id.reversed_entry_id, debt.entry_id)
        self.assertEqual(debt.restore_id.line_ids.partner_id, self.customer)
        self._pay(move)
        self.assertIn(move.payment_state, ('paid', 'in_payment'))
        receivable = move.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable').account_id
        self.assertEqual(sum(self.env['account.move.line'].search([('account_id', '=', receivable.id), ('partner_id', '=', self.customer.id), ('parent_state', '=', 'posted')]).mapped('balance')), 0)
        with self.assertRaises(UserError):
            move.with_user(self.manager).action_clickerp_bad_debt_restore()

    def test_foreign_currency_writes_off_the_booked_value(self):
        """Yang dihapus nilai bukunya, jadi tidak timbul selisih kurs walau kursnya sudah berubah."""
        valas = self.setup_other_currency('EUR', rates=[('2000-01-01', 0.5), (self.today - timedelta(days=10), 0.25)])
        move = self._invoice(currency_id=valas.id)
        self.assertEqual(move.amount_residual_signed, 2000)
        exchange = self.env['account.move'].search_count([('journal_id', '=', self.company.currency_exchange_journal_id.id)])
        debt = self._ask(move)
        self._approve(debt)
        self.assertEqual((move.amount_residual, move.amount_residual_signed, self._balance(self.expense)), (0, 0, 2000))
        self.assertEqual(self.env['account.move'].search_count([('journal_id', '=', self.company.currency_exchange_journal_id.id)]), exchange)
        move.action_clickerp_bad_debt_restore()
        self.env.invalidate_all()
        self.assertEqual((move.amount_residual, move.amount_residual_signed, self._balance(self.expense)), (1000, 2000, 0))

    # ------------------------------------------------------------------ bukan uang masuk
    def test_reminders_stop_and_resume(self):
        move = self._invoice()
        self.assertIn(move, self.customer._clickerp_overdue_invoices())
        debt = self._ask(move)
        self.assertIn(move, self.customer._clickerp_overdue_invoices(), 'selama belum diputuskan, penagihannya tetap berjalan')
        self._approve(debt)
        self.assertNotIn(move, self.customer._clickerp_overdue_invoices())
        self.assertEqual(self.customer.followup_status, 'no_action_needed')
        move.action_clickerp_bad_debt_restore()
        self.env.invalidate_all()
        self.assertIn(move, self.customer._clickerp_overdue_invoices())

    def test_never_commission_nor_cash_in_the_sales_report(self):
        if 'hcm.commission.entry' not in self.env:
            self.skipTest('Komisi Penjualan tidak terpasang')
        from odoo.addons.clickerp_hcm_commission.models.engine import CommissionFacts

        def read():
            facts = CommissionFacts(self.env, self.company, self.today, self.today)
            return {inv.id for inv in facts.sold}, {inv.id: float(sum(amount for _day, amount in inv.cash)) for inv in facts.invoices}, facts.invoice
        gone, partly, real = self._invoice(), self._invoice(), self._invoice()
        self._pay(partly, 400)
        self._pay(real)
        for move in (gone, partly):
            self._approve(self._ask(move))
        sold, cash, invoice = read()
        self.assertEqual(sold & {gone.id, partly.id, real.id}, {real.id}, 'yang lunas karena dihapus tidak menghasilkan komisi, juga yang sempat dibayar sebagian')
        self.assertEqual([cash[m.id] for m in (gone, partly, real)], [0, 400, 1000])
        self.assertFalse(invoice[gone.id].paid_date or invoice[partly.id].paid_date)
        partly.action_clickerp_bad_debt_restore()
        self._pay(partly)
        self.assertIn(partly.id, read()[0], 'benar-benar dibayar setelah dipulihkan: komisinya kembali terhitung')

    def test_money_control_sees_no_money(self):
        if 'clickerp.refund.request' not in self.env:
            self.skipTest('Uang Masuk & Pengembalian tidak terpasang')
        move = self._invoice()
        self._approve(self._ask(move))
        self.assertEqual(self.env['clickerp.refund.request']._received(move), 0)
        contact = self.env['clickerp.refund.contact'].new({'partner_id': self.customer.id, 'commercial_partner_id': self.customer.id, 'company_id': self.company.id})
        self.assertNotIn(move, [item['move'] for item in contact._sources()])
        journal = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.company.id)], limit=1)
        line = self.env['account.bank.statement.line'].create({'journal_id': journal.id, 'date': self.today, 'amount': 1000, 'payment_ref': f'BAYAR {move.name}'})
        found = [c for c in line._money_paid_invoices() if c['name'] == move.name]
        self.assertIn('Pulihkan', ' '.join(found[0]['conflicts']))

    def test_down_payment_written_off_is_not_received(self):
        if 'clickerp.sale.control' not in self.env:
            self.skipTest('Kendali Penjualan tidak terpasang')
        product = self.env['product.product'].create({'name': 'Barang DP', 'type': 'service', 'invoice_policy': 'order', 'list_price': 1000, 'taxes_id': False})
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': product.id, 'price_unit': 1000, 'tax_ids': [Command.clear()]})]})
        order.action_confirm()
        move = order._create_invoices()
        move.write({'invoice_date': self.today - timedelta(days=60), 'invoice_payment_term_id': False, 'invoice_date_due': self.today - timedelta(days=30)})
        move.action_post()
        self._approve(self._ask(move))
        self.assertEqual(order._dp_figures()[1:], (1000, 0))

    def test_payment_habits_ignore_it(self):
        if 'clickerp.forecast' not in self.env:
            self.skipTest('Prakiraan tidak terpasang')
        move = self._invoice()
        self._approve(self._ask(move))
        profiles, _default = self.env['clickerp.forecast'].payment_profiles([self.customer.id])
        self.assertNotIn(self.customer.id, profiles, 'yang dihapus bukan pelanggan yang membayar terlambat')

    # ------------------------------------------------------------------ layar
    def test_screen(self):
        move = self._invoice()
        self.assertTrue(move.with_user(self.manager).bad_debt_ok)
        with Form(move.with_user(self.manager)) as form:
            self.assertTrue(form.bad_debt_ok)
        debt = self._ask(move)
        self.assertIn(self.boss.name, move.bad_debt_note)
        self._approve(debt)
        self.assertFalse(move.bad_debt_ok)
        Form(debt.with_user(self.manager))
        found = self.env['account.move'].search([('bad_debt_ids.state', '=', 'posted'), ('id', '=', move.id)])
        self.assertEqual(found, move)
        self.assertIn('PPN', self._request(debt).reason)
