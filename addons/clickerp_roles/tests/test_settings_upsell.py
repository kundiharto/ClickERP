from lxml import etree

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.settings import REPLACEMENTS


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSettingsUpsell(TransactionCase):

    def _arch(self):
        view = self.env.ref('base.res_config_settings_view_form')
        return etree.fromstring(self.env['res.config.settings'].get_views([(view.id, 'form')])['views']['form']['arch'])

    def _hidden(self, node):
        return any(n.get('invisible') in ('1', 'True') for n in [node, *node.iterancestors()])

    def test_01_no_upgrade_option_is_visible(self):
        fields = self._arch().xpath('//field[@widget="upgrade_boolean"]')
        self.assertTrue(fields, 'opsinya tetap ada di layar (tersembunyi) agar syarat tampil lain tidak rusak')
        self.assertEqual([f.get('name') for f in fields if not self._hidden(f)], [])

    def test_02_replacements_open_our_features(self):
        arch = self._arch()
        for name, (_title, _text, action) in REPLACEMENTS.items():
            if not arch.xpath(f'//field[@name="{name}"]'):
                continue
            self.assertTrue(self.env.ref(action, raise_if_not_found=False), action)
            nodes = arch.xpath(f'//setting[@id="clickerp_{name}"]')
            self.assertTrue(nodes, name)
            self.assertTrue(all(not self._hidden(n) and n.xpath('.//button') for n in nodes), name)

    def test_03_ordinary_options_stay(self):
        arch = self._arch()
        for name in ('group_multi_currency', 'group_discount_per_so_line', 'group_mrp_byproducts'):
            for field in arch.xpath(f'//field[@name="{name}"]'):
                if field.get('invisible') != '1':
                    self.assertFalse(self._hidden(field), name)

    def test_05_no_menu_opens_an_empty_tab(self):
        hidden = {a.get('name') for a in self._arch().xpath('//app[@notApp="1"]') if a.xpath('.//field[@widget="upgrade_boolean"]')
                  and not any(not self._hidden(s) for s in a.iter('setting'))}
        actions = self.env['ir.actions.act_window'].search([('res_model', '=', 'res.config.settings')])
        targets = {f'ir.actions.act_window,{a.id}': a for a in actions if any(f"'{name}'" in (a.context or '') for name in hidden)}
        menus = self.env['ir.ui.menu'].search([]).filtered(lambda m: m.action and f'{m.action._name},{m.action.id}' in targets)
        menus = menus.filtered(lambda m: m.id not in self.env['ir.ui.menu']._load_menus_blacklist())
        self.assertFalse(menus.mapped('complete_name'))

    def test_04_settings_still_save(self):
        self.env['res.config.settings'].create({}).execute()
