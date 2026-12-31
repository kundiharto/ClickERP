"""Bawaan untuk perusahaan yang baru mulai memakai ClickERP, ditemukan saat gladi bersih dari database kosong."""
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestFirstDay(TransactionCase):

    def test_new_goods_are_tracked_from_every_product_menu(self):
        for xmlid in ('sale.product_template_action', 'purchase.product_normal_action_puchased', 'stock.product_template_action_product'):
            with self.subTest(action=xmlid):
                context = safe_eval(self.env.ref(xmlid).context)
                form = Form(self.env['product.template'].with_context(**{key: value for key, value in context.items() if key.startswith('default_')}))
                self.assertTrue(form.is_storable)
                form.type = 'service'
                self.assertFalse(form.is_storable)

    def test_only_a_company_without_entries_gets_the_starting_choices(self):
        from odoo.addons.clickerp_roles import post_init_hook
        fresh, used = self.env['res.company'].create([{'name': 'Baru Mulai'}, {'name': 'Sudah Jalan'}])
        used.write({'inventory_valuation': 'periodic', 'stock_text_confirmation': True})
        account = self.env['account.account'].with_company(used).create({'name': 'Uji', 'code': 'UJI1', 'account_type': 'asset_current', 'company_ids': [(6, 0, used.ids)]})
        journal = self.env['account.journal'].with_company(used).create({'name': 'Uji', 'code': 'UJI', 'type': 'general', 'company_id': used.id})
        self.env['account.move'].with_company(used).create({'journal_id': journal.id, 'line_ids': [(0, 0, {'account_id': account.id, 'debit': 0, 'credit': 0})]})
        post_init_hook(self.env)
        self.assertEqual((fresh.inventory_valuation, fresh.cost_method, fresh.stock_text_confirmation), ('real_time', 'average', False))
        self.assertEqual((used.inventory_valuation, used.stock_text_confirmation), ('periodic', True))

    def test_price_lists_follow_the_second_currency(self):
        from odoo.addons.clickerp_roles import post_init_hook
        if self.env['account.move'].search_count([], limit=1):
            self.skipTest('Pilihan awal hanya untuk database yang belum punya jurnal')
        everyone, price_lists = self.env.ref('base.group_user'), self.env.ref('product.group_product_pricelist')
        self.env.ref('base.USD').active = self.env.ref('base.IDR').active = True
        everyone.sudo()._remove_group(price_lists)
        self.assertNotIn(price_lists, everyone.all_implied_ids)
        post_init_hook(self.env)
        self.assertIn(price_lists, everyone.all_implied_ids)

    def test_the_valuation_choice_is_on_the_settings_page(self):
        arch = self.env['res.config.settings'].get_view(self.env.ref('base.res_config_settings_view_form').id, 'form')['arch']
        for name in ('inventory_valuation', 'inventory_period', 'cost_method'):
            self.assertIn(f'name="{name}"', arch)
