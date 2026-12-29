"""Batas tiap templat peran: yang harus bisa dan yang harus ditolak, dijalankan sebagai penggunanya."""
from lxml import etree

from odoo import Command
from odoo.addons.clickerp_ai.models.ai_tools import ToolError
from odoo.addons.clickerp_ai_native.models.forecast import tool_forecast_cashflow
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestRoleLimits(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {}
        for role in ('sales', 'sales_admin', 'sales_manager', 'supply', 'warehouse', 'accountant', 'production', 'director'):
            cls.users[role] = cls._person(role, 'role_' + role)
        cls.mate = cls._person('rekan', 'role_sales')
        cls.vendor = cls.env['res.partner'].create({'name': 'Pemasok Batas', 'supplier_rank': 1})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Batas'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Batas', 'is_storable': True, 'standard_price': 1000, 'list_price': 2000, 'invoice_policy': 'order'})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.stock = cls.warehouse.lot_stock_id

    @classmethod
    def _person(cls, name, *roles):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': name, 'login': 'batas_' + name, 'email': name + '@example.com', 'group_ids': [Command.set([cls.env.ref('clickerp_roles.' + r).id for r in roles])]})

    def test_product_warning_is_shown(self):
        self.product.sale_line_warn_msg = 'Produk ini akan dihentikan'
        self.product.purchase_line_warn_msg = 'Minimal pesan 10'
        order = self.as_('sales', 'sale.order').create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': self.product.id})]})
        self.assertIn('dihentikan', order.sale_warning_text)
        purchase = self.as_('supply', 'purchase.order').create({'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.product.id})]})
        self.assertIn('Minimal pesan 10', purchase.purchase_warning_text)

    def test_every_visible_menu_can_be_opened(self):
        """Menu yang menjalankan tindakan server menuntut hak mengubah, kecuali kelompoknya ditulis di tindakannya."""
        refused = []
        others = {role: self._person('menu_' + role, 'role_' + role) for role in ('supply_manager', 'finance_manager', 'production_manager', 'hr', 'hr_manager', 'service_manager')}
        for role, user in {**self.users, **others}.items():
            seen = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()
            for menu in self.env['ir.ui.menu'].sudo().browse(seen):
                action = menu.action
                if not action or action._name != 'ir.actions.server' or any(int(up) not in seen for up in menu.parent_path.split('/') if up):
                    continue
                try:
                    action.with_user(user)._can_execute_action_on_records(self.env[action.model_id.model].with_user(user))
                except AccessError:
                    refused.append((role, menu.complete_name))
        self.assertFalse(refused)

    def as_(self, role, model):
        return self.env[model].with_user(self.users.get(role) or role)

    def denied(self, call):
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            call()
            self.env.flush_all()

    def _quotation(self, user, qty=2):
        return self.as_(user, 'sale.order').create({'partner_id': self.customer.id, 'order_line': [Command.create({'product_id': self.product.id, 'product_uom_qty': qty})]})

    def _purchase(self, qty=10):
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.product.id, 'product_qty': qty, 'price_unit': 1500})]})
        order.button_confirm()
        if order.state != 'purchase':
            order.button_approve()
        return order

    # ------------------------------------------------------------------ penjualan
    def test_01_sales_reads_all_but_changes_own(self):
        order = self._quotation('sales')
        self.assertEqual(order.user_id, self.users['sales'])
        mine, theirs = order.with_user(self.users['sales']), order.with_user(self.mate)
        mine.write({'client_order_ref': 'PO-1'})
        self.assertFalse(mine.held_by_note)
        self.assertEqual(theirs.amount_total, mine.amount_total)
        self.assertIn(self.users['sales'].name, theirs.held_by_note)
        theirs.message_post(body='Pelanggannya menelepon')
        self.assertEqual(theirs.copy().user_id, self.mate, 'salinan menjadi milik penyalinnya')
        for change in (lambda: theirs.write({'client_order_ref': 'x'}), lambda: theirs.order_line.write({'product_uom_qty': 9}), lambda: theirs.order_line.unlink(),
                       lambda: self.as_(self.mate, 'sale.order.line').create({'order_id': order.id, 'product_id': self.product.id}),
                       lambda: theirs.write({'user_id': self.mate.id}), theirs.action_confirm, theirs.action_cancel):
            self.denied(change)
        order.with_user(self.users['sales_admin']).write({'client_order_ref': 'PO-2'})
        order.with_user(self.users['sales_manager']).write({'client_order_ref': 'PO-3'})
        order.sudo().user_id = False
        theirs.invalidate_recordset()
        theirs.write({'user_id': self.mate.id})

    def test_01b_invoice_button_follows_the_owner(self):
        """Pesanan milik sales lain: tombolnya tidak ada, dan dari daftar alasannya disebutkan."""
        mine, order = self._quotation(self.mate), self._quotation('sales')
        (mine | order).sudo().action_confirm()
        arch = etree.fromstring(self.as_(self.mate, 'sale.order').get_view(view_type='form')['arch'])
        action = str(self.env.ref('sale.action_view_sale_advance_payment_inv').id)
        buttons = [b.get('invisible') or '' for b in arch.iter('button') if b.get('name') == action]
        self.assertTrue(buttons and all('held_by_note' in b for b in buttons), buttons)
        Wizard = self.as_(self.mate, 'sale.advance.payment.inv')
        with self.assertRaises(UserError) as caught:
            Wizard.with_context(active_model='sale.order', active_ids=(mine | order).ids).create({'advance_payment_method': 'delivered'}).create_invoices()
        self.assertNotIsInstance(caught.exception, AccessError)
        self.assertIn(order.name, str(caught.exception))
        self.assertIn(self.users['sales'].name, str(caught.exception))
        self.assertNotIn(mine.name, str(caught.exception))
        Wizard.with_context(active_model='sale.order', active_ids=mine.ids).create({'advance_payment_method': 'delivered'}).create_invoices()
        self.assertEqual(len(mine.sudo().invoice_ids), 1)
        self.assertFalse(order.sudo().invoice_ids)

    def test_02_leads_follow_their_owner(self):
        lead = self.as_('sales', 'crm.lead').create({'name': 'Prospek Batas', 'type': 'opportunity'})
        self.assertEqual(lead.user_id, self.users['sales'])
        self.denied(lambda: lead.with_user(self.mate).write({'name': 'x'}))
        lead.write({'user_id': self.mate.id})
        self.denied(lambda: lead.write({'name': 'x'}))
        lead.with_user(self.mate).write({'name': 'Sekarang milik rekan'})

    def test_03_second_role_does_not_lift_the_limit(self):
        """Sales yang merangkap gudang tetap hanya mengubah penawarannya sendiri."""
        both = self._person('rangkap', 'role_sales', 'role_warehouse')
        order = self._quotation('sales')
        self.denied(lambda: order.with_user(both).write({'client_order_ref': 'x'}))
        self._quotation(both).write({'client_order_ref': 'milik sendiri'})

    def test_04_warehouse_and_production_only_read_orders(self):
        order = self._quotation('sales')
        for role in ('warehouse', 'production'):
            theirs = order.with_user(self.users[role])
            self.assertTrue(theirs.name)
            self.assertFalse(theirs.has_access('write'))
            self.denied(lambda: theirs.write({'client_order_ref': 'x'}))
            self.denied(lambda: theirs.order_line.write({'price_unit': 1}))

    # ------------------------------------------------------------------ pembelian dan gudang
    def test_05_warehouse_never_sees_prices(self):
        order = self._purchase()
        move = order.picking_ids.move_ids
        for record, field in ((order, 'amount_total'), (order, 'tax_totals'), (order.order_line, 'price_unit'), (order.order_line, 'price_subtotal'), (self.product, 'standard_price'),
                              (self.product, 'total_value'), (move, 'price_unit'), (move, 'value')):
            self.denied(lambda: record.with_user(self.users['warehouse']).read([field]))
            self.assertTrue(record.with_user(self.users['supply']).read([field]))
        self.denied(lambda: self.as_('warehouse', 'purchase.order.line').search([('price_unit', '>', 1)]))
        self.denied(lambda: self.as_('warehouse', 'account.move').search([('move_type', '=', 'in_invoice')]))
        self.assertTrue(order.order_line.with_user(self.users['warehouse']).product_qty)
        self.as_('warehouse', 'purchase.order').get_views([(False, 'form'), (False, 'list')])

    def test_06_warehouse_works_and_value_stays_right(self):
        for method in ('standard', 'average', 'fifo'):
            with self.subTest(method):
                category = self.env['product.category'].create({'name': method, 'property_cost_method': method})
                self.product = self.env['product.product'].create({'name': 'Barang ' + method, 'is_storable': True, 'categ_id': category.id, 'list_price': 2000})
                order = self._purchase()
                receipt = order.picking_ids.with_user(self.users['warehouse'])
                receipt.move_ids.write({'quantity': 4, 'picked': True})
                receipt.with_context(skip_backorder=True).button_validate()
                rest = receipt.backorder_ids
                self.assertEqual(rest.sudo().move_ids.price_unit, 1500, 'harga terbawa ke sisa kiriman')
                rest.move_ids.write({'quantity': 6, 'picked': True})
                rest.button_validate()
                self.assertEqual((receipt.state, rest.state), ('done', 'done'))
                self.assertEqual(sum((receipt | rest).sudo().move_ids.mapped('value')), 15000)
                sale = self._quotation('sales', 3)
                sale.action_confirm()
                delivery = sale.sudo().picking_ids.with_user(self.users['warehouse'])
                delivery.move_ids.write({'quantity': 3, 'picked': True})
                delivery.button_validate()
                self.assertEqual(sale.order_line.qty_delivered, 3)

    def test_07_warehouse_counts_and_moves(self):
        user = self.users['warehouse']
        count = self.env['stock.quant'].with_user(user).with_context(inventory_mode=True).create({'product_id': self.product.id, 'location_id': self.stock.id, 'inventory_quantity': 20})
        with self.assertRaisesRegex(UserError, 'diterapkan manajer gudang'):   # staf menghitung, manajer yang menerapkan
            count.action_apply_inventory()
        count.with_user(self._person('kepala gudang', 'role_supply_manager')).action_apply_inventory()
        self.assertEqual(self.product.qty_available, 20)
        shelf = self.env['stock.location'].create({'name': 'Rak Batas', 'location_id': self.stock.id, 'usage': 'internal'})
        transfer = self.as_('warehouse', 'stock.picking').create({
            'picking_type_id': self.warehouse.int_type_id.id, 'location_id': self.stock.id, 'location_dest_id': shelf.id,
            'move_ids': [Command.create({'product_id': self.product.id, 'product_uom_qty': qty, 'location_id': self.stock.id, 'location_dest_id': shelf.id}) for qty in (2, 3)]})
        transfer.action_confirm()
        transfer.move_ids.picked = True
        transfer.button_validate()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(self.product.with_context(location=shelf.id).qty_available, 5)

    def test_08_warehouse_cannot_plant_a_price(self):
        move = self.as_('warehouse', 'stock.move').create({'product_id': self.product.id, 'product_uom_qty': 1, 'price_unit': 99, 'location_id': self.stock.id, 'location_dest_id': self.stock.id})
        self.assertFalse(move.sudo().price_unit)
        self.denied(lambda: move.write({'price_unit': 99}))

    def test_09_purchasing_buys_and_bills_without_the_warehouse_role(self):
        order = self.as_('supply', 'purchase.order').create({'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.product.id, 'product_qty': 1, 'price_unit': 10})]})
        order.button_confirm()
        self.assertFalse(self.as_('supply', 'sale.order').has_access('read'))
        point = self.env['stock.warehouse.orderpoint'].create({'product_id': self.product.id, 'product_min_qty': 5, 'product_max_qty': 9})
        self.assertGreater(point.with_user(self.users['supply']).qty_to_order, 0, 'pembeli melihat berapa yang perlu dipesan')
        order.sudo().filtered(lambda o: o.state == 'to approve').button_approve()
        picking = order.sudo().picking_ids
        self.denied(lambda: picking.with_user(self.users['supply']).button_validate())
        both = self._person('rangkap', 'role_supply', 'role_warehouse')
        picking.with_user(both).button_validate()
        self.assertEqual(picking.state, 'done')
        second = self.as_('supply', 'purchase.order').create({'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.product.id, 'product_qty': 1, 'price_unit': 10})]})
        second.button_confirm()
        second.button_cancel()
        self.assertEqual(second.state, 'cancel', 'pembeli tetap bisa membatalkan order yang barangnya belum datang')
        inquiry = self.env['pi.inquiry'].search([], limit=1) or self.env['pi.inquiry'].create({'customer_name': 'Calon Batas'})
        inquiry.with_user(self.users['supply']).read(['sale_order_count'])

    # ------------------------------------------------------------------ validasi barang
    def _picking(self, kind, qty=1):
        kinds = {'incoming': self.warehouse.in_type_id, 'outgoing': self.warehouse.out_type_id, 'internal': self.warehouse.int_type_id}
        places = {'incoming': (self.env.ref('stock.stock_location_suppliers'), self.stock), 'outgoing': (self.stock, self.env.ref('stock.stock_location_customers')), 'internal': (self.stock, self.stock)}
        self.env['stock.quant']._update_available_quantity(self.product, self.stock, qty)
        source, target = places[kind]
        picking = self.env['stock.picking'].create({'picking_type_id': kinds[kind].id, 'location_id': source.id, 'location_dest_id': target.id, 'move_ids': [Command.create({
            'product_id': self.product.id, 'product_uom_qty': qty, 'location_id': source.id, 'location_dest_id': target.id})]})
        picking.action_confirm()
        picking.move_ids.write({'quantity': qty, 'picked': True})
        return picking

    def test_09b_only_warehouse_roles_validate_goods_in_and_out(self):
        users = {**self.users, 'production_manager': self._person('manprod', 'role_production_manager'), 'supply_manager': self._person('mangudang', 'role_supply_manager'),
                 'finance_manager': self._person('mankeu', 'role_finance_manager')}
        for kind in ('incoming', 'outgoing'):
            for role in ('sales', 'sales_admin', 'sales_manager', 'accountant', 'finance_manager', 'supply', 'production', 'director'):
                with self.subTest(kind=kind, denied=role):
                    picking = self._picking(kind)
                    self.denied(lambda: picking.with_user(users[role]).button_validate())
                    self.assertNotEqual(picking.state, 'done')
            for role in ('warehouse', 'supply_manager', 'production_manager'):
                with self.subTest(kind=kind, allowed=role):
                    picking = self._picking(kind)
                    picking.with_user(users[role]).button_validate()
                    self.assertEqual(picking.state, 'done')

    def test_09c_production_moves_materials_but_not_deliveries(self):
        """Supervisor Produksi tetap memindahkan bahan di dalam gudang. Tombol Validasi hanya tampil bila akan diterima server."""
        production, both = self.users['production'], self._person('rangkap_produksi', 'role_production', 'role_warehouse')
        inside, delivery = self._picking('internal'), self._picking('outgoing')
        self.assertTrue(inside.with_user(production).can_validate_goods)
        self.assertFalse(delivery.with_user(production).can_validate_goods)
        self.assertTrue(delivery.with_user(both).can_validate_goods)
        arch = self.env['stock.picking'].with_user(production).get_view(view_type='form')['arch']
        buttons = [b.get('invisible') for b in etree.fromstring(arch).iter('button') if b.get('name') == 'button_validate']
        self.assertTrue(buttons and all('not can_validate_goods' in b for b in buttons), 'tombol Validasi mengikuti hak')
        guide = lambda user, picking: next(g for g in self.env['clickerp.guide.service'].with_user(user).with_context(lang='id_ID').for_record('stock.picking', picking.id)
                                           if g['code'].startswith('guide_picking_ready'))
        for reader in (production, self.users['sales']):
            found = guide(reader, delivery)
            self.assertEqual((found['reader'], found['buttons']), (True, []), 'panduan tidak menyuruh menekan tombol yang tidak ada')
            self.assertIn('Staf Gudang', found['waiting'])
            self.assertNotIn('Supervisor', found['waiting'])
        self.assertIn('button_validate', guide(both, delivery)['buttons'])
        self.assertIn('button_validate', guide(production, inside)['buttons'])
        inside.with_user(production).button_validate()
        self.assertEqual(inside.state, 'done')
        delivery.with_user(both).button_validate()
        self.assertEqual(delivery.state, 'done')

    def test_09d_production_still_finishes_its_order(self):
        part = self.env['product.product'].create({'name': 'Bahan Batas', 'is_storable': True})
        self.env['stock.quant']._update_available_quantity(part, self.stock, 5)
        bom = self.env['mrp.bom'].create({'product_tmpl_id': self.product.product_tmpl_id.id, 'product_qty': 1, 'bom_line_ids': [Command.create({'product_id': part.id, 'product_qty': 1})]})
        order = self.as_('production', 'mrp.production').create({'product_id': self.product.id, 'product_qty': 1, 'bom_id': bom.id})
        order.action_confirm()
        order.qty_producing = 1
        order.move_raw_ids.write({'quantity': 1, 'picked': True})
        order.button_mark_done()
        self.assertEqual(order.state, 'done')

    # ------------------------------------------------------------------ pimpinan
    def test_10_director_sees_everything_and_changes_nothing(self):
        director = self.users['director']
        sale, purchase = self._quotation('sales'), self._purchase(1)
        self.assertTrue(sale.with_user(director).read(['amount_total', 'margin']))
        self.assertTrue(purchase.with_user(director).read(['amount_total']))
        self.assertTrue(self.product.with_user(director).read(['standard_price']))
        for model in ('sale.order', 'sale.order.line', 'crm.lead', 'purchase.order', 'purchase.order.line', 'stock.picking', 'stock.move', 'stock.quant', 'account.move', 'account.move.line', 'account.payment',
                      'mrp.production', 'clickerp.helpdesk.ticket', 'hr.payslip', 'hr.payslip.line', 'hr.payslip.run', 'hr.salary.attachment', 'product.template', 'product.product'):
            records = self.env[model].with_user(director)
            self.assertTrue(records.has_access('read'), model)
            for operation in ('create', 'write', 'unlink'):
                self.assertFalse(records.has_access(operation), f'{model}: {operation}')
        self.assertFalse(self.as_('director', 'hr.employee').has_access('read'), 'data pribadi karyawan tetap di SDM')
        visible = self.env['ir.ui.menu'].with_user(director)._visible_menu_ids()
        for menu in ('sale.menu_sale_order', 'purchase.menu_purchase_root', 'stock.menu_stock_root', 'account.menu_finance', 'clickerp_payroll.menu_payroll_payslips'):
            self.assertIn(self.env.ref(menu).id, visible, menu)
        self.assertNotIn(self.env.ref('clickerp_payroll.menu_payroll_run_new').id, visible)

    def test_11_only_hr_and_director_open_payslips(self):
        total = self.env['hr.payslip'].search_count([])
        for role, user in self.users.items():
            self.assertEqual(self.env['hr.payslip'].with_user(user).search_count([]), total if role == 'director' else 0, role)

    # ------------------------------------------------------------------ rekomendasi
    def test_12_company_summaries_reach_only_their_audience(self):
        scope = lambda user, code: self.env['clickerp.insight.rule'].with_user(user)._summary_scope(code)
        whole = {'invoices_overdue': {'sales_manager', 'accountant', 'director'}, 'payment_risk': {'sales_manager', 'accountant', 'director'}, 'bills_due_soon': {'accountant', 'director'},
                 'cashflow_risk': {'accountant', 'director'}, 'stale_quotations': {'sales_admin', 'sales_manager', 'director'}, 'stale_leads': {'sales_admin', 'sales_manager', 'director'}}
        for code, roles in whole.items():
            for role, user in self.users.items():
                found = scope(user, code)
                if role in roles:
                    self.assertEqual(found, [], f'{code} {role}')
                elif role == 'sales' and code.startswith('stale'):
                    self.assertEqual(found, [('user_id', '=', user.id)])
                else:
                    self.assertIsNone(found, f'{code} {role}')

    def test_13_old_summary_is_emptied(self):
        sales = self.users['sales']
        rule = self.env['clickerp.insight.rule'].search([('code', '=', 'invoices_overdue')], limit=1)
        row = self.env['clickerp.insight'].create({'user_id': sales.id, 'code': 'invoices_overdue', 'title': '9 invoice (Rp 1 M)', 'amount': 1e9, 'count': 9, 'severity': 'warning', 'rule_id': rule.id, 'domain_id': rule.domain_id.id})
        self.env['clickerp.insight']._withhold_history()
        self.assertEqual((row.state, row.amount, row.count), ('expired', 0, 0))
        self.assertNotIn('Rp', row.title)

    def test_14_cash_forecast_needs_the_books(self):
        for role in ('sales', 'supply', 'warehouse', 'production'):
            env = self.env(user=self.users[role])
            self.denied(lambda: env['clickerp.forecast'].cashflow(4))
            with self.assertRaises(ToolError):
                tool_forecast_cashflow(env, {}, {})
        for role in ('accountant', 'director'):
            self.assertTrue(self.as_(role, 'clickerp.forecast').cashflow(4))

    # ------------------------------------------------------------------ layar pilih peran
    def test_15_every_role_explains_itself(self):
        roles = self.env['res.users'].default_get(['view_group_hierarchy'])['view_group_hierarchy']
        privilege = self.env.ref('clickerp_roles.privilege_roles')
        self.assertEqual({r['id'] for r in roles['clickerp_roles']}, set(privilege.group_ids.ids))
        for role in privilege.group_ids:
            self.assertTrue(role.role_area and role.role_allow and role.role_deny, role.name)
        self.assertNotIn(privilege.id, [p for c in roles['categories'] for p in c['privilege_ids']])
