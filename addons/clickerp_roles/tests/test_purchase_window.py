from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from . import test_purchase_raise


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPurchaseWindow(test_purchase_raise.TestPurchaseRaise):
    """Beberapa order ke pemasok yang sama dinilai bersama terhadap batas persetujuan (batas 1.000)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.gate.window_days = 7

    def _aged(self, days, price=600):
        po = self._confirmed(price)
        po.sudo().date_approve = fields.Datetime.now() - timedelta(days=days)
        return po

    def test_50_two_nearby_orders(self):
        first = self._confirmed(600)
        second = self._po(600)
        self.assertTrue(second.approval_needed)
        self.assertIn(first.name, second.approval_note)
        with self.assertRaisesRegex(UserError, f'Minta Persetujuan.*{first.name}'):
            second.button_confirm()
        request = self.env['clickerp.approval.request'].browse(second.action_request_approval()['res_id'])
        self.assertIn(first.name, request.reason)
        self._approve(request)
        second.button_confirm()
        self.assertEqual(second.state, 'purchase')
        third = self._po(300)
        third.button_confirm()
        self.assertEqual(third.state, 'purchase', 'yang sudah disetujui tidak dihitung lagi: 600 + 300')

    def test_51_outside_the_window(self):
        self._aged(8)
        self._confirmed(600)

    def test_52_other_vendor_and_drafts_do_not_count(self):
        self._po(600)
        self._confirmed(600)
        other = self._po(600)
        other.partner_id = self.env['res.partner'].create({'name': 'Pemasok Lain'})
        other.button_confirm()

    def test_53_vendor_contacts_count_together(self):
        self._confirmed(600)
        po = self._po(600)
        po.partner_id = self.env['res.partner'].create({'name': 'Kontak', 'parent_id': self.vendor.id})
        with self.assertRaises(UserError):
            po.button_confirm()

    def test_54_zero_means_each_on_its_own(self):
        self.gate.window_days = 0
        self._confirmed(600)
        self._confirmed(600)

    def test_55_raise_counts_the_neighbours(self):
        first = self._confirmed(400)
        self._confirmed(500)
        self._assert_held(first, lambda: first.order_line.write({'price_unit': 700}))
        request = self._ask(first, 700)
        self._approve(request)
        first.order_line.write({'price_unit': 700})
        self.assertEqual(first.amount_total, 700)

    def test_56_only_for_purchases(self):
        with self.assertRaises(ValidationError):
            self.env.ref('clickerp_roles.gate_batch').window_days = 5


# Hanya meminjam penyiapan; tes kenaikan nilai dijalankan di berkasnya sendiri.
for _name in dir(test_purchase_raise.TestPurchaseRaise):
    if _name.startswith('test_') and callable(getattr(test_purchase_raise.TestPurchaseRaise, _name)):
        setattr(TestPurchaseWindow, _name, None)
