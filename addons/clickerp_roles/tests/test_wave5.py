import os

from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestUx(TransactionCase):

    def test_01_every_module_has_its_own_icon(self):
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        seen = {}
        for module in sorted(os.listdir(base)):
            path = os.path.join(base, module, 'static', 'description', 'icon.png')
            if module.startswith('clickerp_') and os.path.exists(path):
                seen.setdefault(open(path, 'rb').read(), []).append(module)
        duplicates = [mods for mods in seen.values() if len(mods) > 1]
        self.assertEqual(duplicates, [], 'ikon kembar: %s' % duplicates)
        self.assertGreaterEqual(sum(len(m) for m in seen.values()), 30)

    def test_02_clickerp_root_menus_have_unique_sequences(self):
        menus = self.env['ir.ui.menu'].sudo().search([('parent_id', '=', False), ('web_icon', 'like', 'clickerp_')])
        sequences = menus.mapped('sequence')
        self.assertTrue(menus)
        self.assertEqual(len(sequences), len(set(sequences)), {m.name: m.sequence for m in menus})

    def test_03_unified_settings_menu(self):
        root = self.env.ref('clickerp_roles.menu_clickerp_settings')
        children = self.env['ir.ui.menu'].sudo().search([('parent_id', '=', root.id)])
        self.assertGreaterEqual(len(children), 6)
        for child in children:
            self.assertTrue(child.action, child.name)

    def test_04_no_orm_warnings_for_new_modules(self):
        """Peringatan ORM yang sebelumnya muncul (audit C-06) tidak boleh kembali."""
        task = self.env['project.task']
        self.assertFalse(task._fields['fsm_hours'].compute == task._fields['fsm_timer_running'].compute)
        labels = {}
        for model in ('clickerp.approval.request', 'clickerp.helpdesk.team'):
            for name, field in self.env[model]._fields.items():
                if field.string and name not in ('id', 'create_uid', 'create_date', 'write_uid', 'write_date', 'display_name'):
                    labels.setdefault((model, field.string), []).append(name)
        duplicates = {k: v for k, v in labels.items() if len(v) > 1}
        self.assertEqual(duplicates, {})


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPortalHome(HttpCase):

    def test_portal_home_shows_clickerp_cards(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Portal Beranda', 'login': 'portal_home', 'password': 'portal_home_pw', 'email': 'ph@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        self.assertTrue(user)
        self.authenticate('portal_home', 'portal_home_pw')
        page = self.url_open('/my')
        self.assertEqual(page.status_code, 200)
        self.assertIn('/my/tickets', page.text)
        self.assertIn('/my/documents', page.text)


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestAiNativeIntegration(TransactionCase):

    def test_admin_role_gets_agent_manager_and_accountant_gets_analyst(self):
        admin_role = self.env.ref('clickerp_roles.role_admin')
        self.assertIn(self.env.ref('clickerp_ai_native.group_agent_manager'), admin_role.all_implied_ids)
        self.assertIn(self.env.ref('clickerp_ai_native.group_analyst'), self.env.ref('clickerp_roles.role_accountant').all_implied_ids)
        self.assertNotIn(self.env.ref('clickerp_ai_native.group_agent_manager'), self.env.ref('clickerp_roles.role_accountant').all_implied_ids)
