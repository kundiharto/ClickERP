from datetime import date

from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_deferred', 'zf2')
class TestDeferredSuggestion(TransactionCase):
    """Tanggal akhir diusulkan dari lama penangguhan terakhir pada akun yang sama (ZF-026)."""

    def test_end_date_from_last_duration(self):
        acc = self.env['account.account'].create({'code': '999291', 'name': 'Sewa ZF', 'account_type': 'expense'})
        vendor = self.env['res.partner'].create({'name': 'Pemilik ZF'})

        def bill(**line):
            return self.env['account.move'].create({
                'move_type': 'in_invoice', 'partner_id': vendor.id, 'invoice_date': date(2035, 1, 1),
                'invoice_line_ids': [(0, 0, {'name': 'Sewa', 'quantity': 1, 'price_unit': 100, 'account_id': acc.id, 'tax_ids': [(5,)], **line})]})
        bill(deferred_start_date=date(2035, 1, 1), deferred_end_date=date(2035, 12, 31))
        line = bill().invoice_line_ids
        self.assertEqual(line._clickerp_suggest_deferred_end(date(2035, 3, 1)), date(2036, 2, 29))
        with Form(line.move_id) as f, f.invoice_line_ids.edit(0) as l:
            l.deferred_start_date = date(2035, 3, 1)
            self.assertEqual(l.deferred_end_date, date(2036, 2, 29))
            l.deferred_end_date = date(2035, 8, 31)
            l.deferred_start_date = date(2035, 4, 1)
            self.assertEqual(l.deferred_end_date, date(2035, 8, 31), 'isian pengguna tidak ditimpa')
