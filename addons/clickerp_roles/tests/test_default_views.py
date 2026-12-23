"""Layar khusus ClickERP tidak boleh menggantikan layar bawaan.

Aksi yang tidak menyebut `view_id` membuka tampilan utama dengan urutan (priority, name, id) terkecil. Tampilan khusus tanpa `priority`
menang hanya karena namanya lebih awal menurut abjad: dulu Pengaturan Umum membuka Pengaturan AI. Tampilan khusus wajib memakai priority 99
dan dipanggil lewat aksinya sendiri."""
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestDefaultViews(TransactionCase):

    def test_01_custom_views_never_replace_standard_ones(self):
        views = self.env['ir.ui.view'].search([('mode', '=', 'primary'), ('model', '!=', False), ('type', '!=', 'qweb')], order='priority, name, id')
        xmlids = views.get_external_id()
        groups = {}
        for view in views:
            if xmlids[view.id]:
                groups.setdefault((view.model, view.type), []).append(xmlids[view.id])
        wrong = [f'{model} ({kind}): {names[0]}' for (model, kind), names in groups.items()
                 if names[0].startswith('clickerp_') and any(not n.startswith('clickerp_') for n in names)]
        self.assertFalse(wrong, 'Beri priority 99 pada tampilan khusus ini:\n' + '\n'.join(wrong))

    def test_02_general_settings_open_the_full_page(self):
        action = self.env.ref('base_setup.action_general_configuration')
        Settings = self.env[action.res_model]
        views = Settings.get_views([(action.view_id.id, 'form')])
        arch = views['views']['form']['arch']
        for app in ('general_settings', 'account', 'stock', 'website'):
            self.assertIn(f'name="{app}"', arch)

    def test_03_special_settings_keep_their_own_menu(self):
        for action, view in (('clickerp_ai.action_ai_settings', 'clickerp_ai.view_ai_settings'),
                             ('clickerp_smartfill.action_smartfill_settings', 'clickerp_smartfill.view_smartfill_settings'),
                             ('clickerp_address.action_address_settings', 'clickerp_address.view_address_settings')):
            self.assertEqual(self.env.ref(action).view_id, self.env.ref(view), action)
