from datetime import timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from .common import MoneyCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestFundCase(MoneyCommon):
    """Status mengikuti jurnalnya; petugas hanya menambah penanggung jawab, tenggat, bukti, dan keputusan."""

    def test_only_what_normal_matching_left_becomes_a_case(self):
        invoice = self._inv(self.andal, 150000)
        fresh, old, matched, out = self._in(1000, 'BARU'), self._in(2000, 'LAMA'), self._in(150000, 'COCOK'), self._in(-3000, 'KELUAR')
        matched.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        self.env.flush_all()
        self.env.cr.execute('UPDATE account_bank_statement_line SET create_date = %s WHERE id IN %s', [fields.Datetime.now() - timedelta(days=2), (old | matched | out)._ids])
        self.env.invalidate_all()
        self.Case._cron_collect()
        self.assertTrue(old.fund_case_ids)
        self.assertFalse((fresh | matched | out).fund_case_ids)
        self.Case._cron_collect()
        self.assertEqual(len(old.fund_case_ids), 1, 'dijalankan dua kali tidak menggandakan')
        self.Case.with_user(self.staff).action_collect()
        self.assertTrue(fresh.fund_case_ids, 'tombolnya tidak menunggu masa tenggang')

    def test_flow_from_new_to_closed_and_back(self):
        case = self._case(self._in(500000, 'TANPA NAMA'))
        self.assertEqual((case.state, case.level, case.deadline), ('new', 'none', self.today + timedelta(days=3)))
        case.action_investigate()
        self.assertEqual((case.state, case.user_id), ('investigating', self.staff))
        self.assertEqual(case.activity_ids.user_id, self.staff)
        self._owner(case, self.andal)
        self.assertEqual((case.state, case.partner_id, case.confirmed_by_id, case.activity_ids.ids), ('identified', self.andal, self.staff, []))
        invoice = self._inv(self.andal, 500000)
        line = case.statement_line_id
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        self.assertEqual((case.state, case.open_amount), ('closed', 0))
        line.clickerp_undo()
        self.assertEqual((case.state, case.open_amount), ('identified', 500000), 'pencocokan dibatalkan: kasusnya terbuka lagi')

    def test_partly_used_money(self):
        invoice, line = self._inv(self.andal, 300000), self._in(500000, 'TANPA NAMA')
        case = self._case(line)
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        self.assertEqual((case.state, case.open_amount), ('matching', 200000))

    def test_deadline_passes(self):
        case = self._case(self._in(500000, 'TANPA NAMA'))
        with freeze_time(self.today + timedelta(days=5)):
            self.Case._cron_collect()
            self.assertEqual(case.state, 'unresolved')
            case.action_investigate()
            self.assertEqual((case.state, case.deadline), ('investigating', self.today + timedelta(days=3)))

    def test_match_best(self):
        invoice = self._inv(self.andal, 1200000)
        case = self._case(self._in(1200000, f'TRF {invoice.name}'))
        self.assertEqual((case.state, case.level), ('candidate', 'exact'))
        case.action_match_best()
        self.assertEqual((case.state, case.partner_id, case.basis, invoice.payment_state), ('closed', self.andal, 'reference', 'paid'))
        with self.assertRaisesRegex(UserError, 'berstatus Selesai'):
            case.action_match_best()

    def test_match_best_refuses_a_stale_or_weak_candidate(self):
        invoice = self._inv(self.andal, 1200000)
        case = self._case(self._in(1200000, f'TRF {invoice.name}'))
        self._in(1200000, 'LAIN').clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        self.assertEqual(case.level, 'exact', 'ringkasannya memang sudah basi')
        with self.assertRaisesRegex(UserError, 'tidak lagi cukup kuat'):
            case.action_match_best()
        self.assertFalse(case.statement_line_id.is_reconciled)

    def test_match_best_keeps_the_rest_as_credit(self):
        invoice = self._inv(self.andal, 1000000)
        self.env['res.partner.bank'].create({'account_number': '4040', 'partner_id': self.andal.id})
        line = self._in(1250000, f'TRF {invoice.name}', account_number='4040')
        case = self._case(line)
        self.assertEqual((case.level, case.finding), ('strong', 'overpaid'))
        owner = case.env['clickerp.fund.owner'].browse(case.action_owner()['res_id'])
        self.assertEqual((owner.partner_id, owner.basis), (self.andal, 'reference'), 'yang sudah terbukti tidak ditanyakan lagi')
        case.action_match_best()
        rest = line.move_id.line_ids.filtered(lambda aml: aml.account_id.account_type == 'asset_receivable' and not aml.reconciled)
        self.assertEqual((case.state, rest.partner_id, rest.balance), ('closed', self.andal, -250000))
        self._inv(self.andal, 90000)
        action = self.env.ref('clickerp_money_control.action_credit')
        self.assertIn(rest, self.env['account.move.line'].search(safe_eval(action.domain)))
        self.assertEqual(rest.money_other_due, 90000)

    def test_dispute_blocks_matching(self):
        invoice = self._inv(self.andal, 1200000)
        case = self._case(self._in(1200000, f'TRF {invoice.name}'))
        wizard = case.env['clickerp.fund.note'].browse(case.action_dispute()['res_id'])
        with self.assertRaisesRegex(UserError, 'alasannya'):
            wizard.action_confirm()
        wizard.note = 'Dua pelanggan mengaku'
        wizard.action_confirm()
        self.assertEqual((case.state, case.dispute_reason), ('disputed', 'Dua pelanggan mengaku'))
        with self.assertRaises(UserError):
            case.action_match_best()
        case.action_investigate()
        self.assertEqual(case.state, 'investigating')

    def test_owner_needs_proof_and_can_be_withdrawn(self):
        case = self._case(self._in(500000, 'TANPA NAMA'))
        with self.assertRaisesRegex(UserError, 'Tulis buktinya'):
            self._owner(case, self.andal, note=False)
        self._owner(case, self.andal)
        wizard = case.env['clickerp.fund.note'].browse(case.action_clear_owner()['res_id'])
        wizard.note = 'Salah pilih'
        wizard.action_confirm()
        self.assertEqual((case.partner_id.id, case.state, case.statement_line_id.partner_id.id), (False, 'investigating', False))

    def test_sales_answer(self):
        case = self._case(self._in(500000, 'TANPA NAMA', account_number='123123'))
        wizard = case.env['clickerp.fund.note'].browse(case.action_ask()['res_id'])
        wizard.write({'user_id': self.seller.id, 'note': 'Kenal?'})
        wizard.action_confirm()
        asked = case.with_user(self.seller)
        self.assertTrue(asked.can_answer)
        self.assertEqual(asked.activity_ids.user_id, self.seller)
        answer = asked.env['clickerp.fund.answer'].browse(asked.action_answer()['res_id'])
        self.assertEqual((answer.amount, answer.label), (500000, 'TANPA NAMA'))
        with self.assertRaisesRegex(UserError, 'Pilih pelanggannya'):
            answer.action_known()
        answer.write({'partner_id': self.bintang.id, 'note': 'Untuk pesanan minggu lalu'})
        answer.action_known()
        self.assertEqual((case.answer, case.answer_partner_id, case.partner_id.id, case.activity_ids.ids), ('yes', self.bintang, False, []), 'jawaban bukan keputusan')
        with self.assertRaises(UserError):
            asked.action_answer()
        self.assertEqual(case.env['clickerp.fund.owner'].browse(case.action_owner()['res_id']).partner_id, self.bintang, 'tetapi mengisi jendelanya')

    def test_opened_from_reconciliation_once(self):
        line = self._in(500000, 'TANPA NAMA')
        self.assertEqual(self._case(line), self._case(line, self.other))
        with self.assertRaises(UserError):
            self._in(-5000, 'KELUAR').with_user(self.staff).action_money_case()
        action = self._case(line).action_open_matching()
        self.assertEqual(action['context'], {'journal_id': self.journal.id, 'line_id': line.id})

    def test_deadline_and_age_follow_the_calendar(self):
        case = self._case(self._in(500000, 'TANPA NAMA', self.today - timedelta(days=5)))
        self.assertEqual(case.age, '1')
        with freeze_time(self.today + timedelta(days=30)):
            self.Case._cron_collect()
            self.assertEqual(case.age, '3')
