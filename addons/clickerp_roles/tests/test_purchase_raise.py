from odoo.exceptions import RedirectWarning, UserError
from odoo.tests import Form, tagged

from .test_wave2 import Common


class PurchaseGate(Common):
    """Order pembelian bergerbang Rp 1.000 dengan satu penyetuju."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.gate = cls.env.ref('clickerp_roles.gate_purchase')
        cls.gate.write({'active': True, 'min_amount': 1000})
        # Satu penyetuju, apa pun aturan yang sudah diisi di database tempat tes ini dijalankan.
        cls.gate.category_id.write({'manager_approval': False, 'sequential': False, 'approval_minimum': 1,
                                    'approver_ids': [(5,), (0, 0, {'user_id': cls.approver.id, 'required': True})]})
        cls.buyer = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pembeli Uji', 'login': 'pembeli_raise', 'email': 'pr@example.com',
            'group_ids': [(6, 0, [cls.env.ref('clickerp_roles.role_supply').id])]})
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Uji'})
        cls.item, cls.other = cls.env['product.product'].create([
            {'name': name, 'type': 'consu', 'standard_price': 10, 'supplier_taxes_id': [(5,)]} for name in ('Sensor Uji', 'Kabel Uji')])

    def _po(self, price=400, qty=1):
        return self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': self.item.id, 'product_qty': qty, 'price_unit': price, 'tax_ids': [(5,)]})]})

    def _confirmed(self, price=400):
        """Di atas batas berarti disetujui dulu."""
        po = self._po(price)
        if price >= 1000:
            self._approve(self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id']))
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')
        return po

    def _approve(self, request):
        request.with_user(self.approver).action_approve()
        self.env.invalidate_all()

    def _ask(self, po, amount, reason='Pemasok menaikkan harga'):
        wizard = self.env['clickerp.purchase.raise'].with_user(self.buyer).with_context(default_order_id=po.id).create(
            {'new_amount': amount, 'reason': reason})
        wizard.action_send()
        return po._approval_requests()[:1]

    def _assert_held(self, po, change, text='total naik dari'):
        before = po.amount_total
        with self.assertRaisesRegex(RedirectWarning, text), self.cr.savepoint():
            change()
        self.env.invalidate_all()
        self.assertEqual(po.amount_total, before)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPurchaseRaise(PurchaseGate):
    """Batas persetujuan tetap berlaku setelah order dikonfirmasi: nilainya hanya naik bila sudah disetujui."""

    # ------------------------------------------------------------------ ditahan
    def test_01_raise_above_the_limit(self):
        po = self._confirmed(400)
        line = po.order_line

        def through_form():
            with Form(po) as form, form.order_line.edit(0) as row:
                row.price_unit = 5000

        new = {'product_id': self.other.id, 'product_qty': 1, 'price_unit': 5000, 'tax_ids': [(5,)]}
        for name, change in {
            'formulir': through_form,
            'harga': lambda: line.write({'price_unit': 5000}),
            'jumlah': lambda: line.write({'product_qty': 100}),
            'dari order': lambda: po.write({'order_line': [(1, line.id, {'price_unit': 5000})]}),
            'baris baru': lambda: self.env['purchase.order.line'].with_user(self.buyer).create({**new, 'order_id': po.id}),
            'baris baru dari order': lambda: po.write({'order_line': [(0, 0, new)]}),
        }.items():
            with self.subTest(name):
                self._assert_held(po, change)

    def test_02_raise_above_the_approved_amount(self):
        po = self._confirmed(2000)
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 2500}))

    def test_03_removing_a_deduction_also_raises(self):
        po = self._po(5000)
        po.write({'order_line': [(0, 0, {'product_id': self.other.id, 'product_qty': 1, 'price_unit': -4500, 'tax_ids': [(5,)]})]})
        po.button_confirm()
        deduction = po.order_line.filtered(lambda l: l.price_unit < 0)
        self._assert_held(po, lambda: po.write({'order_line': [(1, deduction.id, {'product_qty': 0})]}))

    def test_04_other_currency_or_item(self):
        po = self._confirmed(2000)
        self._assert_held(po, lambda: po.order_line.write({'product_id': self.other.id, 'price_unit': 2000}), 'isi baru')
        currency = self.env['res.currency'].with_context(active_test=False).search([('id', '!=', po.currency_id.id)], limit=1)
        currency.active = True
        with self.assertRaisesRegex(UserError, 'mata uang berganti'), self.cr.savepoint():
            po.write({'currency_id': currency.id})

    def test_05_unlocked_order(self):
        po = self._confirmed(400)
        po.sudo().locked = True
        po.sudo().button_unlock()
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 5000}))

    def test_06_confirming_without_the_button(self):
        for confirm in (lambda po: po.write({'state': 'purchase'}), lambda po: po.button_approve()):
            po = self._po(5000)
            with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'), self.cr.savepoint():
                confirm(po)
        po = self._confirmed(400)
        po.button_cancel()
        po.order_line.price_unit = 5000
        with self.assertRaisesRegex(UserError, 'memerlukan persetujuan'):
            po.write({'state': 'purchase'})

    # ------------------------------------------------------------------ tetap bebas
    def test_10_harmless_changes_are_saved(self):
        po = self._confirmed(2000)
        po.order_line.price_unit = 1500
        po.order_line.price_unit = 2000   # kembali ke nilai yang disetujui
        po.write({'note': 'Kirim pagi', 'partner_ref': 'V-1'})
        small = self._confirmed(400)
        small.order_line.price_unit = 900   # masih di bawah batas
        self.assertEqual((po.amount_total, small.amount_total), (2000, 900))

    def test_11_gate_off(self):
        po = self._confirmed(400)
        self.gate.active = False
        po.order_line.price_unit = 5000
        self.assertEqual(po.amount_total, 5000)

    def test_12_large_order_from_before_the_gate(self):
        self.gate.active = False
        po = self._confirmed(500)
        po.order_line.price_unit = 5000
        self.gate.active = True
        po.write({'partner_ref': 'V-2'})
        po.order_line.price_unit = 4800
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 4900}))

    def test_13_receiving_goods(self):
        po = self._confirmed(2000)
        picking = po.sudo().picking_ids
        picking.move_ids.write({'quantity': 1, 'picked': True})
        picking.button_validate()
        self.assertEqual((picking.state, po.order_line.qty_received), ('done', 1))

    # ------------------------------------------------------------------ mengajukan kenaikan
    def test_20_message_opens_the_request(self):
        po = self._confirmed(400)
        with self.assertRaises(RedirectWarning) as caught, self.cr.savepoint():
            po.order_line.write({'price_unit': 5000})
        _message, action, button, context = caught.exception.args
        self.assertEqual((action, button), (self.env.ref('clickerp_roles.action_purchase_raise').id, 'Ajukan Kenaikan'))
        form = Form(self.env['clickerp.purchase.raise'].with_user(self.buyer).with_context(**context))
        self.assertEqual((form.order_id, form.new_amount), (po, 5000), 'nilainya tidak perlu diketik ulang')

    def test_21_approved_raise(self):
        po = self._confirmed(400)
        request = self._ask(po, 5000)
        self.assertEqual((request.state, request.amount, request.request_owner_id), ('pending', 5000, self.buyer))
        self.assertIn('Pemasok menaikkan harga', request.reason)
        with self.assertRaisesRegex(UserError, 'masih menunggu'), self.cr.savepoint():
            po.order_line.write({'price_unit': 5000})
        self.env.invalidate_all()
        self._approve(request)
        po.write({'order_line': [(1, po.order_line.id, {'price_unit': 3000}),
                                 (0, 0, {'product_id': self.other.id, 'product_qty': 1, 'price_unit': 2000, 'tax_ids': [(5,)]})]})
        self.assertEqual(po.amount_total, 5000)
        self.assertFalse(po.approval_note)
        self._assert_held(po, lambda: po.order_line[0].write({'price_unit': 3001}))

    def test_25_same_value_for_another_item(self):
        po = self._confirmed(2000)
        self._approve(self._ask(po, 2000, 'Tipe lama tidak diproduksi lagi'))
        po.order_line.write({'product_id': self.other.id, 'price_unit': 2000})
        self.assertEqual(po.order_line.product_id, self.other)

    def test_22_refused_raise_keeps_the_old_approval(self):
        po = self._confirmed(2000)
        self._ask(po, 5000).with_user(self.approver).action_refuse('Belum lengkap')
        self.env.invalidate_all()
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 5000}))
        po.order_line.price_unit = 1200
        po.order_line.price_unit = 1900
        self.assertEqual(po.amount_total, 1900)

    def test_23_request_that_makes_no_sense(self):
        po = self._confirmed(400)
        for amount, text in ((300, 'lebih kecil'), (900, 'tidak memerlukan persetujuan')):
            with self.assertRaisesRegex(UserError, text), self.cr.savepoint():
                self._ask(po, amount)
        self._ask(po, 5000)
        with self.assertRaisesRegex(UserError, 'menunggu'), self.cr.savepoint():
            self._ask(po, 6000)
        with self.assertRaisesRegex(UserError, 'dikonfirmasi'), self.cr.savepoint():
            self._ask(self._po(400), 6000)

    def test_24_button_on_the_form(self):
        po = self._confirmed(400)
        self.assertTrue(po.approval_can_raise)
        self._ask(po, 5000)
        self.env.invalidate_all()
        self.assertFalse(po.approval_can_raise, 'masih menunggu keputusan')
        self.assertFalse(self._po(400).approval_can_raise)
        with Form(self._confirmed(400)) as form:
            with form.order_line.edit(0) as row:
                row.product_qty = 2
            self.assertTrue(form.approval_can_raise, 'tombolnya tidak hilang selagi order diubah')
        other = self._confirmed(400)
        self.gate.active = False
        self.env.invalidate_all()
        self.assertFalse(other.approval_can_raise)
