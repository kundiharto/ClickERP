from datetime import date
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.rules import parse_bill_text

NO_AI = 'odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider'
TEXT = """PT Sumber Baja ZF
Jl. Industri 5, Bekasi
NPWP : 01.234.567.8-901.234
FAKTUR / INVOICE
No. Invoice : SB/2031/0042
Tanggal     : 12 Maret 2031
Jatuh Tempo : 11/04/2031
Kepada: Perusahaan Kita
Subtotal        Rp 1.000.000
PPN 11%         Rp   110.000
Total Tagihan   Rp 1.110.000,00
"""


@tagged('post_install', '-at_install', 'clickerp_invoice_ai', 'zf1')
class TestDigitizeWithoutAi(TransactionCase):
    """Tanpa kunci AI, isian kepala tagihan tetap terbaca dari teks PDF (ZF-008)."""

    def test_parser(self):
        self.assertEqual(parse_bill_text(TEXT), {
            'vendor_tax_id': '012345678901234', 'invoice_number': 'SB/2031/0042', 'invoice_date': '2031-03-12',
            'due_date': '2031-04-11', 'currency': 'IDR', 'total': 1110000.0, 'vendor_name': 'PT Sumber Baja ZF'})
        self.assertEqual(parse_bill_text('halo dunia'), {})
        self.assertNotIn('vendor_tax_id', parse_bill_text(TEXT, own_tax_id='01.234.567.8-901.234'))

    def test_digitize_without_key_uses_rules_and_never_autoposts(self):
        self.env.ref('base.IDR').active = True
        vendor = self.env['res.partner'].create({'name': 'PT Sumber Baja ZF', 'vat': '01.234.567.8-901.234', 'clickerp_autopost': 'always'})
        self.env.company.clickerp_digitize_mode = 'auto'
        bill = self.env['account.move'].create({'move_type': 'in_invoice'})
        self.env['ir.attachment'].create({'name': 'f.pdf', 'res_model': 'account.move', 'res_id': bill.id, 'raw': b'%PDF-1.4 x', 'mimetype': 'application/pdf'})
        with patch(NO_AI, lambda s: None), patch.object(type(bill), '_clickerp_pdf_text', lambda s, raw: TEXT):
            self.env['account.move']._cron_clickerp_digitize()
        self.assertEqual((bill.partner_id, bill.ref, bill.invoice_date, bill.invoice_date_due), (vendor, 'SB/2031/0042', date(2031, 3, 12), date(2031, 4, 11)))
        self.assertTrue(bill.clickerp_needs_review)
        self.assertEqual(bill.state, 'draft')
