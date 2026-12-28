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

    # ------------------------------------------------------------------ yang sudah dilihat penyetuju
    def _together(self, first=600, second=700):
        """Order kedua disetujui sambil menyebut order pertama, lalu dikonfirmasi."""
        first, second = self._confirmed(first), self._po(second)
        self._approve(self.env['clickerp.approval.request'].browse(second.action_request_approval()['res_id']))
        second.button_confirm()
        return first, second

    def test_57_mentioned_order_is_not_judged_twice(self):
        self._together()
        self.assertEqual(self._confirmed(600).state, 'purchase', 'keduanya sudah dilihat penyetuju')

    def test_58_raised_after_it_was_mentioned(self):
        first, _second = self._together()
        first.order_line.price_unit = 900   # sendirian masih di bawah batas
        with self.assertRaisesRegex(UserError, first.name):
            self._po(200).button_confirm()

    def test_59_raised_after_its_own_approval(self):
        _first, second = self._together()
        second.order_line.price_unit = 900
        with self.assertRaisesRegex(UserError, second.name):
            self._po(200).button_confirm()

    def test_60_refused_request_is_not_seen(self):
        first, second = self._confirmed(600), self._po(700)
        self.env['clickerp.approval.request'].browse(second.action_request_approval()['res_id']).with_user(self.approver).action_refuse('Belum lengkap')
        self.env.invalidate_all()
        with self.assertRaisesRegex(UserError, first.name):
            self._po(500).button_confirm()

    def test_61_large_order_from_before_the_gate(self):
        self.gate.active = False
        self._po(5000).button_confirm()
        self.gate.active = True
        self.assertEqual(self._confirmed(600).state, 'purchase', 'yang sendirian mencapai batas bukan order yang dipecah')

    def test_62_raise_names_the_neighbours(self):
        first, po = self._confirmed(600), self._confirmed(300)
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 500}), first.name)
        request = self._ask(po, 500)
        self.assertIn(first.name, request.reason, 'penyetuju tahu apa yang digabung')
        self.assertIn('Pemasok menaikkan harga', request.reason)
        self._approve(request)
        po.order_line.price_unit = 500
        self.assertEqual(self._confirmed(600).state, 'purchase')

    def test_63_small_order_does_not_cancel_the_approval(self):
        self._confirmed(600)
        second = self._po(700)
        self._approve(self.env['clickerp.approval.request'].browse(second.action_request_approval()['res_id']))
        self._confirmed(100)
        second.button_confirm()
        self.assertEqual(second.state, 'purchase')


# Hanya meminjam penyiapan; tes kenaikan nilai dijalankan di berkasnya sendiri.
for _name in dir(test_purchase_raise.TestPurchaseRaise):
    if _name.startswith('test_') and callable(getattr(test_purchase_raise.TestPurchaseRaise, _name)):
        setattr(TestPurchaseWindow, _name, None)
