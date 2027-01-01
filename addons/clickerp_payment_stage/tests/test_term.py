from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import StageCase


@tagged('post_install', '-at_install', 'clickerp_payment_stage')
class TestStagedTerm(StageCase):

    def plan(self, term, dp=0.0):
        return [(event, round(share, 4), days) for event, share, days in term._stage_plan(dp)]

    def test_01_plan(self):
        self.assertTrue(self.half.is_staged)
        self.assertEqual(self.plan(self.half), [('order', 0.5, 0), ('ready', 0.5, 0)])
        three = self.term('Tiga', (50, 'order', 0), (40, 'ready', 0), (10, 'handover', 7))
        self.assertEqual(self.plan(three), [('order', 0.5, 0), ('ready', 0.4, 0), ('handover', 0.1, 7)])
        self.assertEqual(self.plan(three, 0.6), [('order', 0.6, 0), ('ready', 0.32, 0), ('handover', 0.08, 7)], 'DP lebih besar memotong sisanya sebanding')
        self.assertEqual(self.plan(three, 0.2)[0], ('order', 0.5, 0), 'DP pesanan tidak menurunkan DP terminnya')
        self.assertEqual(self.plan(self.half, 1.0), [('order', 1.0, 0)])
        self.assertEqual(self.plan(self.term('Lunas siap', (100, 'ship', 0)), 0.4), [('order', 0.4, 0), ('ship', 0.6, 0)])

    def test_02_rows_without_an_event(self):
        term = self.term('Campuran', (30, False, 0), (50, 'ready', 0), (20, False, 30))
        self.assertEqual(self.plan(term), [('order', 0.3, 0), ('ready', 0.5, 0), ('delivered', 0.2, 30)])
        plain = self.term('Biasa', (30, False, 0), (70, False, 30))
        self.assertFalse(plain.is_staged)

    def test_03_invalid_terms(self):
        with self.assertRaises(ValidationError):
            self.env['account.payment.term'].create({'name': 'Salah', 'line_ids': [
                Command.create({'value': 'percent', 'value_amount': 50, 'stage_event': 'order'}),
                Command.create({'value': 'percent', 'value_amount': 50, 'stage_event': 'ready', 'delay_type': 'days_after_end_of_month'})]})

    def test_04_risk(self):
        """Dibayar sebelum barang berangkat tidak dianggap memberi kredit."""
        Control, Service = self.env['clickerp.sale.control'], self.env['pi.pricing.service']
        later, cod = self.term('Tempo', (50, 'order', 0), (50, 'delivered', 30)), self.term('Setelah terkirim', (100, 'delivered', 0))
        self.assertEqual([Service._top_days(t) for t in (self.half, later, cod)], [0, 30, 1])
        self.assertEqual([Control._term_upfront(t) for t in (self.half, later, cod)], [0.5, 0.5, 0.0])
        self.control.write({'payment_term_id': self.env.ref('account.account_payment_term_30days').id, 'dp_percent': 0.5})
        order = self.staged(confirm=False)
        self.assertFalse(order.control_note, 'lebih aman daripada 30 hari')
        order.write({'payment_term_id': self.term('Tanpa DP', (100, 'ready', 0)).id, 'prepayment_percent': 0})
        self.assertIn('DP 0%', order.control_note)
        order.write({'payment_term_id': self.term('Panjang', (50, 'order', 0), (50, 'delivered', 60)).id})
        self.assertIn('pelunasan 60 hari', order.control_note)

    def test_05_invoice_made_by_hand_is_not_split(self):
        lines = self.half._compute_terms(date_ref=fields.Date.today(), currency=self.company.currency_id, company=self.company, tax_amount=0, tax_amount_currency=0, sign=1,
                                         untaxed_amount=1001, untaxed_amount_currency=1001)['line_ids']
        self.assertEqual([(line['company_amount'], line['date']) for line in lines], [(1001, fields.Date.today())])

    def test_06_printed_on_the_quotation(self):
        order = self.staged(confirm=False)
        order.partner_id.lang = 'id_ID'
        self.assertEqual(order.pay_stage_plan, '50% saat pesanan dikonfirmasi; 50% saat barang siap')
        self.assertEqual(order._quotation_data()['payment_note'], order.pay_stage_plan)
        order.partner_id.lang = 'en_US'
        self.assertEqual(order._quotation_data()['payment_note'], '50% on order confirmation; 50% when the goods are ready')
        order.payment_term_id = self.term('Tiga Inggris', (30, 'order', 0), (40, 'ship', 0), (20, 'delivered', 30), (10, 'handover', 7))
        self.assertEqual(order._quotation_data()['payment_note'],
                         '30% on order confirmation; 40% before shipping; 20% after delivery, due in 30 days; 10% after the handover report, due in 7 days')
        order.write({'payment_term_id': self.half.id, 'partner_id': order.partner_id.id})
        order.partner_id.lang = 'id_ID'
        self.assertFalse(order.pay_stage_next, 'belum ada tahap yang ditagih di penawaran')
        order.action_quotation_sent()
        self.assertIn('saat barang siap', self.env['ir.actions.report']._render_qweb_html('sale.report_saleorder', order.ids)[0].decode())
