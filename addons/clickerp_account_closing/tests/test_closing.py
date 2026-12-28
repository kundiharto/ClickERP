from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_closing')
class TestClosing(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.clickerp_month_closing = False   # tahunan adalah bawaannya; bulanan diuji di test_month
        cls.y = 2034
        cls.cust = cls.env['res.partner'].create({'name': 'Pelanggan Tutup'})
        cls.Closing = cls.env['clickerp.closing']
        cls.original_lock = cls.company.fiscalyear_lock_date

    def _invoice(self, d, amount=1000000, post=True):
        m = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.cust.id, 'invoice_date': d, 'invoice_date_due': d, 'date': d,
                                             'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        if post:
            m.action_post()
        return m

    def _closing(self):
        return self.Closing.create({'date_from': date(self.y, 1, 1), 'date_to': date(self.y, 12, 31)})

    def test_checks_and_flow(self):
        inv = self._invoice(date(self.y, 3, 1))                 # piutang berumur
        draft = self._invoice(date(self.y, 4, 1), post=False)   # entri draf → galat
        c = self._closing()
        self.assertEqual(c.name, f'Penutupan Tahunan {self.y}')
        c.action_review()
        self.assertEqual(c.state, 'reviewed')
        by = {k.name.split(' (')[0]: k for k in c.check_ids}
        import ast  # noqa: PLC0415
        aged = self.env['account.move'].search(ast.literal_eval(by['Piutang Berumur'].domain))
        self.assertIn(inv, aged)                                # data contoh lain di DB dev ikut terhitung
        self.assertEqual((by['Piutang Berumur'].count, by['Piutang Berumur'].state), (len(aged), 'warning'))
        self.assertEqual(by['Entri Draf'].state, 'error')
        self.assertTrue(c.has_errors)
        self.assertGreaterEqual(c.receivable_total, 1000000)
        with self.assertRaises(UserError):
            c.action_validate()
        draft.unlink()
        c.action_validate()
        self.assertEqual(c.state, 'validated')
        c.action_reset()
        self.assertEqual(c.state, 'draft')

    def test_submit_locks_fiscal_year(self):
        # tahun lama tanpa transaksi bank belum direkonsiliasi (Odoo menolak kunci jika ada)
        c = self.Closing.create({'date_from': date(2001, 1, 1), 'date_to': date(2001, 12, 31)})
        with self.assertRaises(UserError):
            c.action_submit()                                    # belum divalidasi
        c.action_review()
        c.action_validate()
        c.action_submit()
        self.assertEqual((c.state, self.company.fiscalyear_lock_date), ('submitted', date(2001, 12, 31)))
        with self.assertRaises(UserError):
            c.action_reset()
        self.company.fiscalyear_lock_date = self.original_lock

    def test_closing_entry_moves_pl_to_earnings(self):
        self._invoice(date(self.y + 1, 5, 1), 5000000)
        c = self.Closing.create({'date_from': date(self.y + 1, 1, 1), 'date_to': date(self.y + 1, 12, 31)})
        self.assertEqual(c.profit, 5000000)
        act = c.action_closing_entry()
        move = self.env['account.move'].browse(act['res_id'])
        self.assertEqual(move.ref, f'Annual Closing {self.y + 1}')
        self.assertEqual(move.date, date(self.y + 1, 12, 31))
        self.assertTrue(move.is_move_balanced if hasattr(move, 'is_move_balanced') else True)
        self.assertEqual(sum(move.line_ids.mapped('debit')), sum(move.line_ids.mapped('credit')))
        ea = self.company.get_unaffected_earnings_account()
        self.assertEqual(move.line_ids.filtered(lambda l: l.account_id == ea).credit, 5000000)
        move.action_post()
        c.invalidate_recordset()
        self.assertEqual(c.profit, 0)                            # P&L sudah nol setelah entri penutup diposting
        with self.assertRaises(UserError):
            c.action_closing_entry()                             # tidak ganda

    def _validated(self, year):
        self._invoice(date(year, 5, 1), 5000000)
        c = self.Closing.create({'date_from': date(year, 1, 1), 'date_to': date(year, 12, 31)})
        c.action_review()
        c.action_validate()
        return c

    def test_draft_closing_entry_blocks_the_lock(self):
        """Entri penutup dibuat sesudah Validasi: selama masih draf, tahunnya tidak terkunci."""
        c = self._validated(2002)
        c.action_closing_entry()
        with self.assertRaisesRegex(UserError, 'masih draf'):
            c.action_submit()
        self.assertEqual((c.state, self.company.fiscalyear_lock_date), ('validated', self.original_lock))
        c.closing_move_id.action_post()
        c.action_submit()
        self.assertEqual((c.state, c.closing_move_id.date), ('submitted', date(2002, 12, 31)))

    def test_draft_made_after_validation_blocks_the_lock(self):
        c = self._validated(2003)
        self._invoice(date(2003, 6, 1), post=False)
        with self.assertRaisesRegex(UserError, 'Entri Draf'):
            c.action_submit()

    def test_lock_without_closing_entry_asks_first(self):
        c = self._validated(2004)
        action = c.action_submit()
        self.assertEqual((action['res_model'], c.state), ('clickerp.closing.lock', 'validated'))
        wizard = self.env[action['res_model']].browse(action['res_id'])
        self.assertIn('Belum ada entri penutup', wizard.warnings)
        wizard.action_confirm()
        self.assertEqual(c.state, 'submitted')
        self.assertIn('tanpa entri penutup', ' '.join(c.message_ids.mapped('body')))

    def test_closing_entry_without_balance_raises(self):
        c = self.Closing.create({'date_from': date(2036, 1, 1), 'date_to': date(2036, 12, 31)})
        with self.assertRaises(UserError):
            c.action_closing_entry()

    def test_validations_and_acl(self):
        with self.assertRaises(ValidationError):
            self.Closing.create({'date_from': date(2037, 12, 31), 'date_to': date(2037, 1, 1)})
        self._closing()
        with self.assertRaises(Exception):
            with self.cr.savepoint():
                self._closing()
        u = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_close', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.Closing.with_user(u).search([])

    def test_check_open_action(self):
        inv = self._invoice(date(self.y + 2, 3, 1))
        c = self.Closing.create({'date_from': date(self.y + 2, 1, 1), 'date_to': date(self.y + 2, 12, 31)})
        c.action_review()
        chk = c.check_ids.filtered(lambda k: k.name.startswith('Piutang'))
        act = chk.action_open()
        self.assertEqual(act['res_model'], 'account.move')
        self.assertIn(inv, self.env['account.move'].search(act['domain']))
