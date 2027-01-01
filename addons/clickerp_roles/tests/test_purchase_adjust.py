from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_ai.models.ai_tools import execute_step

from .test_purchase_raise import PurchaseGate


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPurchaseAdjust(PurchaseGate):
    """Penyetuju membetulkan order pembelian dari permintaannya, dan ordernya ikut berubah."""

    def _asked(self, *lines):
        po = self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_qty': qty, 'price_unit': price, 'tax_ids': [(5,)]}) for product, qty, price in lines or [(self.item, 20, 100), (self.other, 10, 50)]]})
        request = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        return po, request, request.with_user(self.approver)

    def test_30_reduce_quantity(self):
        po, request, mine = self._asked()
        mine.item_ids[0].ok_qty = 12
        self.assertTrue(mine.adjust_changed)
        self.assertEqual(po.order_line[0].product_qty, 20, 'belum berubah sebelum disetujui')
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual(po.order_line.mapped('product_qty'), [12, 10])
        self.assertEqual(po.order_line[0].price_unit, 100, 'harganya tidak ikut dihitung ulang')
        self.assertEqual((po.approval_status, request.amount), ('approved', 1700))
        po.button_confirm()
        self.assertEqual(po.state, 'purchase')
        told = request.message_ids.filtered(lambda m: self.buyer.partner_id in m.partner_ids)
        self.assertIn('Sensor Uji', told.body)

    def test_31_drop_a_line(self):
        po, _request, mine = self._asked()
        mine.item_ids[1].ok_qty = 0
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual(po.order_line.product_id, self.item)
        po.button_confirm()

    def test_32_nothing_left(self):
        po, _request, mine = self._asked()
        mine.item_ids.write({'ok_qty': 0})
        with self.assertRaisesRegex(UserError, 'Semua barangnya'), self.cr.savepoint():
            mine.action_approve()

    def test_33_lower_price_and_vendor_says_no(self):
        """Harga yang diturunkan berlaku sebagai batas: dikembalikan ke harga lama berarti minta persetujuan lagi."""
        self.approver.group_ids += self.env.ref('purchase.group_purchase_user')
        po, _request, mine = self._asked((self.item, 20, 100))
        mine.item_ids.ok_price = 90
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual(po.order_line.price_unit, 90)
        po.order_line.price_unit = 100
        self.assertEqual(po.approval_status, 'none')
        with self.assertRaises(UserError), self.cr.savepoint():
            po.button_confirm()

    def test_34_no_raise_through_the_back_door(self):
        self.approver.group_ids += self.env.ref('purchase.group_purchase_user')
        po, _request, mine = self._asked()
        for vals in ({'ok_qty': 21}, {'ok_price': 101}, {'ok_qty': -1}, {'asked_qty': 99}, {'name': 'x'}, {'source_id': 1}, {'kind': 'amount'}):
            with self.subTest(vals=vals), self.assertRaises(UserError), self.cr.savepoint():
                mine.item_ids[0].write(vals)
        with self.assertRaises(AccessError), self.cr.savepoint():
            mine.item_ids[0].with_user(self.buyer).ok_qty = 1
        with self.assertRaises(AccessError), self.cr.savepoint():
            mine.item_ids[0].unlink()
        with self.assertRaises(UserError), self.cr.savepoint():
            mine.amount = 1

    def test_35_order_edited_meanwhile(self):
        """Suntingan pembeli tidak ditimpa diam-diam; yang tidak disentuh penyetuju tidak ikut campur."""
        po, _request, mine = self._asked()
        po.order_line[0].product_qty = 15
        mine.item_ids[1].ok_qty = 5
        with self.cr.savepoint() as sp:
            mine.action_approve()
            self.env.invalidate_all()
            self.assertEqual(po.order_line.mapped('product_qty'), [15, 5])
            sp.close(rollback=True)
        self.env.invalidate_all()
        mine.item_ids[0].ok_qty = 12
        with self.assertRaisesRegex(UserError, 'sudah diubah sejak diajukan'), self.cr.savepoint():
            mine.action_approve()

    def test_35b_vendor_or_item_swapped_meanwhile(self):
        """Mengurangi jumlah tidak boleh ikut mengesahkan pemasok atau barang yang diganti sesudah diajukan."""
        for name, change in {
            'pemasok': lambda po: po.write({'partner_id': self.env['res.partner'].create({'name': 'Pemasok Lain'}).id}),
            'barang': lambda po: po.write({'order_line': [(0, 0, {'product_id': self.env['product.product'].create({'name': 'Selundupan', 'type': 'consu'}).id, 'product_qty': 1, 'price_unit': 1, 'tax_ids': [(5,)]})]}),
        }.items():
            with self.subTest(name):
                po, _request, mine = self._asked()
                change(po)
                mine.item_ids[0].ok_qty = 5
                with self.assertRaisesRegex(UserError, 'berubah sejak diajukan'), self.cr.savepoint():
                    mine.action_approve()

    def test_36_arrival_date(self):
        po, _request, mine = self._asked()
        line, item = po.order_line[0], mine.item_ids[0]
        before = line.date_planned
        item.ok_date = item.asked_date + timedelta(days=3)
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual(line.date_planned, before + timedelta(days=3))

    def test_37_raise_request(self):
        po = self._confirmed(1500)
        request = self._ask(po, 3000)
        mine = request.with_user(self.approver)
        self.assertEqual(mine.item_ids.kind, 'amount')
        mine.item_ids.ok_amount = 2000
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual((po.amount_total, request.amount), (1500, 2000), 'ordernya diubah pembelinya sendiri')
        po.order_line.price_unit = 2000
        self.assertEqual(po.amount_total, 2000)
        self._assert_held(po, lambda: po.order_line.write({'price_unit': 2500}))

    def test_38_foreign_currency(self):
        usd = self.env.ref('base.USD') if self.env.company.currency_id != self.env.ref('base.USD') else self.env.ref('base.EUR')
        usd.active = True
        self.env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': self.env.company.root_id.id, 'rate': 0.5, 'name': '2026-01-01'})
        po = self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.vendor.id, 'currency_id': usd.id, 'order_line': [
            (0, 0, {'product_id': self.item.id, 'product_qty': 10, 'price_unit': 100, 'tax_ids': [(5,)]})]})
        request = self.env['clickerp.approval.request'].browse(po.action_request_approval()['res_id'])
        self.assertEqual(request.amount, 2000)
        request.with_user(self.approver).item_ids.ok_qty = 8
        request.with_user(self.approver).action_approve()
        self.env.invalidate_all()
        self.assertEqual((po.amount_total, request.amount, po.approval_status), (800, 1600, 'approved'))

    def test_39_price_hidden_from_those_without_the_right(self):
        po, request, mine = self._asked()
        self.assertNotIn('ok_price', self.env['clickerp.approval.item'].with_user(self.approver).fields_get())
        with self.assertRaises(AccessError):
            mine.item_ids.read(['ok_price'])
        mine.item_ids[0].ok_qty = 12
        mine.action_approve()
        text = ' '.join(request.message_ids.mapped('body')) + ' '.join(po.message_ids.mapped('body'))
        self.assertNotIn('Harga Sensor Uji Rp', text)

    def test_40_form(self):
        po, _request, mine = self._asked()
        with Form(mine) as form:
            with form.item_ids.edit(0) as row:
                row.ok_qty = 7
            self.assertTrue(form.adjust_changed)
        mine.action_approve()
        self.env.invalidate_all()
        self.assertEqual(po.order_line[0].product_qty, 7)

    def test_41_sent_to_vendor_reminder(self):
        po, _request, mine = self._asked()
        po.sudo().state = 'sent'
        mine.item_ids[0].ok_qty = 5
        mine.action_approve()
        self.assertTrue(po.message_ids.filtered(lambda m: 'Kirim lagi ke pemasok' in (m.body or '')))

    def test_42_ai_never_changes_what_is_being_decided(self):
        po, request, mine = self._asked()
        for step in ({'kind': 'write', 'model': 'clickerp.approval.item', 'res_ids': mine.item_ids[:1].ids, 'values': {'ok_qty': 1}},):
            with self.assertRaisesRegex(UserError, 'AI tidak'):
                execute_step(mine.env, step)
        category = self.env['clickerp.approval.category'].create({'name': 'Umum AI', 'has_amount': 'optional', 'approver_ids': [(0, 0, {'user_id': self.approver.id})]})
        plain = self.env['clickerp.approval.request'].with_user(self.buyer).create({'category_id': category.id, 'amount': 500})
        execute_step(plain.env, {'kind': 'write', 'model': plain._name, 'res_ids': plain.ids, 'values': {'amount': 600}})
        plain.action_confirm()
        with self.assertRaisesRegex(UserError, 'AI tidak'):
            execute_step(plain.with_user(self.approver).env, {'kind': 'write', 'model': plain._name, 'res_ids': plain.ids, 'values': {'amount': 1}})
        self.assertEqual(plain.amount, 600)
