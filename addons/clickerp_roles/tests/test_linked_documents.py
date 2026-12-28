from lxml import etree

from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_doc_links.models.doc_link import TARGETS


@tagged('post_install', '-at_install', 'clickerp_roles', 'linked_documents')
class TestLinkedDocuments(TransactionCase):
    """Tautan nomor dokumen tidak boleh berujung galat: yang boleh dibaca sebuah peran, formulirnya harus terbuka."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.partner = cls.env['res.partner'].create({'name': 'Rekan Tautan'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Tautan', 'is_storable': True, 'invoice_policy': 'order', 'list_price': 987654})
        cls.sale = cls.env['sale.order'].create({'partner_id': cls.partner.id, 'order_line': [(0, 0, {'product_id': cls.product.id, 'product_uom_qty': 2, 'price_unit': 987654})]})
        cls.sale.action_confirm()
        cls.invoice = cls.sale._create_invoices()
        cls.purchase = cls.env['purchase.order'].create({'partner_id': cls.partner.id, 'origin': cls.sale.name, 'order_line': [(0, 0, {'product_id': cls.product.id, 'product_qty': 2, 'price_unit': 54321})]})
        cls.purchase.button_confirm()
        cls.production = cls.env['mrp.production'].create({'product_id': cls.product.id, 'product_qty': 1})
        cls.production.action_confirm()
        cls.documents = [cls.sale, cls.invoice, cls.purchase, cls.sale.picking_ids, cls.purchase.picking_ids, cls.production]
        cls.roles = cls.env['res.groups'].search([('privilege_id', '=', cls.env.ref('clickerp_roles.privilege_roles').id)])

    def fields_of(self, record):
        arch = etree.fromstring(record.get_view(view_type='form')['arch'])
        return {node.get('name') for node in arch.xpath('//field[not(ancestor::field)]')} & set(record._fields)

    def test_every_readable_document_opens_for_every_role(self):
        self.assertLessEqual({record._name for record in self.documents}, {model for model, _name in TARGETS})
        for role in self.roles:
            user = new_test_user(self.env, f'tautan_{role.id}', groups='base.group_user', group_ids=role.ids)
            for record in self.documents:
                record = record[:1].with_user(user)
                if not record.has_access('read'):
                    continue
                with self.subTest(role=role.name, document=record._name):
                    self.env.flush_all()
                    self.env.invalidate_all()
                    self.assertTrue(record.web_read({name: {} for name in self.fields_of(record)}))

    def test_warehouse_opens_the_purchase_without_its_price(self):
        user = new_test_user(self.env, 'gudang_tautan', groups='base.group_user', group_ids=self.env.ref('clickerp_roles.role_warehouse').ids)
        self.env.flush_all()
        self.env.invalidate_all()
        purchase = self.purchase.with_user(user)
        seen = str(purchase.web_read({name: {} for name in self.fields_of(purchase)}))
        self.assertNotIn('54321', seen)
        self.assertNotIn('108642', seen)
        self.assertEqual((purchase.approval_status, purchase.approval_needed, purchase.approval_note), ('none', False, False))

    def test_approval_result_is_not_shared_between_readers(self):
        """Hasil kosong untuk Gudang tidak boleh terbaca oleh yang berhak dalam proses yang sama."""
        user = new_test_user(self.env, 'gudang_kedua', groups='base.group_user', group_ids=self.env.ref('clickerp_roles.role_warehouse').ids)
        draft = self.env['purchase.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {'product_id': self.product.id, 'product_qty': 1000, 'price_unit': 9999999})]})
        gate = self.env['clickerp.approval.gate'].search([('model_id.model', '=', 'purchase.order')], limit=1) if 'clickerp.approval.gate' in self.env else False
        self.env.flush_all()
        self.env.invalidate_all()
        expected = draft.approval_needed
        self.env.invalidate_all()
        self.assertFalse(draft.with_user(user).approval_needed)
        self.assertEqual(draft.approval_needed, expected, gate)

    def test_buyer_opens_a_bill_that_came_from_an_expense(self):
        employee = self.env['hr.employee'].create({'name': 'Karyawan Tautan'})
        expense = self.env['hr.expense'].create({'name': 'Tol', 'employee_id': employee.id, 'product_id': self.env['product.product'].create({'name': 'Tol', 'can_be_expensed': True}).id, 'total_amount_currency': 15000})
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.partner.id, 'invoice_date': '2026-12-01', 'line_ids': [(0, 0, {'name': 'Tol', 'quantity': 1, 'price_unit': 15000, 'expense_id': expense.id, 'display_type': 'product'})]})
        user = new_test_user(self.env, 'pembeli_tautan', groups='base.group_user', group_ids=self.env.ref('clickerp_roles.role_supply').ids)
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertTrue(bill.with_user(user).has_access('read'))
        self.assertFalse(expense.with_user(user).has_access('read'))
        self.env.invalidate_all()
        self.assertTrue(bill.with_user(user).web_read({'tax_totals': {}})[0]['tax_totals'])

    def test_warehouse_opens_the_order_without_its_price(self):
        def shown(user):
            arch = etree.fromstring(self.sale.with_user(user).get_view(view_type='form')['arch'])
            return {node.get('name') for node in arch.xpath('//field') if node.get('invisible') not in ('1', 'True') and node.get('column_invisible') not in ('1', 'True')}
        prices = {'price_unit', 'price_subtotal', 'price_total', 'discount', 'tax_totals', 'amount_total', 'amount_untaxed'}
        users = {name: new_test_user(self.env, f'harga_{name}', groups='base.group_user', group_ids=self.env.ref(f'clickerp_roles.{name}').ids) for name in ('role_warehouse', 'role_production_manager', 'role_sales', 'role_accountant', 'role_director')}
        for name, user in users.items():
            seen = shown(user) & prices
            if name in ('role_warehouse', 'role_production_manager'):
                self.assertFalse(seen, name)
                self.assertIn('product_uom_qty', shown(user))
            else:
                self.assertTrue({'price_unit', 'tax_totals'} <= seen, name)
