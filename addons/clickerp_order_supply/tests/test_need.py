from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from .common import SupplyCase


@tagged('post_install', '-at_install', 'clickerp_order_supply')
class TestSupplyNeed(SupplyCase):
    """Pembelian membuat permintaan pembelian langsung dari barang pesanan yang belum diproses."""

    def needs(self, *orders):
        self.sync()
        return self.env['clickerp.supply.need'].with_user(self.supply).search([('order_name', 'in', [order.name for order in orders])])

    def drafts(self, *orders):
        return self.env['purchase.order'].sudo().search([('state', '=', 'draft'), ('origin', 'like', orders[0].name)])

    def test_one_draft_per_vendor(self):
        other = self.env['res.partner'].create({'name': 'PT Pemasok Lain', 'is_company': True})
        pipe = self.item('Pipa Uji', vendor=False, seller_ids=[(0, 0, {'partner_id': other.id, 'price': 10})])
        order = self.sell({self.goods: 5, self.cable: 2, pipe: 1})
        rows = self.needs(order)
        self.assertEqual({(r.product_id, r.qty, r.vendor_id) for r in rows}, {(self.goods, 5, self.vendor), (self.cable, 2, self.vendor), (pipe, 1, other)})
        rows.action_create_rfq()
        drafts = self.drafts(order)
        self.assertEqual(sorted((d.partner_id.name, len(d.order_line)) for d in drafts), [('PT Pemasok Insight', 2), ('PT Pemasok Lain', 1)])
        self.assertEqual((drafts.user_id, drafts.create_uid, set(drafts.mapped('origin'))), (self.supply, self.supply, {order.name}))
        self.assertEqual(set(order.order_line.mapped('supply_state')), {'preparing'}, 'tanpa menunggu penjadwal')
        self.assertFalse(self.needs(order))

    def test_same_item_is_one_line(self):
        one, two = self.sell({self.goods: 5}, days=20), self.sell({self.goods: 4}, days=25)
        result = self.needs(one, two).action_create_rfq()
        draft = self.drafts(one)
        self.assertEqual((draft.order_line.product_qty, draft.origin), (9, f'{one.name}, {two.name}'))
        self.assertEqual((result['res_model'], result['res_id']), ('purchase.order', draft.id), 'satu draf langsung dibuka')
        self.assertEqual((one.order_line.supply_state, two.order_line.supply_state), ('preparing', 'preparing'))
        draft.order_line.with_user(self.supply).product_qty = 12
        draft.button_confirm()
        self.sync()
        self.assertEqual((one.order_line.supply_state, two.order_line.supply_state), ('ordered', 'ordered'))

    def test_works_with_the_automatic_link_switched_off(self):
        self.company.supply_link_origin = False
        order = self.sell({self.goods: 5})
        self.needs(order).action_create_rfq()
        self.assertEqual(self.state(order), 'preparing')

    def test_last_known_vendor_is_proposed(self):
        """Harganya sudah lewat, tetapi pemasoknya masih orang yang sama."""
        loose = self.item('Barang Harga Pemasok Lewat', vendor=False)
        today = fields.Date.today()
        self.env['product.supplierinfo'].create([{'partner_id': self.vendor.id, 'product_tmpl_id': loose.product_tmpl_id.id, 'price': 103, 'date_end': today - timedelta(days=30)}])
        order = self.sell({loose: 1})
        wizard = self.env['clickerp.supply.vendor'].with_user(self.supply).browse(self.needs(order).action_create_rfq()['res_id'])
        self.assertEqual(wizard.line_ids.vendor_id, self.vendor)
        self.assertIn('103', wizard.line_ids.note)
        wizard.action_apply()
        self.assertEqual(self.drafts(order).partner_id, self.vendor)

    def test_missing_vendor_is_asked(self):
        loose = self.item('Barang Tanpa Pemasok', vendor=False)
        order, second = self.sell({loose: 3, self.goods: 1}), self.sell({loose: 2})
        action = self.needs(order, second).action_create_rfq()
        self.assertEqual(action['res_model'], 'clickerp.supply.vendor')
        self.assertFalse(self.drafts(order), 'belum ada yang dibuat sebelum pemasoknya dipilih')
        wizard = self.env['clickerp.supply.vendor'].with_user(self.supply).browse(action['res_id'])
        self.assertEqual((wizard.line_ids.product_id, wizard.line_ids.qty), (loose, 5))
        with self.assertRaises(UserError):
            wizard.action_apply()
        with Form(wizard) as form, form.line_ids.edit(0) as line:
            line.vendor_id = self.vendor
        wizard.action_apply()
        draft = self.drafts(order)
        self.assertEqual((len(draft), {l.product_id: l.product_qty for l in draft.order_line}), (1, {loose: 5, self.goods: 1}))

    def test_second_buyer_gets_nothing(self):
        order = self.sell({self.goods: 5})
        rows = self.needs(order)
        rows.action_create_rfq()
        self.env.flush_all()
        self.env.invalidate_all()        # daftar di layar pembeli kedua masih memuat baris yang sudah hilang
        with self.assertRaisesRegex(UserError, 'sudah diproses'):
            self.env['clickerp.supply.need'].with_user(self.supply).browse(rows.ids).action_create_rfq()
        self.assertEqual(len(self.drafts(order)), 1)

    def test_partly_delivered_needs_the_rest(self):
        self.have(self.goods, 4)
        order = self.sell({self.goods: 10})
        self.ship(order)
        self.assertEqual(self.needs(order).qty, 6)
        self.assertEqual(order.order_line.supply_text, '4 terkirim, 6 belum diproses')

    def test_made_items_are_left_to_production(self):
        made = self.item('Barang Rakitan', vendor=False)
        self.env['mrp.bom'].create({'product_tmpl_id': made.product_tmpl_id.id, 'type': 'normal', 'bom_line_ids': [(0, 0, {'product_id': self.cable.id, 'product_qty': 1})]})
        self.assertFalse(self.needs(self.sell({made: 2})))

    def test_other_company_is_not_shown(self):
        order = self.sell({self.goods: 5})
        rows = self.needs(order)
        other = self.env['res.company'].create({'name': 'Perusahaan Lain'})
        self.supply.sudo().write({'company_ids': [(4, other.id)]})
        self.assertFalse(self.env['clickerp.supply.need'].with_user(self.supply).with_context(allowed_company_ids=other.ids).search([('id', 'in', rows.ids)]))
        purchase = self.env['purchase.order'].with_company(other).create({'partner_id': self.vendor.id, 'company_id': other.id, 'origin': order.name})
        self.assertFalse(purchase._dp_sale_orders())

    def test_buyer_never_sees_the_selling_price(self):
        order = self.sell({self.goods: 5})
        row = self.needs(order).read()[0]
        self.assertFalse([name for name in row if 'price' in name or 'amount' in name])
        self.assertNotIn(100000, row.values())
        with self.assertRaises(AccessError):
            self.needs(order).with_user(self.sales).read(['product_id'])

    def test_only_buyers_create_it(self):
        order = self.sell({self.goods: 5})
        chief = self.person('Direktur Baca Uji', 'role_director')
        rows = self.needs(order).with_user(chief)
        self.assertEqual(rows.product_id, self.goods, 'Direktur boleh melihat')
        with self.assertRaises(AccessError):
            rows.action_create_rfq()

    def test_take_from_stock(self):
        order = self.sell({self.goods: 5})
        purchase = self.buy({self.goods: 5}, origin=order.name)
        Release = self.env['clickerp.supply.release'].with_user(self.supply)
        self.sync()
        self.assertFalse(Release.search([('order_name', '=', order.name)]))
        self.have(self.goods, 5)
        self.sync()
        row = Release.search([('order_name', '=', order.name)])
        self.assertEqual((row.qty, row.purchase_name), (5, purchase.name))
        row.action_take_from_stock()
        self.assertEqual((order.order_line.supply_state, purchase.state), ('ready', 'purchase'))
        self.env.flush_all()
        self.assertFalse(Release.search([('order_name', '=', order.name)]))
        self.env.invalidate_all()
        with self.assertRaisesRegex(UserError, 'sudah berubah'):
            Release.browse(row.ids).action_take_from_stock()
