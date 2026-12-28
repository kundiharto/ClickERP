from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import RedirectWarning, UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

NUMBER = '0400012345678901'


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestFakturPajakChange(TransactionCase):
    """Faktur yang ditarik tanpa mengurus Coretax meninggalkan Faktur Pajak yang PPN-nya tetap harus disetor."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.acc_rev = cls.env['account.account'].create({'code': '999318', 'name': 'Pendapatan Uji FP', 'account_type': 'income'})
        cls.acc_cost = cls.env['account.account'].create({'code': '999319', 'name': 'Biaya Uji FP', 'account_type': 'expense'})
        cls.tax = cls.env['account.tax'].create({'name': 'PPN Jual Uji FP', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'sale', 'clickerp_ppn_kind': 'ppn'})
        cls.customer = cls.env['res.partner'].create({'name': 'Laboratorium Uji FP', 'is_company': True, 'vat': '0987654321098765'})
        cls.clerk = new_test_user(cls.env, 'petugas_faktur_uji', groups='account.group_account_invoice')

    def _posted(self, number=NUMBER, **values):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Jual', 'quantity': 1, 'price_unit': 1000, 'account_id': self.acc_rev.id, 'tax_ids': [Command.set(self.tax.ids)]})], **values})
        move.action_post()
        if number:
            move.write({'clickerp_fp_number': number, 'clickerp_fp_date': move.invoice_date})
        return move

    def _answer(self, move, answer):
        action = move.action_fp_draft()
        wizard = self.env[action['res_model']].with_context(action['context']).create({'answer' if move.clickerp_fp_number else 'answer_exported': answer})
        wizard.action_confirm()
        return self.env['clickerp.tax.fp.change'].search([('move_id', '=', move.id)], order='id desc', limit=1)

    def _document(self, move):
        return self.env['l10n_id_efaktur_coretax.document'].create({'invoice_ids': [Command.set(move.ids)]})

    # ------------------------------------------------------------------ pagar
    def test_not_withdrawn_without_an_answer(self):
        move = self._posted()
        with self.assertRaises(RedirectWarning) as stopped:
            move.button_draft()
        self.assertIn(NUMBER, stopped.exception.args[0])
        with self.assertRaises(RedirectWarning):
            move.button_cancel()
        self.assertEqual(move.state, 'posted')

    def test_exported_invoice_also_asks(self):
        move = self._posted(number=False)
        self._document(move)
        with self.assertRaises(RedirectWarning):
            move.button_draft()

    def test_other_documents_are_not_asked(self):
        plain = self._posted(number=False)
        plain.button_draft()
        self.assertEqual(plain.state, 'draft')
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.customer.id, 'invoice_date': fields.Date.today(), 'clickerp_fp_number': NUMBER,
            'invoice_line_ids': [Command.create({'name': 'Beli', 'quantity': 1, 'price_unit': 1000, 'account_id': self.acc_cost.id, 'tax_ids': [Command.clear()]})]})
        bill.action_post()
        bill.button_draft()
        self.assertEqual(bill.state, 'draft', 'nomor di tagihan pemasok adalah urusan pemasoknya')

    def test_the_answer_is_required(self):
        move = self._posted()
        action = move.action_fp_draft()
        wizard = self.env[action['res_model']].with_context(action['context']).create({})
        with self.assertRaises(UserError):
            wizard.action_confirm()
        self.assertEqual(move.state, 'posted')

    # ------------------------------------------------------------------ jawaban
    def test_replaced_keeps_the_old_number_in_the_history(self):
        move = self._posted()
        change = self._answer(move, 'replaced')
        self.assertEqual(move.state, 'draft')
        self.assertFalse(move.clickerp_fp_number)
        self.assertFalse(move.clickerp_fp_date)
        self.assertEqual((change.number, change.state, change.answered_by), (NUMBER, 'replaced', self.env.user))
        self.assertFalse(move.activity_ids)
        move.action_post()
        move.button_draft()
        self.assertEqual(move.state, 'draft', 'faktur tanpa nomor baru tidak ditanya lagi')

    def test_cancelled_releases_the_coretax_document(self):
        move = self._posted()
        self._document(move)
        self._answer(move, 'cancelled')
        self.assertFalse(move.l10n_id_coretax_document)
        move.button_cancel()
        self.assertEqual(move.state, 'cancel')
        self.assertFalse(move.clickerp_fp_open_id)

    def test_not_yet_becomes_one_dated_task(self):
        conf = self.env['clickerp.tax.config']._get()
        conf.fp_fix_days = 5
        move = self._posted()
        change = self._answer(move, 'pending')
        self.assertEqual((move.state, move.clickerp_fp_number), ('draft', NUMBER))
        self.assertEqual((change.state, change.deadline), ('pending', fields.Date.today() + timedelta(days=5)))
        self.assertEqual(move.clickerp_fp_open_id, change)
        self.assertEqual(len(move.activity_ids), 1)
        self.assertEqual(move.activity_ids.date_deadline, change.deadline)
        move.button_cancel()
        self.assertEqual(move.state, 'cancel')
        self.assertEqual(move.clickerp_fp_open_id, change, 'faktur yang dibatalkan tetap menagih urusan Coretax')
        self.assertEqual(len(move.activity_ids), 1)

    def test_the_task_goes_to_the_chosen_person(self):
        keeper = new_test_user(self.env, 'petugas_pajak_uji', groups='clickerp_l10n_id_tax.group_tax_user')
        self.env['clickerp.tax.config']._get().fp_fix_user_id = keeper
        move = self._posted()
        self._answer(move, 'pending')
        self.assertEqual(move.activity_ids.user_id, keeper)

    def test_finishing_the_task(self):
        move = self._posted()
        change = self._answer(move, 'pending')
        move.button_cancel()
        move.with_context(fp_result='cancelled').action_fp_done()
        self.assertEqual(change.state, 'cancelled')
        self.assertFalse(move.clickerp_fp_open_id)
        self.assertFalse(move.clickerp_fp_number)
        self.assertFalse(move.activity_ids)

    def test_unchanged_invoice_closes_the_task_by_itself(self):
        move = self._posted()
        change = self._answer(move, 'pending')
        move.ref = 'PO pelanggan 77'
        move.action_post()
        self.assertEqual(change.state, 'unchanged')
        self.assertEqual(move.clickerp_fp_number, NUMBER)
        self.assertFalse(move.activity_ids)

    def test_changed_invoice_keeps_the_task(self):
        move = self._posted()
        change = self._answer(move, 'pending')
        move.invoice_line_ids.price_unit = 900
        move.action_post()
        self.assertEqual(change.state, 'pending')
        self.assertEqual(len(move.activity_ids), 1)
        again = self._answer(move, 'pending')
        self.assertEqual(again, change, 'ditarik lagi tidak membuat tugas kedua')
        self.assertEqual(len(move.activity_ids), 1)

    def test_never_uploaded(self):
        move = self._posted(number=False)
        self._document(move)
        change = self._answer(move, 'never')
        self.assertEqual((move.state, change.state), ('draft', 'never'))
        self.assertFalse(move.l10n_id_coretax_document)
        numbered = self._posted()
        with self.assertRaises(UserError):
            numbered._clickerp_fp_withdraw('never')

    # ------------------------------------------------------------------ orang dan layar
    def test_billing_clerk_can_do_it(self):
        move = self._posted().with_user(self.clerk)
        self.assertTrue(move.clickerp_fp_live)
        action = move.action_fp_draft()
        wizard = Form(self.env[action['res_model']].with_user(self.clerk).with_context(action['context']))
        wizard.answer = 'pending'
        wizard.save().action_confirm()
        self.assertEqual(move.state, 'draft')
        with self.assertRaises(UserError):
            move.clickerp_fp_open_id.write({'state': 'cancelled'})

    def test_closing_the_period_asks_about_it(self):
        move = self._posted()
        self._answer(move, 'pending')
        move.button_cancel()
        day = move.invoice_date
        self.env['clickerp.tax.vat.period'].search([]).filtered(lambda p: p.date_from <= day <= p.date_to and p.state == 'draft').unlink()
        period = self.env['clickerp.tax.vat.period'].create({'year': day.year, 'month': str(day.month)})
        self.assertEqual(period.fp_open_count, 1)
        self.assertIn('Coretax', period._issue_summary())
