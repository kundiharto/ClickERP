from datetime import date

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_reports_extra')
class TestReportsExtra(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.cust = cls.env['res.partner'].create({'name': 'Pelanggan Laporan'})
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        A = cls.env['account.account']
        cls.cash_acc = cls.bank.default_account_id
        cls.fixed = A.create({'name': 'Mesin Uji', 'code': '18990', 'account_type': 'asset_fixed'})
        cls.equity = A.create({'name': 'Modal Uji', 'code': '31990', 'account_type': 'equity'})
        cls.rev = A.create({'name': 'Pendapatan Uji', 'code': '41990', 'account_type': 'income'})
        cls.misc = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.company.id)], limit=1)

    def _entry(self, d, cash_amount, other_account):
        """Kas masuk (+) / keluar (−) melawan satu akun."""
        deb, cre = (cash_amount, 0.0) if cash_amount > 0 else (0.0, -cash_amount)
        m = self.env['account.move'].create({'move_type': 'entry', 'journal_id': self.misc.id, 'date': d, 'line_ids': [
            (0, 0, {'account_id': self.cash_acc.id, 'debit': deb, 'credit': cre, 'name': 'kas'}),
            (0, 0, {'account_id': other_account.id, 'debit': cre, 'credit': deb, 'name': 'lawan'})]})
        m.action_post()
        return m

    def _run(self, key, df, dt):
        rep = self.env['account.report'].clickerp_by_key(key)
        return rep.clickerp_get_report({'date_from': df, 'date_to': dt})

    def test_cash_flow_sections_and_balance(self):
        self._entry(date(2032, 1, 10), 10000000, self.equity)        # pendanaan +10jt
        self._entry(date(2032, 2, 10), -4000000, self.fixed)          # investasi −4jt
        self._entry(date(2032, 3, 10), 2500000, self.rev)             # operasi +2,5jt
        data = self._run('arus_kas', '2032-01-01', '2032-12-31')
        by = {l['id']: l for l in data['lines']}
        self.assertEqual(by['operating']['columns'][0]['raw'], 2500000)
        self.assertEqual(by['investing']['columns'][0]['raw'], -4000000)
        self.assertEqual(by['financing']['columns'][0]['raw'], 10000000)
        self.assertEqual(by['net']['columns'][0]['raw'], 8500000)
        self.assertEqual(by['close']['columns'][0]['raw'], by['open']['columns'][0]['raw'] + 8500000)
        kids = self.env['account.report'].clickerp_by_key('arus_kas').clickerp_unfold({'date_from': '2032-01-01', 'date_to': '2032-12-31'}, by['investing']['unfold_token'])
        self.assertEqual([k['name'] for k in kids], [self.fixed.display_name])
        act = self.env['account.report'].clickerp_by_key('arus_kas').clickerp_audit({'date_from': '2032-01-01', 'date_to': '2032-12-31'}, by['investing']['columns'][0]['audit'])
        self.assertEqual(len(self.env['account.move'].search(act['domain'])), 1)

    def test_cash_flow_empty_period(self):
        data = self._run('arus_kas', '2045-01-01', '2045-12-31')
        by = {l['id']: l for l in data['lines']}
        self.assertEqual(by['net']['columns'][0]['raw'], 0)
        self.assertEqual(by['close']['columns'][0]['raw'], by['open']['columns'][0]['raw'])

    def test_tax_report_sale_and_purchase(self):
        ppn_s = self.env['account.tax'].create({'name': 'PPN Uji Keluaran', 'amount': 11, 'type_tax_use': 'sale', 'amount_type': 'percent'})
        ppn_p = self.env['account.tax'].create({'name': 'PPN Uji Masukan', 'amount': 11, 'type_tax_use': 'purchase', 'amount_type': 'percent'})
        inv = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.cust.id, 'invoice_date': date(2033, 5, 5), 'date': date(2033, 5, 5),
                                               'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': 1000000, 'tax_ids': [(6, 0, ppn_s.ids)]})]})
        inv.action_post()
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.cust.id, 'invoice_date': date(2033, 5, 6), 'date': date(2033, 5, 6),
                                                'invoice_line_ids': [(0, 0, {'name': 'y', 'quantity': 1, 'price_unit': 400000, 'tax_ids': [(6, 0, ppn_p.ids)]})]})
        bill.action_post()
        data = self._run('laporan_pajak', '2033-05-01', '2033-05-31')
        by = {l['id']: l for l in data['lines']}
        self.assertEqual([c['raw'] for c in by[f'sale|{ppn_s.id}']['columns']], [1000000, 110000])
        self.assertEqual([c['raw'] for c in by[f'purchase|{ppn_p.id}']['columns']], [400000, 44000])
        self.assertAlmostEqual(by['net']['columns'][1]['raw'], 66000)       # 110.000 − 44.000
        act = self.env['account.report'].clickerp_by_key('laporan_pajak').clickerp_audit({'date_from': '2033-05-01', 'date_to': '2033-05-31'}, by[f'sale|{ppn_s.id}']['columns'][1]['audit'])
        self.assertEqual(self.env['account.move.line'].search(act['domain']).move_id, inv)
