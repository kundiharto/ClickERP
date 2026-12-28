from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M

from . import test_control


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestOverdueHold(test_control.TestSaleControl):
    """Penawaran untuk pelanggan yang menunggak ditahan sampai dibayar atau disetujui."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.control.write({'overdue_hold': True, 'overdue_days': 30, 'overdue_amount': 1 * M})

    def invoice(self, amount, late, partner=None):
        due = fields.Date.context_today(self.control) - timedelta(days=late)
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': (partner or self.partner).id, 'invoice_date': due, 'invoice_date_due': due,
                                                'invoice_payment_term_id': False, 'invoice_line_ids': [Command.create({'name': 'Barang', 'price_unit': amount, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        self.env.invalidate_all()
        return move

    def pay(self, move, amount=None):
        wizard = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=move.ids).create({'amount': amount or move.amount_residual})
        wizard.action_create_payments()
        self.env.invalidate_all()

    def test_50_held_until_paid(self):
        move = self.invoice(5 * M, 31)
        self.assertIn('lebih dari 30 hari', self.order.control_note)
        self.assertNotIn('5.000.000', self.order.control_note, 'nilainya hanya untuk penyetuju')
        for action in (self.order.action_quotation_sent, self.order.action_confirm):
            with self.assertRaisesRegex(UserError, 'jatuh tempo'):
                action()
        self.pay(move)
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.assertEqual(self.order.state, 'sent')

    def test_51_limits(self):
        self.invoice(5 * M, 30)
        self.assertFalse(self.order.control_note, 'tepat 30 hari belum lewat batas')
        self.invoice(1 * M, 40)
        self.assertFalse(self.order.control_note, 'nilainya belum melebihi batas')
        self.invoice(1 * M, 40)
        self.assertTrue(self.order.control_note)
        self.control.overdue_hold = False
        self.env.invalidate_all()
        self.assertFalse(self.order.control_note, 'mati berarti tidak berubah')

    def test_52_company_contacts_count_together(self):
        contact = self.env['res.partner'].create({'name': 'Bagian Pembelian', 'parent_id': self.partner.id})
        self.invoice(5 * M, 60, contact)
        self.assertTrue(self.order.control_note)
        self.assertFalse(self.quote(partner=self.env['res.partner'].create({'name': 'Pelanggan Lancar'})).control_note)

    def test_53_approved_quote_goes_through(self):
        self.invoice(5 * M, 60)
        request = self.ask()
        self.assertTrue(request.overdue_needed)
        self.assertFalse(request.terms_needed)
        self.assertEqual(request.with_user(self.boss).partner_overdue, 5 * M)
        with self.assertRaises(UserError):
            self.order.action_quotation_sent()
        request.with_user(self.boss).decide('approve', 'Sudah janji bayar')
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.assertTrue(self.quote().control_note, 'penawaran lain tetap ditahan')

    def test_54_payment_closes_the_request(self):
        move = self.invoice(5 * M, 60)
        request = self.ask()
        self.pay(move)
        self.assertEqual(request.state, 'invalidated')
        self.assertEqual(request.sudo().approval_request_id.state, 'cancel')
        self.assertIn('sudah membayar', self.order.message_ids[0].body)

    def test_55_partial_payment_closes_when_sent(self):
        move = self.invoice(5 * M, 60)
        request = self.ask()
        self.pay(move, 4.5 * M)
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.assertEqual(request.state, 'invalidated')

    def test_56_confirmed_order_is_untouched(self):
        self.order.action_confirm()
        self.invoice(5 * M, 60)
        self.assertFalse(self.order.control_note)
        self.order.order_line[0].name = 'Catatan baru'

    def test_57_only_approver_edits_the_limit(self):
        with self.assertRaises(AccessError):
            self.control.with_user(self.seller).write({'overdue_days': 90})
        self.control.with_user(self.boss).write({'overdue_days': 45})


# Kelas ini hanya meminjam penyiapan; tes induknya sudah dijalankan di berkasnya sendiri.
for _name in dir(test_control.TestSaleControl):
    if _name.startswith('test_') and callable(getattr(test_control.TestSaleControl, _name)):
        setattr(TestOverdueHold, _name, None)
