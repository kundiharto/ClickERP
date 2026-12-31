"""Uji asap tampilan tanpa browser (gelombang 6): semua view ClickERP dapat dikompilasi, semua aksi klien terdaftar di JS.
Catatan: ini BUKAN pengganti uji browser (tour); lingkungan CI belum punya browser tanpa kepala."""
import os
import re

from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestViewSmoke(TransactionCase):

    def test_01_every_clickerp_view_compiles(self):
        xmlids = self.env['ir.model.data'].sudo().search([('model', '=', 'ir.ui.view'), ('module', 'like', 'clickerp_%')])
        views = self.env['ir.ui.view'].sudo().browse(xmlids.mapped('res_id')).exists()
        self.assertGreater(len(views), 150)
        problems = []
        for view in views:
            if not view.model or view.model not in self.env or view.type == 'qweb':
                continue
            try:
                self.env[view.model].get_view(view.id, view.type)
            except Exception as exc:  # noqa: BLE001
                problems.append('%s (%s): %s' % (view.name, view.key or view.id, str(exc)[:120]))
        self.assertEqual(problems, [])

    def test_01b_every_field_can_be_described(self):
        """Layar meminta keterangan semua isian modelnya. Satu isian yang rusak membuat daftar dan formulirnya tidak terbuka sama sekali."""
        problems = []
        for model in self.env.registry.models:
            if self.env[model]._abstract:       # kerangka tidak punya layar
                continue
            try:
                self.env[model].sudo().fields_get()
            except Exception as exc:  # noqa: BLE001
                problems.append('%s: %s' % (model, str(exc)[:120]))
        self.assertEqual(problems, [])

    def test_02_every_client_action_is_registered_in_js(self):
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        js = ''
        for module in os.listdir(base):
            if module.startswith('clickerp_'):
                for root, _dirs, files in os.walk(os.path.join(base, module, 'static', 'src')):
                    for f in files:
                        if f.endswith('.js'):
                            js += open(os.path.join(root, f)).read()
        actions = self.env['ir.actions.client'].sudo().search([('tag', 'like', 'clickerp_')])
        self.assertTrue(actions)
        missing = [a.tag for a in actions if not re.search(r'["\']%s["\']' % re.escape(a.tag), js)]
        self.assertEqual(missing, [])


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestBundles(HttpCase):

    def _bundle(self, name):
        nodes = self.env['ir.qweb']._get_asset_nodes(name, js=True, css=False)
        urls = [attrs.get('src') for _tag, attrs in nodes if attrs.get('src')]
        self.assertTrue(urls, name)
        return ''.join(self.url_open(u).text for u in urls)

    def test_backend_bundle_has_all_client_actions(self):
        content = self._bundle('web.assets_backend')
        for tag in ('clickerp_planning_grid', 'clickerp_shopfloor', 'clickerp_marketing_workflow', 'clickerp_mps', 'clickerp_mrp_panel'):
            self.assertIn(tag, content, tag)

    def test_spreadsheet_bundle_has_editor(self):
        content = self._bundle('spreadsheet.o_spreadsheet')
        self.assertIn('clickerp_spreadsheet_editor', content)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestXmlConventions(TransactionCase):

    def test_arch_field_is_followed_by_whitespace(self):
        """Odoo 20 gagal membaca arch dari berkas bila `<field name="arch" type="xml">` langsung diikuti tag (TypeError NoneType + str)."""
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        offenders = []
        for module in os.listdir(base):
            if not module.startswith('clickerp_'):
                continue
            for root, _dirs, files in os.walk(os.path.join(base, module)):
                for f in files:
                    if f.endswith('.xml') and re.search(r'<field name="arch" type="xml">(?=<)', open(os.path.join(root, f)).read()):
                        offenders.append(os.path.join(module, f))
        self.assertEqual(offenders, [])
