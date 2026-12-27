from datetime import date

from freezegun import freeze_time

from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_month import MonthCommon


@tagged('post_install', '-at_install', 'clickerp_account_closing')
class TestAccountingDate(MonthCommon):
    """Tagihan bulan lalu yang baru masuk: satu tombol memindahkan pencatatannya, tanggal dokumennya tetap."""

    def _bill(self, kind='in_invoice', day='2041-01-28'):
        accounts = self.env['account.account'].with_company(self.company)
        account = accounts.search([('account_type', '=', 'expense' if kind == 'in_invoice' else 'income'), ('company_ids', 'in', self.company.ids)], limit=1)
        return self.env['account.move'].with_user(self.accountant).create({
            'move_type': kind, 'partner_id': self.partner.id, 'invoice_date': day,
            'invoice_line_ids': [(0, 0, {'name': 'Jasa', 'quantity': 1, 'price_unit': 100, 'account_id': account.id, 'tax_ids': [(5, 0, 0)]})]})

    def test_only_accounting_date_moves(self):
        for kind in ('in_invoice', 'out_invoice'):
            with self.subTest(kind=kind):
                bill = self._bill(kind)
                self.assertEqual((bill.date.month, bill.clickerp_past_month, bill.clickerp_this_month), (1, 'Januari 2041', 'Februari 2041'))
                bill.action_clickerp_book_this_month()
                self.assertEqual((bill.date, bill.invoice_date, bill.clickerp_past_month), (date(2041, 2, 10), date(2041, 1, 28), False))
                bill.action_post()
                self.assertEqual((bill.date, bill.invoice_date), (date(2041, 2, 10), date(2041, 1, 28)), 'tetap setelah diposting')
                self.assertEqual(set(bill.line_ids.mapped('date')), {date(2041, 2, 10)})
                with self.assertRaises(UserError):
                    bill.action_clickerp_book_this_month()

    def test_no_banner_when_current_or_posted(self):
        self.assertFalse(self._bill(day='2041-02-03').clickerp_past_month)
        posted = self._bill()
        posted.action_post()
        self.assertFalse(posted.clickerp_past_month)
        self.assertFalse(self._entry('2041-01-15', post=False).clickerp_past_month, 'entri jurnal umum tidak diingatkan')

    def test_january_looks_back_to_last_year(self):
        with freeze_time('2041-01-05 05:00:00'):
            self.assertEqual(self._bill(day='2040-12-30').clickerp_past_month, 'Desember 2040')

    def test_view(self):
        self.env['account.move'].with_user(self.accountant).get_views([(False, 'form')])
