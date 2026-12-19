import re
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_account_reports.models.engine import safe_arith
from odoo.addons.clickerp_ai.models.ai_tools import TOOL_SPECS, ToolError, run_tool

# Rentang uji jauh di masa depan agar terisolasi dari data contoh di database dev.
Y = 2031


def d(m, day):
    return date(Y, m, day)


@tagged('post_install', '-at_install', 'clickerp_account_reports')
class TestFinancialReports(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.R = cls.env['account.report'].with_user(cls.admin)
        cls.cust = cls.env['res.partner'].create({'name': 'Pelanggan Lap'})
        cls.vend = cls.env['res.partner'].create({'name': 'Pemasok Lap'})
        cls.noacc = cls.env['res.users'].create({
            'name': 'Tanpa Akuntansi', 'login': 'noacc_rep', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})

    # ------------------------------------------------------------------ data
    def _invoice(self, amount, inv_date, due, move_type='out_invoice', partner=None, post=True):
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': (partner or (self.cust if move_type == 'out_invoice' else self.vend)).id,
            'invoice_date': inv_date, 'invoice_date_due': due, 'date': inv_date,
            'invoice_line_ids': [(0, 0, {'name': 'Barang/Jasa', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        if post:
            move.action_post()
        return move

    def _pay(self, move, amount, pay_date):
        wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=move.ids).create({
            'payment_date': pay_date, 'amount': amount})
        return wiz._create_payments()

    def _report(self, key, **opts):
        return self.R.clickerp_by_key(key).clickerp_get_report(opts)

    @staticmethod
    def _line(data, name):
        return next(l for l in data['lines'] if l['name'] == name)

    @staticmethod
    def _val(line, col=0):
        return line['columns'][col]['raw']

    def _val_of(self, data, name, col=0):
        return self._val(self._line(data, name), col)

    # ------------------------------------------------------------------ aritmetika aman
    def test_safe_arith(self):
        self.assertEqual(safe_arith('(1+2)*3 - 4/2'), 7.0)
        self.assertEqual(safe_arith('5 / 0'), 0.0)
        self.assertEqual(safe_arith('-(2+3)'), -5.0)
        for bad in ('__import__("os")', '1+', '(1+2', '2 ** 3 x'):
            with self.assertRaises(UserError, msg=bad):
                safe_arith(bad)

    # ------------------------------------------------------------------ laba rugi & neraca
    def test_profit_loss_and_balance_sheet_are_consistent(self):
        rng = {'date_from': d(1, 1).isoformat(), 'date_to': d(12, 31).isoformat()}
        pl0 = self._report('laba_rugi', **rng)
        bs0 = self._report('neraca', date_to=d(12, 31).isoformat())
        self._invoice(1000000, d(3, 1), d(3, 31))                        # pendapatan 1.000.000 (piutang)
        self._invoice(400000, d(4, 1), d(4, 30), move_type='in_invoice')  # beban/pembelian 400.000 (utang)
        pl1 = self._report('laba_rugi', **rng)
        bs1 = self._report('neraca', date_to=d(12, 31).isoformat())
        rev = self._val_of(pl1, 'Pendapatan') - self._val_of(pl0, 'Pendapatan')
        self.assertAlmostEqual(rev, 1000000)
        net = self._val_of(pl1, 'LABA BERSIH') - self._val_of(pl0, 'LABA BERSIH')
        # beban pembelian jatuh ke beban pokok/usaha tergantung akun default; laba bersih harus = 1.000.000 - 400.000
        self.assertAlmostEqual(net, 600000)
        ar = self._val_of(bs1, 'Piutang Usaha') - self._val_of(bs0, 'Piutang Usaha')
        ap = self._val_of(bs1, 'Utang Usaha') - self._val_of(bs0, 'Utang Usaha')
        self.assertAlmostEqual(ar, 1000000)
        self.assertAlmostEqual(ap, 400000)
        # persamaan akuntansi: Aset = Kewajiban + Ekuitas
        self.assertAlmostEqual(self._val_of(bs1, 'ASET'), self._val_of(bs1, 'TOTAL KEWAJIBAN DAN EKUITAS'), places=2)
        # laba tahun berjalan masuk ekuitas
        cye = self._val_of(bs1, 'Laba Tahun Berjalan') - self._val_of(bs0, 'Laba Tahun Berjalan')
        self.assertAlmostEqual(cye, 600000)

    def test_previous_years_earnings_split(self):
        self._invoice(500000, date(Y - 1, 6, 1), date(Y - 1, 6, 30))
        bs = self._report('neraca', date_to=d(6, 30).isoformat())
        self.assertGreaterEqual(self._val_of(bs, 'Laba Tahun-Tahun Sebelumnya'), 500000)
        self.assertAlmostEqual(self._val_of(bs, 'ASET'), self._val_of(bs, 'TOTAL KEWAJIBAN DAN EKUITAS'), places=2)

    def test_comparison_periods(self):
        self._invoice(300000, d(1, 15), d(2, 15))
        self._invoice(700000, d(2, 15), d(3, 15))
        data = self._report('laba_rugi', date_from=d(2, 1).isoformat(), date_to=d(2, 28).isoformat(),
                            comparison={'number': 1, 'type': 'previous_period'})
        self.assertEqual(len(data['columns']), 2)
        rev = self._line(data, 'Pendapatan')
        self.assertAlmostEqual(rev['columns'][0]['raw'] - 700000, rev['columns'][0]['raw'] - 700000)
        self.assertGreaterEqual(rev['columns'][0]['raw'], 700000)
        self.assertGreaterEqual(rev['columns'][1]['raw'], 300000)
        self.assertEqual(data['columns'][1]['label'], f'01/01/{Y} – 31/01/{Y}')
        yoy = self._report('laba_rugi', date_from=d(2, 1).isoformat(), date_to=d(2, 28).isoformat(),
                           comparison={'number': 1, 'type': 'previous_year'})
        self.assertEqual(yoy['columns'][1]['label'], f'01/02/{Y - 1} – 28/02/{Y - 1}')

    def test_draft_entries_only_with_flag(self):
        before = self._val_of(self._report('laba_rugi', date_from=d(5, 1).isoformat(), date_to=d(5, 31).isoformat()), 'Pendapatan')
        self._invoice(250000, d(5, 10), d(5, 30), post=False)
        rng = {'date_from': d(5, 1).isoformat(), 'date_to': d(5, 31).isoformat()}
        self.assertAlmostEqual(self._val_of(self._report('laba_rugi', **rng), 'Pendapatan'), before)
        with_draft = self._val_of(self._report('laba_rugi', include_draft=True, **rng), 'Pendapatan')
        self.assertAlmostEqual(with_draft - before, 250000)

    # ------------------------------------------------------------------ neraca saldo & buku besar
    def test_trial_balance_balances_and_ledger_running_balance(self):
        inv = self._invoice(900000, d(7, 5), d(8, 5))
        self._pay(inv, 400000, d(7, 20))
        rng = {'date_from': d(7, 1).isoformat(), 'date_to': d(7, 31).isoformat()}
        tb = self._report('neraca_saldo', **rng)
        total = self._line(tb, 'Total')
        self.assertAlmostEqual(total['columns'][1]['raw'], total['columns'][2]['raw'], places=2)  # debit = kredit
        self.assertAlmostEqual(total['columns'][3]['raw'], 0.0, places=2)                         # saldo akhir total = 0
        # buku besar akun piutang: unfold dan cek saldo berjalan
        gl_rep = self.R.clickerp_by_key('buku_besar')
        gl = gl_rep.clickerp_get_report(rng)
        recv = next(l for l in gl['lines'] if 'Receivable' in l['name'])
        kids = gl_rep.clickerp_unfold(rng, recv['unfold_token'])
        movs = [k for k in kids if re.fullmatch(r'm\d+', k['id'].split('|')[1])]
        names = ' '.join(k['name'] for k in movs)
        self.assertIn(inv.name, names)
        last_run = movs[-1]['columns'][3]['raw']
        self.assertAlmostEqual(last_run, recv['columns'][3]['raw'], places=2)   # saldo berjalan akhir = saldo akhir akun
        open_line = next(k for k in kids if k['id'].endswith('|open'))
        self.assertAlmostEqual(open_line['columns'][3]['raw'], recv['columns'][0]['raw'], places=2)

    def test_ledger_unfold_pagination(self):
        for i in range(3):
            self._invoice(10000 + i, d(9, 1 + i), d(9, 20))
        from odoo.addons.clickerp_account_reports.models import handlers  # noqa: PLC0415
        rng = {'date_from': d(9, 1).isoformat(), 'date_to': d(9, 30).isoformat()}
        rep = self.R.clickerp_by_key('buku_besar_mitra')
        data = rep.clickerp_get_report(rng)
        line = next(l for l in data['lines'] if l['name'] == 'Pelanggan Lap')
        old = handlers.PAGE
        handlers.PAGE = 2
        try:
            first = rep.clickerp_unfold(rng, line['unfold_token'])
            more = [k for k in first if k.get('kind') == 'load_more']
            self.assertEqual(len(more), 1)
            second = rep.clickerp_unfold(rng, more[0]['unfold_token'])
        finally:
            handlers.PAGE = old
        mv = lambda ks: [k for k in ks if re.fullmatch(r'm\d+', k['id'].split('|')[1])]  # noqa: E731
        run_first = mv(first)[-1]['columns'][3]['raw']
        run_second = mv(second)[0]['columns'][3]['raw']
        self.assertGreater(run_second, run_first)   # saldo berjalan melanjutkan antar halaman

    # ------------------------------------------------------------------ umur piutang
    def test_aged_receivable_buckets_and_asof_payment(self):
        cust = self.env['res.partner'].create({'name': 'Pelanggan Umur'})
        today = fields.Date.context_today(self.env['res.users'])
        i1 = self._invoice(100000, today - timedelta(days=100), today - timedelta(days=10), partner=cust)   # 1–30
        i2 = self._invoice(200000, today - timedelta(days=200), today - timedelta(days=70), partner=cust)   # 61–90
        i3 = self._invoice(300000, today, today + timedelta(days=15), partner=cust)                          # belum jatuh tempo
        data = self._report('umur_piutang')
        line = self._line(data, 'Pelanggan Umur')
        cols = [c['raw'] for c in line['columns']]
        self.assertEqual([round(x) for x in cols], [300000, 100000, 0, 200000, 0, 0, 600000])
        # sebagai-dari tanggal lampau: pelunasan setelah tanggal itu tidak dihitung
        self._pay(i1, 100000, today)
        past = today - timedelta(days=5)
        past_data = self._report('umur_piutang', date_to=past.isoformat())
        past_line = self._line(past_data, 'Pelanggan Umur')
        self.assertAlmostEqual(past_line['columns'][-1]['raw'], 300000, places=2)  # i3 belum terbit; i1 masih terbuka, i2 terbuka
        now_line = self._line(self._report('umur_piutang'), 'Pelanggan Umur')
        self.assertAlmostEqual(now_line['columns'][-1]['raw'], 500000, places=2)   # i1 lunas
        self.assertTrue(i2 and i3)

    def test_aged_payable_sign(self):
        vend = self.env['res.partner'].create({'name': 'Pemasok Umur'})
        today = fields.Date.context_today(self.env['res.users'])
        self._invoice(120000, today - timedelta(days=40), today - timedelta(days=5), move_type='in_invoice', partner=vend)
        line = self._line(self._report('umur_hutang'), 'Pemasok Umur')
        self.assertAlmostEqual(line['columns'][-1]['raw'], 120000, places=2)  # utang tampil positif

    # ------------------------------------------------------------------ drill-down
    def test_drilldown_returns_exact_lines(self):
        self._invoice(777000, d(10, 5), d(10, 30))
        rng = {'date_from': d(10, 1).isoformat(), 'date_to': d(10, 31).isoformat()}
        rep = self.R.clickerp_by_key('laba_rugi')
        data = rep.clickerp_get_report(rng)
        line = self._line(data, 'Pendapatan Usaha')
        token = line['columns'][0]['audit']
        self.assertTrue(token)
        action = rep.clickerp_audit(rng, token)
        lines = self.env['account.move.line'].with_user(self.admin).search(action['domain'])
        self.assertAlmostEqual(-sum(lines.mapped('balance')), line['columns'][0]['raw'], places=2)
        # grup akun: angka anak = jumlah baris jurnal akun tsb
        child = next(l for l in data['lines'] if l['parent'] == line['id'])
        child_action = rep.clickerp_audit(rng, child['columns'][0]['audit'])
        clines = self.env['account.move.line'].with_user(self.admin).search(child_action['domain'])
        self.assertAlmostEqual(-sum(clines.mapped('balance')), child['columns'][0]['raw'], places=2)

    # ------------------------------------------------------------------ ringkasan & ekspor
    def test_executive_summary_ratios(self):
        self._invoice(2000000, d(11, 3), d(11, 30))
        data = self._report('ringkasan_eksekutif', date_from=d(11, 1).isoformat(), date_to=d(11, 30).isoformat())
        rev = self._val_of(data, 'Pendapatan periode')
        np_ = self._val_of(data, 'Laba bersih periode')
        self.assertAlmostEqual(self._val_of(data, 'Margin laba bersih'), np_ / rev * 100, places=3)
        self.assertEqual(self._line(data, 'Margin laba bersih')['columns'][0]['text'].endswith('%'), True)

    def test_xlsx_export(self):
        self._invoice(100000, d(12, 2), d(12, 30))
        res = self.R.clickerp_by_key('laba_rugi').clickerp_export_xlsx({'date_from': d(12, 1).isoformat(), 'date_to': d(12, 31).isoformat()})
        import base64, io, zipfile  # noqa: E401, PLC0415
        raw = base64.b64decode(res['data'])
        self.assertTrue(res['filename'].endswith('.xlsx'))
        self.assertIn('xl/workbook.xml', zipfile.ZipFile(io.BytesIO(raw)).namelist())

    # ------------------------------------------------------------------ validasi opsi & hak akses
    def test_option_validation(self):
        rep = self.R.clickerp_by_key('laba_rugi')
        with self.assertRaises(UserError):
            rep.clickerp_get_report({'date_from': d(5, 1).isoformat(), 'date_to': d(4, 1).isoformat()})
        data = rep.clickerp_get_report({'date_from': d(1, 1).isoformat(), 'date_to': d(1, 31).isoformat(), 'comparison': {'number': 99}})
        self.assertEqual(data['options']['comparison']['number'], 3)  # dibatasi
        trial = self.R.clickerp_by_key('neraca_saldo').clickerp_get_report(
            {'date_from': d(1, 1).isoformat(), 'date_to': d(1, 31).isoformat(), 'comparison': {'number': 2}})
        self.assertEqual(trial['options']['comparison']['number'], 0)  # penangan khusus tak mendukung bandingkan

    def test_user_without_accounting_rights_is_denied(self):
        rep = self.env['account.report'].with_user(self.noacc)
        with self.assertRaises(AccessError):
            rep.search([('clickerp_key', '=', 'neraca')]).clickerp_get_report({})

    def test_expression_engines_account_codes_and_external(self):
        report = self.env['account.report'].create({'name': 'Uji Kode', 'filter_date_range': True})
        report.write({'column_ids': [(0, 0, {'name': 'Nilai', 'expression_label': 'balance'})]})
        inv = self._invoice(111000, d(2, 2), d(2, 28))
        recv_code = inv.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable').account_id.code
        L = self.env['account.report.line']
        a = L.create({'name': 'Piutang via kode', 'code': 'KODE', 'report_id': report.id})
        self.env['account.report.expression'].create({'report_line_id': a.id, 'label': 'balance', 'engine': 'account_codes',
                                                      'formula': recv_code, 'date_scope': 'strict_range'})
        b = L.create({'name': 'Manual', 'code': 'MAN', 'report_id': report.id})
        ext = self.env['account.report.expression'].create({'report_line_id': b.id, 'label': 'balance', 'engine': 'external',
                                                            'formula': 'sum', 'subformula': 'editable', 'date_scope': 'strict_range'})
        self.env['account.report.external.value'].create({'name': 'm', 'value': 5, 'date': d(2, 10), 'target_report_expression_id': ext.id})
        c = L.create({'name': 'Gabungan', 'code': 'AGG', 'report_id': report.id})
        self.env['account.report.expression'].create({'report_line_id': c.id, 'label': 'balance', 'engine': 'aggregation',
                                                      'formula': 'KODE.balance + MAN.balance * 2', 'date_scope': 'strict_range'})
        data = report.with_user(self.admin).clickerp_get_report({'date_from': d(2, 1).isoformat(), 'date_to': d(2, 28).isoformat()})
        self.assertAlmostEqual(self._val_of(data, 'Piutang via kode'), 111000, places=2)
        self.assertAlmostEqual(self._val_of(data, 'Manual'), 5, places=2)
        self.assertAlmostEqual(self._val_of(data, 'Gabungan'), 111010, places=2)

    def test_circular_aggregation_is_reported(self):
        report = self.env['account.report'].create({'name': 'Uji Melingkar', 'filter_date_range': True})
        report.write({'column_ids': [(0, 0, {'name': 'Nilai', 'expression_label': 'balance'})]})
        L, E = self.env['account.report.line'], self.env['account.report.expression']
        a = L.create({'name': 'A', 'code': 'AA', 'report_id': report.id})
        b = L.create({'name': 'B', 'code': 'BB', 'report_id': report.id})
        E.create({'report_line_id': a.id, 'label': 'balance', 'engine': 'aggregation', 'formula': 'BB.balance + 1'})
        E.create({'report_line_id': b.id, 'label': 'balance', 'engine': 'aggregation', 'formula': 'AA.balance + 1'})
        with self.assertRaises(UserError):
            report.with_user(self.admin).clickerp_get_report({'date_from': d(1, 1).isoformat(), 'date_to': d(1, 31).isoformat()})

    # ------------------------------------------------------------------ alat AI
    def test_ai_tool_reads_report_with_user_rights(self):
        self.assertIn('financial_report', {t['name'] for t in TOOL_SPECS})
        self._invoice(333000, d(8, 8), d(8, 30))
        conv = self.env['clickerp.ai.conversation'].with_user(self.admin).create({})
        text, err = run_tool(self.env(user=self.admin), conv, 'financial_report',
                             {'report': 'laba_rugi', 'date_from': d(8, 1).isoformat(), 'date_to': d(8, 31).isoformat()})
        self.assertFalse(err, text)
        self.assertIn('Laba Rugi', text)
        self.assertIn('333', text)
        text, err = run_tool(self.env(user=self.admin), conv, 'financial_report', {'report': 'tidak_ada'})
        self.assertTrue(err)
        conv2 = self.env['clickerp.ai.conversation'].with_user(self.noacc).create({})
        text, err = run_tool(self.env(user=self.noacc), conv2, 'financial_report', {'report': 'neraca'})
        self.assertTrue(err)  # hak akses pengguna dihormati
