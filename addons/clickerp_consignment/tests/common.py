from odoo import Command
from odoo.tests import TransactionCase, new_test_user


class ConsignCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True, 'tracking_disable': True})
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        cls.company.write({'consign_in': True, 'consign_out': True, 'consign_in_document': 'bill', 'consign_in_account_id': False, 'consign_out_days': 30, 'consign_out_old': 90, 'consign_out_auto': False})
        sales = 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager'
        cls.ani, cls.budi = [new_test_user(cls.env, f'titip_{n.lower()}', sales, name=n) for n in ('Ani', 'Budi')]
        cls.maya = new_test_user(cls.env, 'titip_maya', f'{sales},sales_team.group_sale_manager', name='Maya')
        cls.keeper = new_test_user(cls.env, 'titip_gudang', 'stock.group_stock_user', name='Gudang')
        cls.buyer = new_test_user(cls.env, 'titip_beli', 'purchase.group_purchase_user', name='Pembelian')
        cls.finance = new_test_user(cls.env, 'titip_keuangan', 'account.group_account_user,account.group_account_invoice', name='Keuangan')
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.shelf = cls.warehouse.lot_stock_id
        account = lambda code, name, kind: cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind})      # noqa: E731
        cls.stock_account, cls.cost_account = account('119911', 'Persediaan Uji', 'asset_current'), account('519911', 'Pokok Uji', 'expense_direct_cost')
        cls.categ = cls.env['product.category'].create({'name': 'Uji Titip', 'property_valuation': 'real_time', 'property_cost_method': 'average', 'property_stock_valuation_account_id': cls.stock_account.id, 'property_account_expense_categ_id': cls.cost_account.id})
        cls.goods, cls.serial = cls.env['product.product'].create([
            {'name': 'Barang Titipan Uji', 'type': 'consu', 'is_storable': True, 'categ_id': cls.categ.id, 'list_price': 1000, 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()], 'invoice_policy': 'delivery'},
            {'name': 'Alat Berseri Uji', 'type': 'consu', 'is_storable': True, 'tracking': 'serial', 'categ_id': cls.categ.id, 'list_price': 5000, 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()], 'invoice_policy': 'delivery'}])
        cls.supplier, cls.shop, cls.buyer_partner = cls.env['res.partner'].create([{'name': 'PT Penitip', 'is_company': True}, {'name': 'Toko Titipan', 'is_company': True, 'user_id': cls.ani.id}, {'name': 'PT Pembeli', 'is_company': True}])
        cls.layout = cls.env['clickerp.quotation.layout']._for(cls.company) or cls.env['clickerp.quotation.layout'].create({'company_id': cls.company.id})
        cls.layout.hold_below_limit = False

    def validate(self, pickings, user=None):
        pickings = pickings.with_user(user or self.keeper).sudo(False)
        pickings.move_ids.picked = True
        pickings.with_context(skip_backorder=True).button_validate()
        self.env.invalidate_all()
        self.assertEqual(set(pickings.mapped('state')), {'done'})

    def confirm(self, order):
        order.sudo().action_confirm()
        self.assertEqual(order.state, 'sale')
        return order

    def ready(self, product=None):
        self.env.invalidate_all()
        return (product or self.goods).with_context(warehouse_id=self.warehouse.id, sale_ready_only=True).free_qty

    def own_value(self, product=None):
        self.env.invalidate_all()
        return (product or self.goods).with_company(self.company).total_value

    def buy(self, qty, price, product=None):
        """Barang milik sendiri, dibeli dan diterima biasa."""
        order = self.env['purchase.order'].create({'partner_id': self.buyer_partner.id, 'order_line': [Command.create({'product_id': (product or self.goods).id, 'product_qty': qty, 'price_unit': price, 'tax_ids': [Command.clear()]})]})
        order.sudo().button_confirm()
        self.validate(order.picking_ids)
        return order

    def book(self, account):
        """Saldo akun ini di pembukuan."""
        self.env.flush_all()
        return round(sum(self.env['account.move.line'].search([('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance')), 2)

    def sell(self, qty, product=None):
        order = self.env['sale.order'].create({'partner_id': self.buyer_partner.id, 'user_id': self.ani.id, 'order_line': [Command.create({'product_id': (product or self.goods).id, 'product_uom_qty': qty})]})
        self.confirm(order)
        self.validate(order.picking_ids)
        return order
