"""Tiap pemeriksa dibuktikan dua arah: belum beres saat datanya kosong, beres setelah diisi."""
from base64 import b64encode
from io import BytesIO

from PIL import Image

from odoo import Command
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_setup.registry import DONE, MISSING, OFF, REVIEW, STEPS


@tagged('post_install', '-at_install', 'clickerp_setup')
class TestSetupSteps(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'YourCompany'})
        cls.env.user.company_ids += cls.company
        cls.indonesia = cls.env.ref('base.id')

    def state(self, key):
        step = STEPS[key]
        if not all(model in self.env for model in step.needs):
            self.skipTest(f'Modul untuk {key} tidak terpasang')
        self.env.flush_all()
        return self.env['clickerp.setup.guide']._check(step, self.company)[0]

    def detail(self, key):
        return self.env['clickerp.setup.guide']._check(STEPS[key], self.company)[1]

    def both(self, key, fill, before=MISSING):
        """Sebelum diisi belum beres, sesudahnya beres."""
        self.assertEqual(self.state(key), before, f'{key} sebelum diisi')
        fill()
        self.assertEqual(self.state(key), DONE, f'{key} sesudah diisi')

    # ------------------------------------------------------------------ identitas
    def test_identity(self):
        self.both('identity.name', lambda: self.company.write({'name': 'PT Uji Siap'}))
        self.both('identity.address', lambda: self.company.write({'street': 'Jl. Uji 1', 'city': 'Bandung', 'country_id': self.indonesia.id, 'phone': '022', 'email': 'a@example.com'}))
        self.both('identity.tax_number', lambda: self.company.write({'vat': '1234567890123456'}))
        picture = BytesIO()
        Image.new('RGB', (40, 20), (12, 120, 90)).save(picture, 'PNG')
        self.both('identity.logo', lambda: self.company.write({'logo': b64encode(picture.getvalue()).decode()}))

    def test_quotation_layout(self):
        def fill():
            self.env['clickerp.quotation.layout'].create({'company_id': self.company.id, 'footer_name': 'PT Uji', 'bank_lines': 'Bank Uji 123'})
        self.both('identity.quotation', fill)

    # ------------------------------------------------------------------ orang
    def test_two_admins(self):
        users = self.env['res.users'].search([('company_ids', 'in', self.company.ids), ('share', '=', False)])
        (users - self.env.user).write({'company_ids': [Command.unlink(self.company.id)]})
        first = new_test_user(self.env, 'siap_satu', 'base.group_user,base.group_system', company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.assertTrue(first)
        self.both('people.admins', lambda: new_test_user(self.env, 'siap_dua', 'base.group_user,base.group_system', company_id=self.company.id, company_ids=[Command.set(self.company.ids)]))

    def test_roles_and_jobs(self):
        role = lambda name: self.env.ref(f'clickerp_roles.{name}', raise_if_not_found=False)     # noqa: E731
        if not role('role_sales'):
            self.skipTest('Paket peran tidak terpasang')
        kw = {'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)]}
        lone = new_test_user(self.env, 'siap_tanpa', 'base.group_user', **kw)
        boss = new_test_user(self.env, 'siap_bos', 'base.group_user,clickerp_roles.role_admin', **kw)
        self.assertTrue(boss)
        self.assertEqual(self.state('people.roles'), REVIEW)
        self.assertIn(lone.name, self.detail('people.roles'))
        self.assertEqual(self.state('people.jobs'), REVIEW)
        lone.group_ids += role('role_sales') + role('role_supply_manager') + role('role_accountant')
        self.assertEqual((self.state('people.roles'), self.state('people.jobs')), (DONE, DONE))

    # ------------------------------------------------------------------ keuangan
    def book(self, *lines):
        """Jurnal terbit di perusahaan uji: (akun, saldo)."""
        journal = self.env['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'general')], limit=1)
        move = self.env['account.move'].with_company(self.company).create({'journal_id': journal.id, 'line_ids': [
            Command.create({'account_id': account.id, 'debit': max(amount, 0), 'credit': max(-amount, 0)}) for account, amount in lines]})
        move.action_post()
        return move

    def chart(self):
        self.company.write({'country_id': self.indonesia.id, 'currency_id': self.env.ref('base.IDR').id})
        self.env['account.chart.template'].try_loading('id', self.company, install_demo=False)

    def account(self, kind):
        return self.env['account.account'].with_company(self.company).search([('account_type', '=', kind), ('company_ids', 'in', self.company.ids)], limit=1)

    def test_books(self):
        if 'account.move' not in self.env:
            self.skipTest('Akuntansi tidak terpasang')
        self.both('finance.chart', self.chart)
        self.company.country_id = self.env.ref('base.us')
        self.assertEqual(self.state('finance.chart'), MISSING, 'bagan akun negara lain')
        self.company.country_id = self.indonesia

        bank = self.env['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'bank')])
        self.both('finance.bank', lambda: bank.write({'bank_account_id': self.env['res.partner.bank'].create({'partner_id': self.company.partner_id.id, 'account_number': '998877'}).id}))
        self.both('finance.opening', lambda: self.book((self.account('asset_cash'), 500), (self.account('equity'), -500)))

    def test_valuation(self):
        if 'stock.quant' not in self.env:
            self.skipTest('Stok tidak terpasang')
        self.company.write({'inventory_valuation': 'periodic', 'cost_method': 'average'})
        self.both('finance.valuation', lambda: self.company.write({'inventory_valuation': 'real_time'}), before=REVIEW)
        self.company.cost_method = 'standard'
        self.assertEqual(self.state('finance.valuation'), REVIEW)

    def test_opening_stock_matches_the_books(self):
        """Kesalahan yang ditemukan saat gladi: stok awal ada, tetapi saldo Persediaannya tidak ikut dijurnal."""
        if 'stock.quant' not in self.env:
            self.skipTest('Stok tidak terpasang')
        self.chart()
        self.company.inventory_valuation = 'periodic'
        self.assertEqual(self.state('finance.opening_stock'), OFF)
        self.company.inventory_valuation = 'real_time'
        house = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        goods = self.env['product.product'].with_company(self.company).create({'name': 'Alat Siap', 'type': 'consu', 'is_storable': True, 'standard_price': 100})
        self.env['stock.quant'].with_company(self.company).with_context(inventory_mode=True).create({'product_id': goods.id, 'location_id': house.lot_stock_id.id, 'inventory_quantity': 5}).action_apply_inventory()
        self.assertEqual(self.state('stock.opening'), DONE)
        self.assertEqual(self.state('finance.opening_stock'), MISSING)
        self.book((self.company.account_stock_valuation_id, 500), (self.account('equity'), -500))
        self.assertEqual(self.state('finance.opening_stock'), DONE)
        # sesudah berdagang, selisih karena barang yang belum ditagih bukan kesalahan
        self.env['stock.quant'].with_company(self.company)._update_available_quantity(goods, house.lot_stock_id, 3)
        self.assertEqual(self.state('finance.opening_stock'), MISSING)
        bill = self.env['account.move'].with_company(self.company).create({'move_type': 'in_invoice', 'partner_id': self.env['res.partner'].create({'name': 'Pemasok Siap'}).id, 'invoice_date': '2026-12-01',
                                                                           'ref': 'S-1', 'invoice_line_ids': [Command.create({'name': 'Biaya', 'price_unit': 10, 'account_id': self.account('expense').id, 'tax_ids': []})]})
        bill.action_post()
        self.assertEqual(self.state('finance.opening_stock'), DONE)

    # ------------------------------------------------------------------ penjualan, gudang, sambungan
    def test_a_customer_without_a_tax_number_counts(self):
        if 'sale.order' not in self.env:
            self.skipTest('Penjualan tidak terpasang')
        own = self.env['res.company'].search([]).partner_id | self.env['res.users'].with_context(active_test=False).search([]).partner_id
        if 'hr.employee' in self.env:
            own |= self.env['hr.employee'].with_context(active_test=False).search([]).work_contact_id
        others = self.env['res.partner'].search([('parent_id', '=', False), ('id', 'not in', own.ids)])
        if len(others) > 50:
            self.skipTest('Database ini sudah berisi pelanggan')
        for partner in others:
            partner.parent_id = self.company.partner_id
        self.both('sales.customers', lambda: self.env['res.partner'].create({'name': 'CV Tanpa NPWP'}))

    def test_terms(self):
        def fill():
            control = self.env['clickerp.sale.control'].create({'company_id': self.company.id})
            control.payment_term_id = self.env['account.payment.term'].create({'name': 'Uji 30'})
            control.approver_ids = new_test_user(self.env, 'siap_setuju', 'base.group_user,sales_team.group_sale_manager', company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.both('sales.terms', fill)

    def test_warehouse_name(self):
        if 'stock.warehouse' not in self.env:
            self.skipTest('Stok tidak terpasang')
        house = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        house.name = 'My Company'
        self.both('stock.warehouse', lambda: house.write({'name': 'Gudang Utama'}), before=REVIEW)

    def test_goods(self):
        if 'stock.quant' not in self.env or 'sale.order' not in self.env:
            self.skipTest('Penjualan dan stok tidak terpasang')
        self.env['product.template'].search([('type', '=', 'consu')]).active = False
        category = self.env['product.category'].create({'name': 'Alat Siap'})
        goods = []
        self.both('products.exist', lambda: goods.append(self.env['product.template'].create({'name': 'Alat', 'type': 'consu', 'is_storable': False, 'list_price': 0, 'categ_id': False})))
        self.both('products.tracked', lambda: goods[0].write({'is_storable': True}), before=REVIEW)
        self.both('products.price', lambda: goods[0].write({'list_price': 100}), before=REVIEW)
        self.both('products.category', lambda: goods[0].write({'categ_id': category.id}), before=REVIEW)

    def test_waiting_counts_and_negative_stock(self):
        if 'stock.quant' not in self.env:
            self.skipTest('Stok tidak terpasang')
        house = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        goods = self.env['product.product'].create({'name': 'Alat Hitung', 'type': 'consu', 'is_storable': True})
        Quant = self.env['stock.quant'].with_company(self.company)
        self.assertEqual(self.state('stock.negative'), DONE)
        Quant._update_available_quantity(goods, house.lot_stock_id, -2)
        self.assertEqual(self.state('stock.negative'), REVIEW)
        Quant._update_available_quantity(goods, house.lot_stock_id, 7)
        self.assertEqual((self.state('stock.negative'), self.state('stock.opening')), (DONE, DONE))
        Quant.search([('product_id', '=', goods.id), ('location_id', '=', house.lot_stock_id.id)]).with_context(inventory_mode=True).inventory_quantity = 4
        self.assertEqual(self.state('stock.opening'), REVIEW, 'hitungan yang belum diterapkan')

    def test_regions_only_matter_in_indonesia(self):
        self.company.country_id = self.env.ref('base.sg')
        self.assertEqual(self.state('stock.regions'), OFF)

    def test_service_and_staff(self):
        def warranty():
            self.env['clickerp.warranty.policy'].create({'company_id': self.company.id, 'covered_text': 'Kerusakan pabrik'})
        self.both('service.warranty', warranty)
        first, second = (new_test_user(self.env, login, 'base.group_user', company_id=self.company.id, company_ids=[Command.set(self.company.ids)]) for login in ('siap_krj1', 'siap_krj2'))
        hire = lambda user: self.env['hr.employee'].create({'name': user.name, 'user_id': user.id, 'company_id': self.company.id})     # noqa: E731
        self.assertEqual(self.state('staff.employees'), MISSING)
        hire(first)
        self.both('staff.employees', lambda: hire(second), before=REVIEW)
        self.both('staff.policy', lambda: self.env['hcm.policy']._for(self.company).write({'setup_done': True}))

    def test_mail_and_address(self):
        self.env['ir.mail_server'].search([]).active = False
        self.both('connections.email', lambda: self.env['ir.mail_server'].create({'name': 'Uji', 'smtp_host': 'smtp.example.com'}))
        self.env['ir.config_parameter'].set_str('web.base.url', 'http://localhost:8069')
        self.assertEqual(self.state('connections.address'), MISSING)
        self.env['ir.config_parameter'].set_str('web.base.url', 'http://erp.example.com')
        self.both('connections.address', lambda: self.env['ir.config_parameter'].set_str('web.base.url', 'https://erp.example.com'), before=REVIEW)

    def test_no_secret_or_salary_in_the_answers(self):
        """Keterangannya dibaca manajer bagian lain, jadi tidak boleh memuat angka uang atau kunci."""
        for key in ('finance.opening', 'finance.opening_stock', 'connections.staff_key', 'connections.email', 'staff.payroll'):
            step = STEPS[key]
            if all(model in self.env for model in step.needs):
                self.assertNotRegex(self.detail(key), r'Rp|[0-9]{5,}')
