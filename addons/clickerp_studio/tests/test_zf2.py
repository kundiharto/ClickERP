from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_studio', 'zf2')
class TestStudioWithoutAi(TransactionCase):
    """Laporan dan otomasi bisa dibuat pengguna biasa lewat formulir (ZF-033)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = [cls.env.ref('base.group_user').id, cls.env.ref('base.group_partner_manager').id]
        cls.plain = cls.env['res.users'].create({'name': 'Polos ZF', 'login': 'polos_zf2', 'group_ids': [(6, 0, groups)]})
        cls.Report = cls.env['clickerp.studio.report.wizard'].with_user(cls.plain)
        cls.Auto = cls.env['clickerp.studio.automation.wizard'].with_user(cls.plain)

    def test_report_form_as_ordinary_user(self):
        with Form(self.Report) as f:
            f.name = 'Kontak per Negara'
            f.model_name = 'res.partner'
            f.group_field = 'country_id'
            f.domain = "[('is_company', '=', True)]"
        act = f.record.action_create()
        report = self.env['clickerp.studio.report'].with_user(self.plain).browse(act['context']['report_id'])
        self.assertEqual((report.definition['groupby'], report.definition['chart']), (['country_id'], 'bar'))
        self.assertEqual(report.run()['kind'], 'grouped')

    def test_only_models_the_user_can_open_are_offered(self):
        offered = dict(self.Report._selection_model())
        self.assertIn('res.partner', offered)
        self.assertNotIn('ir.model', offered)
        self.assertTrue(all(self.env[m].with_user(self.plain).has_access('read') for m in offered))

    def test_date_group_uses_granularity(self):
        wiz = self.Report.create({'name': 'Kontak per Bulan', 'model_name': 'res.partner', 'group_field': 'create_date', 'granularity': 'quarter'})
        self.assertTrue(wiz.group_is_date)
        self.assertEqual(wiz._definition()['groupby'], ['create_date:quarter'])

    def test_wrong_column_type_is_explained(self):
        wiz = self.Report.create({'name': 'x', 'model_name': 'res.partner', 'measure_field': 'name'})
        with self.assertRaisesRegex(UserError, 'angka'):
            wiz.action_create()

    def test_automation_wizard_previews_then_creates(self):
        self.env['res.partner'].create({'name': 'Zfstudio Satu'})
        wiz = self.Auto.create({'name': 'Kabari', 'model_name': 'res.partner', 'domain': "[('name', '=', 'Zfstudio Satu')]",
                                'action_type': 'notify', 'text': 'Kontak: {display_name}'})
        self.assertIn('1 rekaman', wiz.preview)
        auto = self.env['clickerp.studio.automation'].browse(wiz.action_create()['res_id'])
        self.assertEqual((auto.user_id, auto.state), (self.plain, 'active'))
        self.assertEqual(auto.definition['actions'][0]['message'], 'Kontak: {display_name}')

    def test_missing_text_is_explained(self):
        wiz = self.Auto.create({'name': 'x', 'model_name': 'res.partner', 'action_type': 'notify'})
        with self.assertRaises(UserError):
            wiz.action_create()
