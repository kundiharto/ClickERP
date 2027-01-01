from datetime import timedelta

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tests.common import JsonRpcException

from ..models.entry import BY_HAND
from .common import J, ControlCommon


@tagged('post_install', '-at_install', 'clickerp_finance_control')
class TestEntry(ControlCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.control.write({'entry_on': True, 'entry_min': 10 * J, 'credit_on': True, 'credit_min': 5 * J})

    def lines(self, amount, debit=None, credit=None):
        return [Command.create({'name': 'Uji', 'account_id': (debit or self.expense).id, 'debit': amount}), Command.create({'name': 'Uji', 'account_id': (credit or self.income).id, 'credit': amount})]

    def entry(self, amount, hand=True, **vals):
        move = self.env['account.move'].with_user(self.payer).with_context(entry_by_hand=BY_HAND if hand else None).create({'move_type': 'entry', 'journal_id': self.general.id, 'date': self.today, 'line_ids': self.lines(amount), **vals})
        return move.with_context(entry_by_hand=None)

    def test_01_written_by_hand(self):
        small = self.entry(9 * J)
        small.action_post()
        self.assertEqual(small.state, 'posted')
        move = self.entry(10 * J)
        self.assertEqual(move.entry_held, 'ask')
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            move.action_post()
        move.action_request_approval()
        self.assertEqual(move.entry_held, 'wait')
        self.approve(move)
        self.assertFalse(move.entry_held)
        move.action_post()
        self.assertEqual(move.state, 'posted')

    def test_02_written_by_the_app(self):
        move = self.entry(900 * J, hand=False)
        self.assertFalse(move.entry_held)
        move.action_post()
        self.assertEqual(move.state, 'posted')

    def test_03_app_entry_changed_by_hand(self):
        move = self.entry(900 * J, hand=False)
        by_hand = move.with_context(entry_by_hand=BY_HAND)
        by_hand.write({'ref': 'Keterangan saja'})
        self.assertFalse(move.entry_by_hand)
        by_hand.line_ids[0].write({'account_id': self.expense.copy({'code': '69999901'}).id})
        self.assertTrue(move.entry_by_hand)
        with self.assertRaises(UserError):
            move.action_post()

    def test_04_changed_after_approval(self):
        for name, change in {
            'nilai turun': lambda m: m.write({'line_ids': [Command.clear(), *self.lines(12 * J)]}),
            'akun lain': lambda m: m.line_ids[0].write({'account_id': self.expense.copy({'code': '69999902'}).id}),
            'mitra lain': lambda m: m.line_ids[0].write({'partner_id': self.vendor.id}),
        }.items():
            with self.subTest(name):
                move = self.entry(20 * J)
                move.action_request_approval()
                self.approve(move)
                change(move)
                self.assertEqual(move.entry_held, 'ask')
                with self.assertRaisesRegex(UserError, 'berubah sejak'):
                    move.action_post()

    def test_05_mark_cannot_be_removed(self):
        move = self.entry(20 * J)
        move.write({'entry_by_hand': False})
        self.assertTrue(move.entry_by_hand)

    def test_06_scheduled_posting_is_guarded(self):
        move = self.entry(20 * J, auto_post='at_date')
        move.with_context(tracking_disable=True).date = self.today
        self.env['account.move'].search([('auto_post', '!=', 'no'), ('id', '!=', move.id)]).auto_post = 'no'
        with self.assertRaises(UserError):
            move.sudo()._post()
        self.assertEqual(move.state, 'draft')

    def test_07_recurring_copies_follow_the_first(self):
        move = self.entry(20 * J, auto_post='monthly')
        move.action_request_approval()
        self.approve(move)
        move.action_post()
        following = self.env['account.move'].search([('auto_post_origin_id', '=', move.id), ('state', '=', 'draft')])
        self.assertEqual(len(following), 1)
        self.assertFalse(following.entry_held)

    def test_10_credit_note(self):
        invoice = self.bill(20 * J, move_type='out_invoice')
        note = self.bill_draft(5 * J)
        self.assertEqual(note.with_user(self.payer).entry_held, 'ask')
        with self.assertRaises(UserError):
            note.action_post()
        note.with_user(self.payer).action_request_approval()
        self.approve(note)
        note.action_post()
        self.assertEqual((note.state, invoice.state), ('posted', 'posted'))
        small = self.bill_draft(4 * J)
        small.action_post()
        self.assertEqual(small.state, 'posted')

    def bill_draft(self, amount):
        return self.env['account.move'].create({'move_type': 'out_refund', 'partner_id': self.vendor.id, 'invoice_date': self.today, 'invoice_line_ids': [
            Command.create({'name': 'Retur', 'price_unit': amount, 'tax_ids': [Command.clear()]})]})

    def test_10b_rate_typed_by_hand(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        self.env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': self.env.company.id, 'name': '2020-01-01', 'inverse_company_rate': 16000})
        note = self.bill_draft(100)
        note.currency_id = usd
        self.assertFalse(note.entry_held)
        note.invoice_currency_rate = 1 / J
        self.assertEqual(note.entry_held, 'ask', 'yang dibukukan 100 juta')

    def test_11_reversing_an_invoice(self):
        invoice = self.bill(20 * J, move_type='out_invoice')
        wizard = self.env['account.move.reversal'].with_user(self.payer).with_context(active_model='account.move', active_ids=invoice.ids).create({'reason': 'Salah', 'journal_id': invoice.journal_id.id})
        note = self.env['account.move'].browse(wizard.reverse_moves()['res_id'])
        self.assertEqual((note.move_type, note.state), ('out_refund', 'draft'))
        self.assertEqual(note.with_user(self.payer).entry_held, 'ask')

    def test_12a_write_off_is_a_credit_note(self):
        invoice = self.bill(20 * J, move_type='out_invoice')
        vals = {'payment_difference_handling': 'reconcile', 'writeoff_account_id': self.expense.id, 'writeoff_label': 'Dihapus'}
        with self.assertRaisesRegex(UserError, 'Hapus Piutang'):
            self.pay(invoice, amount=1 * J, **vals)
        self.pay(invoice, amount=16 * J, **vals)
        self.assertFalse(invoice.amount_residual)

    def test_12b_status_written_directly(self):
        for move in (self.entry(20 * J), self.bill_draft(20 * J)):
            with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
                move.with_user(self.payer).write({'state': 'posted'})

    def test_12c_storno_lines_count(self):
        move = self.entry(0, line_ids=[Command.create({'name': 'a', 'account_id': self.expense.id, 'balance': 50 * J}), Command.create({'name': 'b', 'account_id': self.income.id, 'balance': -50 * J, 'is_storno': True})])
        self.assertEqual(move.entry_held, 'ask')

    def test_12d_repeating_after_approval(self):
        move = self.entry(20 * J)
        move.action_request_approval()
        self.approve(move)
        move.auto_post = 'monthly'
        with self.assertRaisesRegex(UserError, 'berulang'):
            move.action_post()

    def test_12e_request_shows_the_accounts(self):
        move = self.entry(20 * J, ref='Koreksi sewa')
        move.action_request_approval()
        reason = move._approval_requests().reason
        for text in (self.expense.code, self.income.code, 'Koreksi sewa', 'debit', 'kredit'):
            self.assertIn(text, reason)

    def test_12g_early_payment_discount(self):
        term = self.env['account.payment.term'].create({'name': '2% 10 hari', 'early_discount': True, 'discount_percentage': 2, 'discount_days': 10,
                                                        'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 30})]})
        invoice = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.vendor.id, 'invoice_date': self.today, 'invoice_payment_term_id': term.id,
                                                   'invoice_line_ids': [Command.create({'name': 'Barang', 'price_unit': 500 * J, 'tax_ids': [Command.clear()]})]})
        invoice.action_post()
        self.pay(invoice)
        self.assertFalse(invoice.amount_residual)

    def test_12f_moving_accounts_in_bulk(self):
        bill = self.bill(20 * J)
        lines = bill.invoice_line_ids
        wizard = self.env['account.automatic.entry.wizard'].with_user(self.payer).with_context(active_model='account.move.line', active_ids=lines.ids).create(
            {'action': 'change_account', 'destination_account_id': self.income.id, 'journal_id': self.general.id})
        with self.assertRaisesRegex(UserError, 'perlu disetujui'):
            wizard.do_action()

    def test_12_bills_and_invoices_are_untouched(self):
        self.assertEqual(self.bill(900 * J).state, 'posted')
        self.assertEqual(self.bill(900 * J, move_type='out_invoice').state, 'posted')

    def test_13_switched_off(self):
        self.control.write({'entry_on': False, 'credit_on': False})
        for move in (self.entry(900 * J), self.bill_draft(900 * J)):
            self.assertFalse(move.entry_held)
            move.action_post()

    def test_14_submitter_cannot_approve(self):
        self.category.approver_ids = [Command.create({'user_id': self.payer.id})]
        move = self.entry(20 * J)
        move.action_request_approval()
        with self.assertRaisesRegex(UserError, 'pengajunya sendiri'):
            move._approval_requests().with_user(self.payer).action_approve()

    def test_20_app_flows_keep_running(self):
        """Fitur yang membuat jurnal sendiri tidak tertahan walau batasnya nol."""
        self.control.write({'entry_min': 0})
        asset = self.env['account.asset'].create({'name': 'Mesin Uji', 'original_value': 48 * J, 'acquisition_date': (self.today - timedelta(days=62)).replace(day=1), 'method_number': 12, 'method_period': '1',
                                                  'account_asset_id': self.expense.id, 'account_depreciation_id': self.expense.id, 'account_depreciation_expense_id': self.expense.id, 'journal_id': self.general.id})
        asset.with_user(self.payer).validate()
        due = self.env['account.move'].search([('asset_id', '=', asset.id), ('date', '<=', self.today)])
        due.filtered(lambda move: move.state == 'draft')._post()
        self.assertEqual(set(due.mapped('state')), {'posted'})
        payment = self.direct(3 * J)
        payment.action_post()
        self.assertEqual(payment.move_id.state, 'posted')
        line = self.env['account.bank.statement.line'].with_user(self.payer).create({'journal_id': self.bank.id, 'payment_ref': 'Mutasi', 'amount': -3 * J, 'date': self.today})
        self.assertEqual(line.move_id.state, 'posted')


@tagged('post_install', '-at_install', 'clickerp_finance_control')
class TestEntryScreen(ControlCommon, HttpCase):
    """Dari mana jurnalnya ditulis dikenali dari permintaan yang sebenarnya, jadi diuji lewat server, sebagai Akuntan yang memanggil langsung."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.payer = new_test_user(cls.env, 'akuntan.uji', groups='clickerp_roles.role_accountant', name='Akuntan Uji', password='akuntan.uji-1')
        cls.control.write({'entry_on': True, 'entry_min': 10 * J, 'payment_on': True, 'payment_min': 10 * J, 'credit_on': True, 'credit_min': 5 * J})

    def call(self, model, method, args, kwargs=None):
        return self.make_jsonrpc_request(f'/web/dataset/call_kw/{model}/{method}', {'model': model, 'method': method, 'args': args, 'kwargs': kwargs or {}})

    def test_30_form_import_copy_and_program(self):
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        vals = {'move_type': 'entry', 'journal_id': self.general.id, 'date': str(self.today), 'line_ids': [
            [0, 0, {'name': 'Uji', 'account_id': self.expense.id, 'debit': 20 * J}], [0, 0, {'name': 'Uji', 'account_id': self.income.id, 'credit': 20 * J}]]}
        saved = self.call('account.move', 'web_save', [[], vals], {'specification': {'id': {}}})[0]['id']
        created = self.call('account.move', 'create', [[vals]])[0]
        copied = self.call('account.move', 'copy', [[saved]])
        copied = copied[0] if isinstance(copied, list) else copied
        rows = [['ref', 'journal_id/.id', 'line_ids/account_id/.id', 'line_ids/debit', 'line_ids/credit'], ['Impor', self.general.id, self.expense.id, 20 * J, 0], ['', '', self.income.id, 0, 20 * J]]
        imported = self.env['account.move'].with_user(self.payer).load(rows[0], [[str(cell) for cell in row] for row in rows[1:]])
        self.assertTrue(imported['ids'], imported['messages'])
        moves = self.env['account.move'].browse([saved, created, copied, *imported['ids']])
        self.env.invalidate_all()
        self.assertEqual(moves.mapped('entry_by_hand'), [True] * 4)
        for move in moves:
            with self.subTest(move=move.id), self.assertRaises(UserError):
                move.action_post()

    def test_31_app_feature_called_from_the_screen(self):
        """Tombol fitur yang membuat jurnal bukan tulisan tangan."""
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        line = self.call('account.bank.statement.line', 'create', [[{'journal_id': self.bank.id, 'payment_ref': 'Mutasi', 'amount': -30 * J, 'date': str(self.today)}]])
        move = self.env['account.bank.statement.line'].browse(line).move_id
        self.assertEqual((move.state, move.entry_by_hand), ('posted', False))

    def raw(self, amount):
        return [[0, 0, {'name': 'Uji', 'account_id': self.expense.id, 'debit': amount}], [0, 0, {'name': 'Uji', 'account_id': self.bank.default_account_id.id, 'credit': amount}]]

    def refused(self, *call):
        with self.assertRaises(JsonRpcException):
            self.call(*call)

    def test_32_hidden_in_another_document(self):
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        entry = {'move_type': 'entry', 'journal_id': self.general.id, 'date': str(self.today), 'line_ids': self.raw(30 * J)}
        try:
            self.call('res.partner', 'write', [[self.vendor.id], {'invoice_ids': [[0, 0, entry]]}])
        except JsonRpcException:
            return
        move = self.env['account.move'].search([('partner_id', '=', self.vendor.id), ('move_type', '=', 'entry')])
        self.assertTrue(move.entry_by_hand)
        self.refused('account.move', 'action_post', [move.ids])

    def test_32b_lines_sent_under_another_name(self):
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        try:
            self.call('res.partner', 'write', [[self.vendor.id], {'invoice_ids': [[0, 0, {'move_type': 'entry', 'journal_id': self.general.id}]]}])
        except JsonRpcException:
            return
        move = self.env['account.move'].search([('partner_id', '=', self.vendor.id), ('move_type', '=', 'entry')])
        self.assertEqual(len(move), 1)
        bill = self.bill(1 * J)
        self.call('account.automatic.entry.wizard', 'create', [[{'action': 'change_account', 'move_line_ids': [
            [0, 0, {'move_id': move.id, 'account_id': self.expense.id, 'debit': 30 * J}], [0, 0, {'move_id': move.id, 'account_id': self.income.id, 'credit': 30 * J}]]}]],
                  {'context': {'active_model': 'account.move.line', 'active_ids': bill.invoice_line_ids.ids}})
        self.env.invalidate_all()
        self.assertTrue(move.entry_by_hand)
        self.refused('account.move', 'action_post', [move.ids])

    def test_33_borrowed_links(self):
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        small = self.direct(1 * J)
        small.action_post()
        entry = {'move_type': 'entry', 'journal_id': self.general.id, 'date': str(self.today), 'line_ids': self.raw(30 * J)}
        self.refused('account.move', 'create', [[{**entry, 'origin_payment_id': small.id}]])
        move = self.call('account.move', 'create', [[entry]])[0]
        self.refused('account.move', 'write', [[move], {'origin_payment_id': small.id}])
        self.refused('account.move', 'write', [[move], {'state': 'posted'}])
        self.refused('account.payment', 'write', [[self.direct(30 * J).id], {'state': 'paid', 'move_id': small.move_id.id}])

    def test_34_payment_journal_edited(self):
        """Nilai di pembayaran kecil, tetapi jurnalnya memindahkan uang besar."""
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        payment = self.direct(1 * J)
        payment.action_post()
        payment.action_draft()
        self.env.flush_all()
        self.call('account.move', 'write', [[payment.move_id.id], {'line_ids': [[5], *self.raw(30 * J)]}])
        self.refused('account.payment', 'action_post', [[payment.id]])
        self.refused('account.move', 'action_post', [[payment.move_id.id]])
        for way in ('outbound', 'inbound'):
            vals = {'payment_type': way, 'partner_id': self.vendor.id, 'amount': 1 * J, 'journal_id': self.bank.id, 'line_ids': self.raw(30 * J)}
            try:
                made = self.call('account.payment', 'create', [[vals]])[0]
            except JsonRpcException:
                continue
            self.refused('account.payment', 'action_post', [[made]])

    def test_35_approved_then_journal_edited(self):
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        payment = self.pay(self.bill(20 * J))
        self.approve(payment)
        line = payment.move_id.line_ids
        self.call('account.move', 'write', [[payment.move_id.id], {'line_ids': [[1, line[0].id, {'balance': line[0].balance * 5}], [1, line[1].id, {'balance': line[1].balance * 5}]]}])
        self.refused('account.payment', 'action_post', [[payment.id]])

    def test_36_ordinary_work_still_runs(self):
        """Akuntan membayar dari layar seperti biasa."""
        self.authenticate('akuntan.uji', 'akuntan.uji-1')
        bill = self.bill(3 * J)
        wizard = self.call('account.payment.register', 'create', [[{'journal_id': self.bank.id}]], {'context': {'active_model': 'account.move', 'active_ids': bill.ids}})
        self.call('account.payment.register', 'action_create_payments', [wizard])
        self.env.invalidate_all()
        self.assertFalse(bill.amount_residual)
        payment = self.call('account.payment', 'web_save', [[], {'payment_type': 'outbound', 'partner_id': self.vendor.id, 'amount': 2 * J, 'journal_id': self.bank.id}], {'specification': {'id': {}}})[0]['id']
        self.call('account.payment', 'action_post', [[payment]])
        self.env.invalidate_all()
        self.assertEqual(self.env['account.payment'].browse(payment).state, 'paid')
