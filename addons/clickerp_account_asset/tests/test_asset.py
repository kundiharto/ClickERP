from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_account_asset.models.depreciation import compute_board


@tagged('post_install', '-at_install', 'clickerp_account_asset')
class TestAsset(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        A = cls.env['account.account']
        cls.acc_asset = A.create({'code': '999101', 'name': 'Aset Tetap Uji', 'account_type': 'asset_fixed'})
        cls.acc_accum = A.create({'code': '999102', 'name': 'Akumulasi Penyusutan Uji', 'account_type': 'asset_fixed'})
        cls.acc_exp = A.create({'code': '999103', 'name': 'Beban Penyusutan Uji', 'account_type': 'expense_depreciation'})
        cls.acc_loss = A.create({'code': '999104', 'name': 'Rugi Pelepasan Uji', 'account_type': 'expense'})
        cls.acc_gain = A.create({'code': '999105', 'name': 'Laba Pelepasan Uji', 'account_type': 'income_other'})
        cls.journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Aset'})
        cls.customer = cls.env['res.partner'].create({'name': 'Pembeli Aset'})

    def _asset(self, value=12000000, salvage=0, number=12, period='1', method='linear', acq=date(2030, 1, 15), validate=True, **kw):
        vals = {'name': 'Laptop Uji', 'original_value': value, 'salvage_value': salvage, 'method': method, 'method_number': number, 'method_period': period,
                'acquisition_date': acq, 'account_asset_id': self.acc_asset.id, 'account_depreciation_id': self.acc_accum.id,
                'account_depreciation_expense_id': self.acc_exp.id, 'journal_id': self.journal.id}
        vals.update(kw)
        a = self.env['account.asset'].create(vals)
        if validate:
            a.validate()
        return a

    # ------------------------------------------------------------------ papan
    def test_linear_monthly_board(self):
        a = self._asset()
        moves = a.depreciation_move_ids.sorted('date')
        self.assertEqual(a.state, 'open')
        self.assertEqual(len(moves), 12)
        self.assertEqual(set(moves.mapped('amount_total')), {1000000.0})
        self.assertEqual((moves[0].date, moves[-1].date), (date(2030, 1, 31), date(2030, 12, 31)))
        self.assertEqual(set(moves.mapped('state')), {'draft'})
        # akun: debit beban, kredit akumulasi
        ln = moves[0].line_ids
        self.assertEqual(ln.filtered(lambda l: l.debit).account_id, self.acc_exp)
        self.assertEqual(ln.filtered(lambda l: l.credit).account_id, self.acc_accum)

    def test_salvage_value_excluded(self):
        a = self._asset(value=12000000, salvage=2000000, number=10)
        self.assertAlmostEqual(sum(a.depreciation_move_ids.mapped('amount_total')), 10000000)
        self.assertEqual(len(a.depreciation_move_ids), 10)

    def test_yearly_period(self):
        a = self._asset(value=5000000, number=5, period='12', acq=date(2030, 3, 10))
        moves = a.depreciation_move_ids.sorted('date')
        self.assertEqual([m.date for m in moves][:2], [date(2031, 2, 28), date(2032, 2, 29)])
        self.assertEqual(set(moves.mapped('amount_total')), {1000000.0})

    def test_degressive_methods_sum_to_total(self):
        for method in ('degressive', 'degressive_then_linear'):
            board = compute_board(1000000, method, 5, 12, date(2030, 1, 1), factor=0.4)
            self.assertAlmostEqual(sum(a for _d, a in board), 1000000.0, places=2, msg=method)
        dg = compute_board(1000000, 'degressive', 5, 12, date(2030, 1, 1), factor=0.4)
        dl = compute_board(1000000, 'degressive_then_linear', 5, 12, date(2030, 1, 1), factor=0.4)
        self.assertEqual([a for _d, a in dg][:3], [400000.0, 240000.0, 144000.0])
        self.assertEqual([a for _d, a in dl][3:], [108000.0, 108000.0])   # beralih ke garis lurus
        a = self._asset(method='degressive_then_linear', number=5, period='12', method_progress_factor=0.4, value=1000000)
        self.assertAlmostEqual(sum(a.depreciation_move_ids.mapped('amount_total')), 1000000.0)

    def test_daily_prorata_adds_partial_period(self):
        a = self._asset(number=12, acq=date(2030, 1, 16), prorata_computation_type='daily_computation', prorata_date=date(2030, 1, 16))
        moves = a.depreciation_move_ids.sorted('date')
        self.assertEqual(len(moves), 13)
        self.assertAlmostEqual(moves[0].amount_total, 12000000 / 12 * 16 / 31, places=2)
        self.assertAlmostEqual(sum(moves.mapped('amount_total')), 12000000.0)

    def test_no_depreciation_method(self):
        a = self._asset(method='no')
        self.assertFalse(a.depreciation_move_ids)

    # ------------------------------------------------------------------ posting
    def test_post_due_entries_and_book_value(self):
        a = self._asset(acq=date(2024, 1, 1))     # seluruh jadwal sudah lewat (sebelum hari ini)
        a.action_post_due()
        self.assertEqual(set(a.depreciation_move_ids.mapped('state')), {'posted'})
        self.assertAlmostEqual(a.depreciated_value, 12000000)
        self.assertAlmostEqual(a.book_value, 0.0)
        bal = sum(self.env['account.move.line'].search([('account_id', '=', self.acc_accum.id), ('asset_ids', '=', False)]).filtered(
            lambda l: l.move_id.asset_id == a).mapped('balance'))
        self.assertAlmostEqual(bal, -12000000)

    def test_cron_posts_only_due_entries(self):
        a = self._asset(acq=date(2026, 12, 1), number=12)   # periode berjalan; sebagian di masa depan
        self.env['account.asset']._cron_post_depreciation()
        posted = a.depreciation_move_ids.filtered(lambda m: m.state == 'posted')
        self.assertTrue(all(m.date <= date.today() for m in posted))
        self.assertTrue(any(m.state == 'draft' for m in a.depreciation_move_ids))

    # ------------------------------------------------------------------ jeda, ubah, lepas
    def test_pause_and_resume(self):
        a = self._asset(acq=date(2029, 1, 1), number=12)
        a.depreciation_move_ids.sorted('date')[:3].action_post()
        a.action_pause()
        self.assertEqual((a.state, len(a._draft_depreciation())), ('paused', 0))
        a.action_resume()
        self.assertEqual(a.state, 'open')
        self.assertEqual(len(a._draft_depreciation()), 9)                       # 12 − 3 diposting
        self.assertAlmostEqual(sum(a.depreciation_move_ids.mapped('amount_total')), 12000000.0, places=2)

    def test_modify_duration_and_salvage(self):
        a = self._asset(acq=date(2029, 1, 1), number=12)
        a.depreciation_move_ids.sorted('date')[:3].action_post()
        wiz = self.env['account.asset.modify'].create({'asset_id': a.id, 'date': date(2029, 3, 31), 'method_number': 6, 'salvage_value': 1200000})
        wiz.action_modify()
        self.assertEqual(len(a._draft_depreciation()), 6)
        self.assertAlmostEqual(sum(a.depreciation_move_ids.mapped('amount_total')), 12000000 - 1200000, places=2)
        self.assertEqual(a.method_number, 9)
        with self.assertRaises(UserError):
            self.env['account.asset.modify'].create({'asset_id': a.id, 'date': date(2029, 4, 30), 'method_number': 0, 'salvage_value': 0}).action_modify()

    def test_dispose_books_loss_and_closes(self):
        a = self._asset(acq=date(2029, 1, 1), number=12)
        wiz = self.env['account.asset.sell'].create({'asset_id': a.id, 'action': 'dispose', 'date': date(2029, 3, 31),
                                                     'loss_account_id': self.acc_loss.id, 'gain_account_id': self.acc_gain.id})
        wiz.action_confirm()
        self.assertEqual((a.state, a.disposal_date), ('close', date(2029, 3, 31)))
        self.assertEqual(len(a._draft_depreciation()), 0)
        move = a.depreciation_move_ids.filtered(lambda m: m.asset_move_type == 'disposal')
        self.assertEqual(move.state, 'posted')
        by_acc = {l.account_id: l.balance for l in move.line_ids}
        self.assertAlmostEqual(by_acc[self.acc_accum], 3000000)            # akumulasi 3 bulan di-debit
        self.assertAlmostEqual(by_acc[self.acc_asset], -12000000)          # nilai perolehan di-kredit
        self.assertAlmostEqual(by_acc[self.acc_loss], 9000000)             # rugi = nilai buku
        self.assertAlmostEqual(sum(by_acc.values()), 0.0)

    def test_sell_with_invoice_line_books_gain(self):
        a = self._asset(acq=date(2029, 1, 1), number=12)
        inv = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': date(2029, 3, 31), 'date': date(2029, 3, 31),
                                               'invoice_line_ids': [(0, 0, {'name': 'Jual laptop', 'quantity': 1, 'price_unit': 10000000,
                                                                            'account_id': self.acc_asset.id, 'tax_ids': [(5,)]})]})
        inv.action_post()
        line = inv.line_ids.filtered(lambda l: l.account_id == self.acc_asset)
        self.env['account.asset.sell'].create({'asset_id': a.id, 'action': 'sell', 'date': date(2029, 3, 31), 'invoice_id': inv.id, 'invoice_line_id': line.id,
                                               'gain_account_id': self.acc_gain.id, 'loss_account_id': self.acc_loss.id}).action_confirm()
        move = a.depreciation_move_ids.filtered(lambda m: m.asset_move_type == 'disposal')
        by_acc = {l.account_id: l.balance for l in move.line_ids}
        self.assertAlmostEqual(by_acc[self.acc_gain], -1000000)            # nilai buku 9.000.000, harga jual 10.000.000
        self.assertAlmostEqual(by_acc[self.acc_asset], -2000000)           # 12.000.000 − 10.000.000 (sisanya sudah dikredit faktur)
        self.assertAlmostEqual(sum(by_acc.values()), 0.0)
        # akun baris faktur harus akun aset
        a2 = self._asset(acq=date(2029, 1, 1))
        bad = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': date(2029, 3, 31), 'date': date(2029, 3, 31),
                                               'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': 1, 'tax_ids': [(5,)]})]})
        bad.action_post()
        with self.assertRaises(UserError):
            self.env['account.asset.sell'].create({'asset_id': a2.id, 'action': 'sell', 'date': date(2029, 3, 31),
                                                   'invoice_line_id': bad.invoice_line_ids[:1].id}).action_confirm()

    # ------------------------------------------------------------------ dari tagihan vendor & item jurnal
    def _model(self):
        return self.env['account.asset'].create({
            'name': 'Model Laptop 3 Tahun', 'state': 'model', 'method': 'linear', 'method_number': 36, 'method_period': '1',
            'account_asset_id': self.acc_asset.id, 'account_depreciation_id': self.acc_accum.id,
            'account_depreciation_expense_id': self.acc_exp.id, 'journal_id': self.journal.id})

    def _bill(self, qty=1, price=6000000):
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': date(2030, 5, 20), 'date': date(2030, 5, 20),
                                                'invoice_line_ids': [(0, 0, {'name': 'Laptop kantor', 'quantity': qty, 'price_unit': price, 'account_id': self.acc_asset.id, 'tax_ids': [(5,)]})]})
        return bill

    def test_vendor_bill_creates_and_validates_asset(self):
        self.acc_asset.write({'create_asset': 'validate', 'asset_model_id': self._model().id})
        bill = self._bill()
        bill.action_post()
        asset = bill.line_ids.asset_ids
        self.assertEqual((len(asset), asset.state, asset.original_value, asset.acquisition_date), (1, 'open', 6000000.0, date(2030, 5, 20)))
        self.assertEqual(len(asset.depreciation_move_ids), 36)
        self.assertEqual(asset.name, 'Laptop kantor')
        with self.assertRaises(UserError):
            bill.button_draft()          # aset berjalan menahan reset tagihan

    def test_vendor_bill_draft_mode_and_reset(self):
        self.acc_asset.write({'create_asset': 'draft', 'asset_model_id': self._model().id})
        bill = self._bill()
        bill.action_post()
        asset = bill.line_ids.asset_ids
        self.assertEqual(asset.state, 'draft')
        bill.button_draft()
        self.assertFalse(asset.exists())                                   # aset draf ikut terhapus

    def test_multiple_assets_per_line(self):
        self.acc_asset.write({'create_asset': 'draft', 'asset_model_id': self._model().id, 'multiple_assets_per_line': True})
        bill = self._bill(qty=3, price=1000000)
        bill.action_post()
        assets = bill.line_ids.asset_ids
        self.assertEqual((len(assets), set(assets.mapped('original_value'))), (3, {1000000.0}))

    def test_create_assets_from_journal_items(self):
        self.acc_asset.create_asset = 'no'
        bill = self._bill()
        bill.action_post()
        line = bill.line_ids.filtered(lambda l: l.account_id == self.acc_asset)
        res = line.action_clickerp_create_asset()
        asset = self.env['account.asset'].browse(res['domain'][0][2])
        self.assertEqual((asset.original_value, asset.state, asset.account_asset_id), (6000000.0, 'draft', self.acc_asset))
        with self.assertRaises(UserError):
            bill.line_ids.filtered(lambda l: l.credit).action_clickerp_create_asset()

    # ------------------------------------------------------------------ validasi & hak akses
    def test_constraints_and_state_rules(self):
        with self.assertRaises(ValidationError):
            self._asset(value=1000, salvage=5000, validate=False)
        a = self.env['account.asset'].create({'name': 'Tanpa akun', 'original_value': 1000, 'method_number': 3})
        with self.assertRaises(UserError):
            a.validate()
        b = self._asset(acq=date(2029, 1, 1))
        b.depreciation_move_ids.sorted('date')[:1].action_post()
        with self.assertRaises(UserError):
            b.action_cancel()
        with self.assertRaises(UserError):
            b.action_set_to_draft()
        c = self._asset()
        c.action_set_to_draft()
        self.assertEqual((c.state, len(c.depreciation_move_ids)), ('draft', 0))
        c.action_cancel()
        self.assertEqual(c.state, 'cancelled')
        with self.assertRaises(UserError):
            self._asset(validate=False).action_pause()

    def test_user_without_accounting_rights_denied(self):
        user = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_as', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['account.asset'].with_user(user).create({'name': 'x'})


@tagged('post_install', '-at_install', 'clickerp_account_asset', 'zf_gate')
class TestModelDoesNotOverwrite(TransactionCase):
    """Memilih model aset hanya mengisi yang belum diisi pengguna (ZF-026)."""

    def test_keeps_manual_account_and_method_number(self):
        A = self.env['account.account']
        mine = A.create({'code': '999201', 'name': 'Aset Pilihan Manual', 'account_type': 'asset_fixed'})
        theirs = A.create({'code': '999202', 'name': 'Aset Model', 'account_type': 'asset_fixed'})
        journal = self.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', self.env.company.id)], limit=1)
        model = self.env['account.asset'].create({'name': 'Model Uji', 'state': 'model', 'method_number': 48, 'account_asset_id': theirs.id,
                                                  'account_depreciation_id': theirs.id, 'journal_id': journal.id})
        asset = self.env['account.asset'].new({'name': 'x', 'account_asset_id': mine.id, 'method_number': 7})
        asset.model_id = model
        asset._onchange_model_id()
        self.assertEqual((asset.account_asset_id.id, asset.method_number), (mine.id, 7))
        self.assertEqual(asset.account_depreciation_id.id, theirs.id)
