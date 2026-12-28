from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.binary import BinaryBytes


@tagged('post_install', '-at_install', 'clickerp_petty_cash')
class TestPettyCash(TransactionCase):
    """Saldo Kas Kecil di pembukuan harus bisa disamakan dengan uang di laci tanpa menulis debit dan kredit."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.drawer = cls.env['account.journal'].create({'name': 'Laci Uji', 'type': 'cash', 'code': 'LUJ', 'company_id': cls.company.id})
        cls.cash = cls.drawer.default_account_id
        Account = cls.env['account.account']
        cls.parking = Account.create({'code': '999401', 'name': 'Parkir Uji', 'account_type': 'expense'})
        cls.stationery = Account.create({'code': '999402', 'name': 'Alat Tulis Uji', 'account_type': 'expense'})
        if not cls.drawer.loss_account_id:
            cls.drawer.loss_account_id = Account.create({'code': '999403', 'name': 'Selisih Kurang Uji', 'account_type': 'expense'})
        if not cls.drawer.profit_account_id:
            cls.drawer.profit_account_id = Account.create({'code': '999404', 'name': 'Selisih Lebih Uji', 'account_type': 'income_other'})
        cls.keeper = new_test_user(cls.env, 'pemegang_laci_uji', groups='account.group_account_user')
        cls.manager = new_test_user(cls.env, 'manajer_laci_uji', groups='account.group_account_user,account.group_account_manager')
        cls.other_manager = new_test_user(cls.env, 'manajer_laci_uji2', groups='account.group_account_user,account.group_account_manager')

    def _balance(self):
        return sum(self.env['account.move.line'].search([('account_id', '=', self.cash.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    def _wizard(self, action, user=None, **values):
        user = user or self.keeper
        return self.env[action['res_model']].with_user(user).with_context(action['context']).create(values)

    def _refill(self, amount):
        self._wizard(self.drawer.action_petty_refill(), amount=amount).action_save()

    def _spend(self, purpose='Parkir', amount=10000, account=None, **values):
        self._wizard(self.drawer.action_petty_expense(), purpose=purpose, amount=amount, account_id=(account or self.parking).id, **values).action_save()

    def _count(self, counted, user=None, **values):
        count = self._wizard(self.drawer.action_petty_count(), user=user, counted=counted, **values)
        count.action_submit()
        return count

    # ------------------------------------------------------------------ keluar dan masuk
    def test_expense_lowers_the_cash_account(self):
        self._refill(500000)
        self._spend('Parkir kirim barang', 15000)
        self.assertEqual(self._balance(), 485000)
        self.assertEqual(self.drawer.petty_balance, 485000)
        line = self.env['account.move.line'].search([('account_id', '=', self.parking.id)])
        self.assertEqual((line.balance, line.name, line.parent_state), (15000, 'Parkir kirim barang', 'posted'))
        self.assertTrue(line.move_id.statement_line_id.is_reconciled, 'tidak mengendap di akun sementara')

    def test_receipt_is_kept_on_the_entry(self):
        self._refill(100000)
        photo = self.env['ir.attachment'].with_user(self.keeper).create({'name': 'bon.jpg', 'raw': BinaryBytes(b'foto')})
        self._spend(amount=5000, receipt_ids=[Command.set(photo.ids)])
        self._spend('Tanpa bon', 6000)
        entry = self.env['account.move.line'].search([('account_id', '=', self.parking.id), ('balance', '=', 5000)]).move_id
        self.assertEqual(entry.attachment_ids, photo)
        self.assertEqual(self.drawer.petty_no_receipt_count, 1)

    def test_drawer_cannot_go_below_zero(self):
        self._refill(20000)
        with self.assertRaisesRegex(UserError, 'Isi Ulang'):
            self._spend(amount=25000)
        with self.assertRaises(UserError):
            self._spend(amount=0)
        with self.assertRaises(UserError):
            self._spend(amount=-5000)

    def test_expense_type_is_remembered_by_purpose(self):
        self._refill(100000)
        self._spend('Kertas A4', 30000, self.stationery)
        self._spend('Parkir', 5000, self.parking)
        action = self.drawer.action_petty_expense()
        form = Form(self.env[action['res_model']].with_user(self.keeper).with_context(action['context']))
        form.purpose = 'kertas a4'
        self.assertEqual(form.account_id, self.stationery)
        form.amount = 12000
        self.assertEqual(form.balance_after, 53000)
        form.save().action_save()
        self.assertEqual(self._balance(), 53000)

    def test_save_and_record_another(self):
        self._refill(100000)
        wizard = self._wizard(self.drawer.action_petty_expense(), purpose='Parkir', amount=5000, account_id=self.parking.id, date=fields.Date.today() - timedelta(days=1))
        again = wizard.action_save_new()
        self.assertEqual((again['res_model'], again['target']), (wizard._name, 'new'))
        self.assertEqual(again['context']['default_date'], wizard.date, 'bon hari yang sama biasanya dicatat berurutan')

    # ------------------------------------------------------------------ isi ulang
    def test_refill_offers_what_was_spent(self):
        self.drawer.petty_limit = 500000
        self._refill(500000)
        self._spend(amount=120000)
        self.assertEqual(self._wizard(self.drawer.action_petty_refill()).amount, 120000)

    def test_refill_waits_for_the_bank_withdrawal(self):
        self._refill(500000)
        line = self.env['account.move.line'].search([('move_id.journal_id', '=', self.drawer.id), ('account_id', '=', self.company.transfer_account_id.id)])
        self.assertEqual((line.balance, line.reconciled), (-500000, False))
        with self.assertRaises(UserError):
            self._refill(0)

    def test_the_withdrawal_is_offered_in_reconciliation(self):
        self._refill(500000)
        bank = self.env['account.journal'].create({'name': 'Bank Uji Laci', 'type': 'bank', 'code': 'BUL'})
        withdrawal = self.env['account.bank.statement.line'].create({'journal_id': bank.id, 'date': fields.Date.today(), 'payment_ref': 'TARIK TUNAI ATM', 'amount': -500000})
        offers = withdrawal.clickerp_suggest()
        self.assertEqual(len(offers), 1)
        withdrawal.clickerp_reconcile(matches=[{'aml_id': offers[0]['id']}])
        self.assertTrue(withdrawal.is_reconciled)
        self.assertEqual(self._balance(), 500000)

    # ------------------------------------------------------------------ bayar tunai
    def _bill(self, amount=40000):
        vendor = self.env['res.partner'].create({'name': 'Toko Uji'})
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': vendor.id, 'invoice_date': fields.Date.today(),
                                                'invoice_line_ids': [Command.create({'name': 'Kabel', 'quantity': 1, 'price_unit': amount, 'account_id': self.stationery.id, 'tax_ids': [Command.clear()]})]})
        bill.action_post()
        return bill

    def _pay(self, bill):
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create({'journal_id': self.drawer.id})._create_payments()

    def test_paying_a_bill_in_cash_lowers_the_cash_account(self):
        self._refill(100000)
        bill = self._bill()
        self._pay(bill)
        self.assertEqual(self._balance(), 60000)
        self.assertEqual(bill.payment_state, 'paid')

    def test_the_company_may_keep_the_old_way(self):
        self.drawer.petty_direct = False
        self._refill(100000)
        self._pay(self._bill())
        self.assertEqual(self._balance(), 100000)

    # ------------------------------------------------------------------ hitung laci
    def test_matching_count(self):
        self._refill(100000)
        count = self._count(100000)
        self.assertEqual((count.state, count.difference), ('done', 0))
        self.assertFalse(count.move_id)
        self.assertEqual(self.drawer.petty_last_count, count.date)

    def test_difference_needs_a_reason_and_another_person(self):
        self._refill(100000)
        self.drawer.petty_approver_id = self.manager
        with self.assertRaises(UserError):
            self._count(97000)
        count = self._count(97000, reason='Bon parkir hilang')
        self.assertEqual((count.state, count.difference, self._balance()), ('waiting', -3000, 100000))
        self.assertEqual(count.activity_ids.user_id, self.manager)
        with self.assertRaises(UserError):
            count.with_user(self.keeper).action_approve()
        count.with_user(self.manager).action_approve()
        self.assertEqual((count.state, count.approved_by, self._balance()), ('done', self.manager, 97000))
        self.assertIn(self.drawer.loss_account_id, count.move_id.line_ids.account_id)
        self.assertFalse(count.activity_ids)

    def test_a_manager_does_not_approve_their_own_count(self):
        self._refill(100000)
        count = self._count(99000, user=self.manager, reason='Kurang')
        with self.assertRaises(UserError):
            count.with_user(self.manager).action_approve()
        count.with_user(self.other_manager).action_approve()
        self.assertEqual(count.state, 'done')

    def test_the_only_manager_decides_alone(self):
        """Tidak ada Manajer Keuangan lain, jadi menunggu orang lain tidak akan pernah selesai. Akun administrator sistem tidak dihitung."""
        self._refill(100000)
        manager = self.env.ref('account.group_account_manager')
        others = self.env['res.users'].search([('all_group_ids', 'in', manager.id)]) - self.manager - self.env.ref('base.user_admin') - self.env.ref('base.user_root')
        others.write({'group_ids': [Command.unlink(manager.id)]})
        self.assertFalse(others.filtered(lambda u: manager in u.all_group_ids), 'prasyarat')
        count = self._count(99000, user=self.manager, reason='Kurang')
        self.assertTrue(count.with_user(self.manager).can_approve)
        count.with_user(self.manager).action_approve()
        self.assertEqual((count.state, count.approved_by), ('done', self.manager))

    def test_who_sees_the_approve_button(self):
        self._refill(100000)
        count = self._count(99000, user=self.manager, reason='Kurang')
        self.assertFalse(count.with_user(self.manager).can_approve)
        self.assertFalse(count.with_user(self.keeper).can_approve)
        self.assertTrue(count.with_user(self.other_manager).can_approve)

    def test_small_difference_within_the_limit(self):
        self._refill(100000)
        self.drawer.petty_diff_limit = 1000
        count = self._count(100500, reason='Uang kembalian')
        self.assertEqual((count.state, self._balance()), ('done', 100500))
        self.assertIn(self.drawer.profit_account_id, count.move_id.line_ids.account_id)

    def test_count_again_after_finding_the_receipt(self):
        self._refill(100000)
        count = self._count(97000, reason='Kurang')
        with self.assertRaises(UserError):
            self._count(97000, reason='Dua kali')
        self._spend(amount=3000)
        count.with_user(self.keeper).action_recount()
        self.assertEqual(count.state, 'cancel')
        self.assertFalse(count.activity_ids)
        self.assertEqual(self._count(97000).state, 'done')

    def test_approval_after_the_balance_moved_is_refused(self):
        """Bon yang ditemukan lalu dicatat, ditambah selisih yang disetujui, akan mengurangi kas dua kali."""
        self._refill(100000)
        count = self._count(97000, reason='Kurang')
        self._spend(amount=3000)
        with self.assertRaisesRegex(UserError, 'Hitung Ulang'):
            count.with_user(self.manager).action_approve()

    def test_the_counter_cannot_be_disguised(self):
        self._refill(100000)
        action = self.drawer.action_petty_count()
        count = self._wizard(action, user=self.manager, counted=90000, reason='Kurang', counted_by=self.keeper.id, state='done')
        self.assertEqual((count.counted_by, count.state), (self.manager, 'draft'))
        count.action_submit()
        with self.assertRaises(AccessError):
            count.with_user(self.keeper).write({'counted': 100000})

    # ------------------------------------------------------------------ layar
    def test_screen_opens_from_the_menu_and_the_card(self):
        action = self.drawer.with_user(self.keeper).open_action()
        self.assertEqual((action['res_model'], action['res_id']), ('account.journal', self.drawer.id))
        bank = self.env['account.journal'].create({'name': 'Bank Uji', 'type': 'bank', 'code': 'BUJ'})
        self.assertNotEqual(bank.open_action()['res_model'], 'account.journal')

    def test_menu_goes_straight_to_the_only_drawer(self):
        load = lambda: self.env.ref('clickerp_petty_cash.action_petty_drawers').with_user(self.keeper)._get_action_dict()
        second = self.env['account.journal'].create({'name': 'Laci Kedua', 'type': 'cash', 'code': 'LU2'})
        self.assertEqual((load()['res_id'], load()['views'][0][1]), (0, 'list'))
        (self.env['account.journal'].search([('type', '=', 'cash')]) - self.drawer).active = False
        self.assertFalse(second.active)
        self.assertEqual((load()['res_id'], load()['views'][0][1]), (self.drawer.id, 'form'))

    def test_lines_shown_newest_first_with_a_running_balance(self):
        self._refill(100000)
        self._spend('Pertama', 10000)
        self._spend('Kedua', 5000)
        lines = self.drawer.petty_line_ids
        self.assertEqual(lines.mapped('name')[:2], ['Kedua', 'Pertama'])
        self.assertEqual(lines.mapped('petty_running'), [85000, 90000, 100000])
