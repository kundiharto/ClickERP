"""Pagar kolom: rahasia, model terblokir, dan modal/margin tidak boleh bocor lewat jalur mana pun (kolom, saringan, urutan, kelompok, jumlah)."""
import json

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models import ai_tools
from odoo.addons.clickerp_ai.models.ai_tools import (
    ToolError, _clean_domain, _get_model, _visible_fields, can_see_cost, run_tool)


@tagged('post_install', '-at_install', 'clickerp_ai')
class TestFieldGuard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_user = cls.env.ref('base.group_user')
        cls.plain = cls.env['res.users'].create({
            'name': 'Staf Biasa', 'login': 'staf_pagar',
            'group_ids': [(6, 0, [cls.group_user.id, cls.env.ref('base.group_partner_manager').id])]})

    def _run(self, user, name, args):
        env = self.env(user=user)
        text, err = run_tool(env, env['clickerp.ai.conversation'].create({}), name, args)
        return text, err

    def _search(self, user, model, domain, **kw):
        return self._run(user, 'search_records', {'model': model, 'domain': domain, 'fields': ['display_name'], **kw})

    def test_domain_cannot_probe_secrets_or_blocked_models(self):
        admin = self.env.ref('base.user_admin')
        for path in ('user_ids.password', 'user_ids.login', 'user_ids.totp_secret', 'user_ids.group_ids.name', 'create_uid.login',
                     'message_ids.body', 'kolom_ngawur', 'name.kolom', 'parent_id.kolom_ngawur', ''):
            text, err = self._search(admin, 'res.partner', [[path, '!=', False]])
            self.assertTrue(err, f'{path}: {text}')

    def test_domain_paths_still_useful(self):
        admin = self.env.ref('base.user_admin')
        for leaf in (['parent_id.name', 'ilike', 'a'], ['create_uid.name', 'ilike', 'a'], ['user_id', '=', admin.id],
                     ['country_id.code', '=', 'ID'], ['create_date', '>=', '2020-01-01'], ['id', '>', 0], ['display_name', 'ilike', 'a']):
            text, err = self._search(admin, 'res.partner', [leaf])
            self.assertFalse(err, f'{leaf}: {text}')

    def test_path_needs_read_access_on_every_step(self):
        """Jalur bertitik tidak boleh menembus model yang tidak boleh dibaca pengguna."""
        if 'account.move' not in self.env:
            self.skipTest('Akuntansi tidak terpasang')
        text, err = self._search(self.plain, 'res.partner', [['invoice_ids.amount_total', '>', 0]])
        self.assertTrue(err, text)

    def test_secret_like_names_hidden_everywhere(self):
        env = self.env(user=self.env.ref('base.user_admin'))
        for model in ('sale.order', 'account.move', 'product.document', 'res.partner', 'calendar.event'):
            if model in env:
                leaked = [n for n in _visible_fields(env[model]) if 'token' in n or 'password' in n or 'secret' in n]
                self.assertEqual(leaked, [], model)

    # ---- modal & margin
    def _cost_user(self):
        group = self.env.ref('clickerp_pi_core.group_pi_cost', raise_if_not_found=False) or self.env.ref('base.group_system')
        self.plain.write({'group_ids': [(4, group.id)]})

    def test_cost_hidden_without_cost_right(self):
        if 'product.template' not in self.env:
            self.skipTest('Produk tidak terpasang')
        env = self.env(user=self.plain)
        self.assertFalse(can_see_cost(env))
        self.assertNotIn('standard_price', _visible_fields(env['product.template']))
        for args in ({'domain': [['standard_price', '>', 1]]}, {'domain': [['product_variant_ids.standard_price', '>', 1]]},
                     {'fields': ['standard_price']}, {'order': 'standard_price desc'}):
            text, err = self._run(self.plain, 'search_records', {'model': 'product.template', **args})
            self.assertTrue(err, f'{args}: {text}')
        self._cost_user()
        text, err = self._search(self.plain, 'product.template', [['standard_price', '>=', 0]])
        self.assertFalse(err, text)

    def test_margin_and_supplier_price_hidden(self):
        env = self.env(user=self.plain)
        for model, names in {'sale.order': {'margin', 'margin_percent'}, 'sale.order.line': {'margin', 'purchase_price'},
                             'product.supplierinfo': {'price', 'price_discounted'}}.items():
            if model in env:
                self.assertFalse(names & set(_visible_fields(env[model])), model)

    def test_related_alias_of_cost_is_hidden(self):
        """Kolom turunan (mis. dibuat lewat Studio) yang menunjuk ke modal ikut disembunyikan walau namanya lain."""
        if 'product.template' not in self.env:
            self.skipTest('Produk tidak terpasang')
        model = self.env['ir.model']._get('product.product')
        self.env['ir.model.fields'].create({'name': 'x_angka_lain', 'model_id': model.id, 'ttype': 'float', 'field_description': 'Angka',
                                            'related': 'product_tmpl_id.standard_price', 'store': False, 'readonly': True})
        self.assertNotIn('x_angka_lain', _visible_fields(self.env(user=self.plain)['product.product']))

    def test_context_can_only_narrow_cost(self):
        if 'product.template' not in self.env:
            self.skipTest('Produk tidak terpasang')
        env = self.env(user=self.plain)
        self.assertFalse(can_see_cost(env(context={'clickerp_ai_hide_cost': False})))
        self._cost_user()
        self.assertTrue(can_see_cost(self.env(user=self.plain)))
        self.assertFalse(can_see_cost(self.env(user=self.plain, context={'clickerp_ai_hide_cost': True})))

    # ---- pintu luar
    def test_external_door_never_opens_hr_or_pay(self):
        admin_env = self.env(user=self.env.ref('base.user_admin'), context={'clickerp_ai_external': True})
        for model in ('hr.employee', 'hr.version', 'hr.payslip', 'hr.payslip.line'):
            if model in admin_env:
                with self.assertRaises(ToolError, msg=model):
                    _get_model(admin_env, model)
        if 'res.partner.bank' in admin_env:
            self.assertFalse([n for n in _visible_fields(admin_env['res.partner.bank']) if 'salary' in n])

    # ---- percakapan luar
    def test_external_conversation_never_takes_over_the_chat(self):
        env = self.env(user=self.plain)
        mine = env['clickerp.ai.conversation'].create({'name': 'Obrolan saya'})
        env['clickerp.ai.conversation'].sudo().create({'name': 'Dari luar', 'user_id': self.plain.id, 'external': True})
        self.assertEqual(env['clickerp.ai.conversation'].get_or_create()['id'], mine.id)

    def test_derived_costs_are_hidden(self):
        """Kolom turunan inti yang dihitung dari harga pemasok atau biaya proyek."""
        for model, name in (('product.product', 'suggest_estimated_price'), ('project.project', 'analytic_account_balance')):
            if model in self.env and name in self.env[model]._fields:
                self.assertTrue(ai_tools._is_cost_field(self.env[model], name), f'{model}.{name}')

    def test_domain_shape(self):
        Partner = self.env['res.partner']
        self.assertEqual(_clean_domain(None, Partner), [])
        self.assertEqual(_clean_domain(['|', ['name', '=', 'a'], ['name', '=', 'b']], Partner), ['|', ('name', '=', 'a'), ('name', '=', 'b')])
        for bad in ('x', [['name', 'any', [['password', '=', 'x']]]], [['name', '=']], [[1, '=', 1]]):
            with self.assertRaises(ToolError):
                _clean_domain(bad, Partner)
        self.assertTrue(json.dumps(_clean_domain([['name', '=', 'a']], Partner)))

    def test_nested_rows_are_checked(self):
        """Baris bersarang tidak boleh menjadi jalan memutar ke akun pengguna atau kolom modal."""
        admin = self.env(user=self.env.ref('base.user_admin'))
        Partner = admin['res.partner']
        for values in ({'user_ids': [[0, 0, {'login': 'x', 'password': 'y'}]]}, {'user_ids': [[1, 2, {'login': 'x'}]]}, {'user_ids': [[4, 2]]}, {'child_ids': [[0, 0, {'password': 'x'}]]},
                       {'child_ids': [[0, 0]]}, {'child_ids': [[9, 0, 0]]}, {'child_ids': 'x'}, {'child_ids': [[0, 0, {'user_ids': [[0, 0, {'login': 'x'}]]}]]}):
            with self.assertRaises(ToolError, msg=str(values)):
                ai_tools._check_values(Partner, values)
        ai_tools._check_values(Partner, {'child_ids': [[0, 0, {'name': 'Kontak Baru'}]], 'category_id': [[6, 0, [1]]]})
        ai_tools._check_values(Partner, {'category_id': [1]})

    def test_nested_rows_are_readable(self):
        html = str(self.env['clickerp.ai.action']._value_html([[0, 0, {'name': '<b>x</b>'}], [2, 7]]))
        self.assertIn('Baris baru', html)
        self.assertIn('Hapus baris', html)
        self.assertNotIn('<b>x</b>', html)
