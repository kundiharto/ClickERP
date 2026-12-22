from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_studio', 'zf3')
class TestCustomFieldForm(TransactionCase):
    """Administrator menambah kolom kustom lewat formulir, tanpa AI (ZF-033)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users']
        base = [cls.env.ref('base.group_user').id, cls.env.ref('base.group_partner_manager').id]
        cls.plain = Users.create({'name': 'Polos ZF3', 'login': 'polos_zf3', 'group_ids': [(6, 0, base)]})
        cls.admin = Users.create({'name': 'Admin ZF3', 'login': 'admin_zf3', 'group_ids': [(6, 0, base + [cls.env.ref('base.group_system').id])]})
        cls.Wizard = cls.env['clickerp.studio.field.wizard'].with_user(cls.admin)

    def _arch(self):
        return self.env['res.partner'].get_view(self.env.ref('base.view_partner_form').id, 'form')['arch']

    def test_field_is_created_and_shown(self):
        with Form(self.Wizard) as f:
            f.model_name = 'res.partner'
            f.name = 'Kode Zona ZF'
        res = f.record.action_create()
        self.assertEqual((res['res_model'], res['res_id']), (f.record._name, f.record.id))
        self.assertIn('Kode Zona ZF', f.record.done_note)
        self.assertIn('x_studio_kode_zona_zf', self.env['res.partner']._fields)
        self.assertIn('x_studio_kode_zona_zf', self._arch())

    def test_options_one_per_line_and_separate_tab(self):
        self.Wizard.create({'model_name': 'res.partner', 'name': 'Kelas ZF', 'field_type': 'selection', 'options': 'Emas\n\n Perak \n', 'place': 'tab'}).action_create()
        self.Wizard.create({'model_name': 'res.partner', 'name': 'Zona ZF', 'field_type': 'char'}).action_create()
        field = self.env['res.partner']._fields['x_studio_kelas_zf']
        self.assertEqual([label for _v, label in field.selection], ['Emas', 'Perak'])
        from lxml import etree  # noqa: PLC0415
        tree = etree.fromstring(self._arch())
        self.assertTrue(tree.xpath("//page[@name='clickerp_studio_extra']//field[@name='x_studio_kelas_zf']"))
        self.assertTrue(tree.xpath("//field[@name='x_studio_zona_zf'][not(ancestor::page[@name='clickerp_studio_extra'])]"))

    def test_mistakes_are_explained(self):
        with self.assertRaisesRegex(UserError, 'opsi'):
            self.Wizard.create({'model_name': 'res.partner', 'name': 'Satu ZF', 'field_type': 'selection', 'options': 'Hanya satu'}).action_create()

    def test_only_administrators(self):
        with self.assertRaises(AccessError):
            self.env['clickerp.studio.field.wizard'].with_user(self.plain).create({'model_name': 'res.partner', 'name': 'x'})
        self.assertFalse(any(m.startswith('clickerp.') for m, _l in self.Wizard._selection_model()))
