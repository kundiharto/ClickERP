from datetime import date

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_account_deferred.models.spread import remaining_after, spread


@tagged('post_install', '-at_install', 'clickerp_account_deferred')
class TestDeferred(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.acc_prepaid = A.create({'code': '999201', 'name': 'Biaya Dibayar di Muka Uji', 'account_type': 'asset_current'})
        cls.acc_unearned = A.create({'code': '999202', 'name': 'Pendapatan Diterima di Muka Uji', 'account_type': 'liability_current'})
        cls.acc_exp = A.create({'code': '999203', 'name': 'Beban Sewa Uji', 'account_type': 'expense'})
        cls.acc_rev = A.create({'code': '999204', 'name': 'Pendapatan Langganan Uji', 'account_type': 'income'})
        cls.journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.company = cls.env.company
        cls.company.write({'deferred_expense_account_id': cls.acc_prepaid.id, 'deferred_expense_journal_id': cls.journal.id,
                           'generate_deferred_expense_entries_method': 'on_validation', 'deferred_expense_amount_computation_method': 'month',
                           'deferred_revenue_account_id': cls.acc_unearned.id, 'deferred_revenue_journal_id': cls.journal.id,
                           'generate_deferred_revenue_entries_method': 'on_validation', 'deferred_revenue_amount_computation_method': 'month'})
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemilik Gedung'})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Langganan'})

    def _doc(self, move_type, amount, start, end, inv_date, account=None, post=True):
        acc = account or (self.acc_exp if move_type.startswith('in_') else self.acc_rev)
        m = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (self.vendor if move_type.startswith('in_') else self.customer).id, 'invoice_date': inv_date, 'date': inv_date,
            'invoice_line_ids': [(0, 0, {'name': 'Sewa/Langganan', 'quantity': 1, 'price_unit': amount, 'account_id': acc.id, 'tax_ids': [(5,)],
                                         'deferred_start_date': start, 'deferred_end_date': end})]})
        if post:
            m.action_post()
        return m

    def _net(self, account, upto=None, moves=None):
        dom = [('account_id', '=', account.id), ('parent_state', '=', 'posted')]
        if upto:
            dom.append(('date', '<=', upto))
        lines = self.env['account.move.line'].search(dom)
        if moves is not None:
            lines = lines.filtered(lambda l: l.move_id in moves)
        return sum(lines.mapped('balance'))

    # ------------------------------------------------------------------ penyebaran
    def test_spread_methods(self):
        s, e = date(2031, 1, 16), date(2031, 3, 31)
        for method in ('day', 'month', 'full_months'):
            parts = spread(3000000, s, e, method)
            self.assertAlmostEqual(sum(a for _d, a in parts), 3000000.0, msg=method)
            self.assertEqual([d for d, _a in parts], [date(2031, 1, 31), date(2031, 2, 28), date(2031, 3, 31)])
        self.assertEqual([a for _d, a in spread(3000000, s, e, 'full_months')], [1000000.0] * 3)
        d = [a for _d, a in spread(3000000, s, e, 'day')]
        self.assertAlmostEqual(d[0], 3000000 * 16 / 75, places=2)            # 16 hari dari 75 hari
        m = [a for _d, a in spread(3000000, s, e, 'month')]
        self.assertAlmostEqual(m[0], 3000000 * (16 / 31) / (2 + 16 / 31), places=2)
        self.assertAlmostEqual(remaining_after(3000000, s, e, 'full_months', date(2031, 1, 31)), 2000000.0)
        with self.assertRaises(ValueError):
            spread(1, e, s)

    # ------------------------------------------------------------------ beban
    def test_vendor_bill_expense_deferral_entries(self):
        bill = self._doc('in_invoice', 6000000, date(2031, 1, 1), date(2031, 6, 30), date(2031, 1, 5))
        moves = bill.deferred_move_ids.sorted('date')
        self.assertEqual(len(moves), 7)                                  # 1 penangguhan + 6 bulanan
        self.assertEqual(set(moves.mapped('state')), {'draft'})
        self.assertEqual(bill.deferred_move_count, 6 + 1)
        defer = moves[0]
        self.assertEqual((defer.date, sum(defer.line_ids.mapped('debit'))), (date(2031, 1, 5), 6000000.0))
        self.assertEqual(defer.line_ids.filtered('debit').account_id, self.acc_prepaid)   # beban → penangguhan
        monthly = moves[1:]
        self.assertEqual(set(monthly.mapped('amount_total')), {1000000.0})
        self.assertEqual(monthly[0].line_ids.filtered('debit').account_id, self.acc_exp)  # pengakuan: Dr beban
        moves.action_post()
        # beban bersih per Maret = 3 bulan; akun penangguhan = 3 bulan tersisa
        self.assertAlmostEqual(self._net(self.acc_exp, date(2031, 3, 31)), 6000000 - 6000000 + 3000000)
        self.assertAlmostEqual(self._net(self.acc_prepaid, date(2031, 3, 31)), 3000000)
        self.assertAlmostEqual(self._net(self.acc_prepaid), 0.0)                          # akhir periode: habis diakui
        self.assertAlmostEqual(self._net(self.acc_exp), 6000000)

    def test_revenue_deferral_entries_and_refund(self):
        inv = self._doc('out_invoice', 12000000, date(2031, 1, 1), date(2031, 12, 31), date(2031, 1, 10))
        moves = inv.deferred_move_ids.sorted('date')
        self.assertEqual(len(moves), 13)
        self.assertEqual(moves[0].line_ids.filtered('credit').account_id, self.acc_unearned)    # pendapatan → kewajiban
        self.assertEqual(moves[1].line_ids.filtered('credit').account_id, self.acc_rev)         # pengakuan: Cr pendapatan
        moves.action_post()
        self.assertAlmostEqual(-self._net(self.acc_rev, date(2031, 6, 30)), 12000000 - 12000000 + 6000000)
        self.assertAlmostEqual(-self._net(self.acc_unearned, date(2031, 6, 30)), 6000000)
        # nota kredit membalik arah
        cn = self._doc('out_refund', 1200000, date(2031, 1, 1), date(2031, 12, 31), date(2031, 2, 1))
        cn_moves = cn.deferred_move_ids.sorted(lambda m: (m.date, m.id))
        self.assertEqual(cn_moves[0].line_ids.filtered('debit').account_id, self.acc_unearned)
        # bagian Januari (sebelum tanggal dokumen 1 Feb) dibukukan pada tanggal dokumen, bukan mundur ke 31 Jan
        self.assertTrue(all(m.date >= date(2031, 2, 1) for m in cn_moves))
        self.assertEqual(len(cn_moves), 13)       # 1 penangguhan + 12 pengakuan (Jan digeser ke 1 Feb; Feb..Des tetap akhir bulan)
        self.assertEqual(cn_moves[1].date, date(2031, 2, 1))

    def test_no_dates_no_entries_and_invalid_period(self):
        bill = self._doc('in_invoice', 100000, False, False, date(2031, 2, 1))
        self.assertFalse(bill.deferred_move_ids)
        with self.assertRaises(UserError):
            self._doc('in_invoice', 100000, date(2031, 5, 1), date(2031, 4, 1), date(2031, 5, 1))

    def test_missing_configuration_blocks_posting(self):
        self.company.deferred_expense_account_id = False
        try:
            with self.assertRaises(UserError):
                self._doc('in_invoice', 1000000, date(2031, 1, 1), date(2031, 3, 31), date(2031, 1, 5))
        finally:
            self.company.deferred_expense_account_id = self.acc_prepaid

    def test_reset_to_draft_rules(self):
        bill = self._doc('in_invoice', 600000, date(2031, 1, 1), date(2031, 3, 31), date(2031, 1, 5))
        ids = bill.deferred_move_ids.ids
        bill.button_draft()
        self.assertFalse(self.env['account.move'].browse(ids).exists())          # draf ikut terhapus
        bill.action_post()
        bill.deferred_move_ids.sorted('date')[0].action_post()
        with self.assertRaises(UserError):
            bill.button_draft()                                                   # sudah ada yang diposting

    def test_cron_posts_due_entries_only(self):
        today = date.today()
        bill = self._doc('in_invoice', 1200000, date(2026, 10, 1), date(2027, 3, 31), date(2026, 10, 2))
        self.env['account.move']._cron_post_deferred()
        states = {m.date: m.state for m in bill.deferred_move_ids}
        self.assertTrue(all(st == 'posted' for d, st in states.items() if d <= today))
        self.assertTrue(any(st == 'draft' for d, st in states.items() if d > today))

    # ------------------------------------------------------------------ mode manual
    def test_manual_grouped_entry_with_reversal(self):
        self.company.generate_deferred_expense_entries_method = 'manual'
        try:
            bill = self._doc('in_invoice', 6000000, date(2031, 1, 1), date(2031, 6, 30), date(2031, 1, 5))
            self.assertFalse(bill.deferred_move_ids)                                # tidak ada entri otomatis
            moves = self.env['account.move'].clickerp_generate_grouped_deferred('expense', date(2031, 2, 14))
            first, rev = moves.sorted('date')
            self.assertEqual((first.date, rev.date), (date(2031, 2, 28), date(2031, 3, 1)))
            self.assertAlmostEqual(sum(first.line_ids.mapped('debit')), 4000000.0)  # 4 bulan tersisa setelah Februari
            self.assertEqual(first.line_ids.filtered('debit').account_id, self.acc_prepaid)
            self.assertEqual(rev.line_ids.filtered('debit').account_id, self.acc_exp)  # pembalikan
            with self.assertRaises(UserError):
                self.env['account.move'].clickerp_generate_grouped_deferred('expense', date(2031, 2, 28))   # sudah dibuat
            with self.assertRaises(UserError):
                self.env['account.move'].clickerp_generate_grouped_deferred('expense', date(2032, 12, 31))  # tak ada yang tersisa
        finally:
            self.company.generate_deferred_expense_entries_method = 'on_validation'

    # ------------------------------------------------------------------ laporan
    def test_report_rows_unfold_and_generate_button(self):
        bill = self._doc('in_invoice', 6000000, date(2031, 1, 1), date(2031, 6, 30), date(2031, 1, 5))
        rep = self.env['account.report'].clickerp_by_key('beban_ditangguhkan')
        data = rep.clickerp_get_report({'date_to': '2031-03-31'})
        row = next(l for l in data['lines'] if 'Beban Sewa Uji' in l['name'])
        total, before, cur, after = [c['raw'] for c in row['columns']]
        self.assertEqual((total, before, cur, after), (6000000.0, 2000000.0, 1000000.0, 3000000.0))
        kids = rep.clickerp_unfold({'date_to': '2031-03-31'}, row['unfold_token'])
        self.assertIn(bill.name, kids[0]['name'])
        self.assertEqual(data['actions'], [])                                      # mode otomatis: tanpa tombol
        self.company.generate_deferred_expense_entries_method = 'manual'
        try:
            self.assertEqual(rep.clickerp_get_report({'date_to': '2031-03-31'})['actions'][0]['key'], 'generate')
            with self.assertRaises(UserError):
                rep.clickerp_custom_action({'date_to': '2031-03-31'}, 'tidak_ada')
        finally:
            self.company.generate_deferred_expense_entries_method = 'on_validation'
        inv = self._doc('out_invoice', 1200000, date(2031, 1, 1), date(2031, 12, 31), date(2031, 1, 5))
        rrep = self.env['account.report'].clickerp_by_key('pendapatan_ditangguhkan')
        rdata = rrep.clickerp_get_report({'date_to': '2031-06-30'})
        rrow = next(l for l in rdata['lines'] if 'Pendapatan Langganan Uji' in l['name'])
        self.assertEqual([c['raw'] for c in rrow['columns']], [1200000.0, 500000.0, 100000.0, 600000.0])
        self.assertTrue(inv)

    def test_smart_button_action(self):
        bill = self._doc('in_invoice', 300000, date(2031, 1, 1), date(2031, 3, 31), date(2031, 1, 5))
        act = bill.action_view_deferred_moves()
        self.assertEqual(set(act['domain'][0][2]), set(bill.deferred_move_ids.ids))
