from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_guide.models.guide import GUIDE_PROVIDERS, register_guide


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestGuideRules(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Rule = cls.env['clickerp.guide.rule']
        cls.model = cls.env['ir.model']._get('res.partner')
        cls.service = cls.env['clickerp.guide.service']

    def _rule(self, code, **kw):
        vals = {'code': code, 'model_id': self.model.id, 'title': 'Judul ' + code, 'domain': '[]'}
        vals.update(kw)
        return self.Rule.create(vals)

    def test_01_validation_rejects_unknown_fields_and_bad_domains(self):
        with self.assertRaises(ValidationError):
            self._rule('x1', domain="[('tidak_ada', '=', 1)]")
        with self.assertRaises(ValidationError):
            self._rule('x2', domain='bukan domain')
        with self.assertRaises(ValidationError):
            self._rule('x3', highlight_fields='nama_ngawur')
        with self.assertRaises(ValidationError):
            self._rule('x4', field_hints='nama_ngawur|teks')
        self._rule('ok1', domain="[('active', '=', True)]", highlight_fields='name', field_hints='email|Isi email')
        from odoo.tools import mute_logger
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self._rule('ok1')        # kode harus unik

    def test_02_matches_by_domain_and_formats_name(self):
        p = self.env['res.partner'].create({'name': 'Budi', 'is_company': False})
        self._rule('only_person', domain="[('is_company', '=', False)]", title='Halo {name}', steps='Langkah satu\nLangkah dua',
                   highlight_buttons='a,b', highlight_fields='email', field_hints='email|Isi email')
        self._rule('only_company', domain="[('is_company', '=', True)]")
        guides = self.service.for_record('res.partner', p.id)
        codes = [g['code'] for g in guides]
        self.assertIn('only_person', codes)
        self.assertNotIn('only_company', codes)
        g = next(g for g in guides if g['code'] == 'only_person')
        self.assertEqual(g['title'], 'Halo Budi')
        self.assertEqual(g['steps'], ['Langkah satu', 'Langkah dua'])
        self.assertEqual((g['buttons'], g['fields'], g['hints']), (['a', 'b'], ['email'], {'email': 'Isi email'}))

    def test_03_uid_in_domain_and_group_restriction(self):
        p = self.env['res.partner'].create({'name': 'Milik Saya'})
        self._rule('mine', domain="[('create_uid', '=', uid)]")
        group = self.env.ref('base.group_no_one')
        r = self._rule('restricted', group_ids=[(6, 0, [group.id])])
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'U', 'login': 'u_guide', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        seen = [g['code'] for g in self.service.with_user(user).for_record('res.partner', p.id)]
        self.assertNotIn('restricted', seen)
        self.assertNotIn('mine', seen, 'bukan pembuat rekaman')
        r.group_ids = False
        self.assertIn('restricted', [g['code'] for g in self.service.with_user(user).for_record('res.partner', p.id)])

    def test_04_no_access_or_missing_record_returns_nothing(self):
        self._rule('any')
        self.assertEqual(self.service.for_record('res.partner', 0), [])
        self.assertEqual(self.service.for_record('model.tidak.ada', 1), [])
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'P', 'login': 'portal_guide', 'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        priv = self.env['res.users'].search([], limit=1).partner_id  # kontak yang tak bisa dibaca portal
        self.assertEqual(self.service.with_user(user).for_record('ir.cron', self.env['ir.cron'].search([], limit=1).id), [])

    def test_05_ordering_and_limit(self):
        p = self.env['res.partner'].create({'name': 'Banyak'})
        for i, level in enumerate(('info', 'info', 'success', 'action', 'warning')):
            self._rule(f'lv{i}', level=level, sequence=i)
        guides = self.service.for_record('res.partner', p.id)
        self.assertEqual(len(guides), 3)
        self.assertEqual([g['level'] for g in guides], ['warning', 'action', 'success'])

    def test_06_python_providers_and_model_hook(self):
        p = self.env['res.partner'].create({'name': 'Hook'})

        @register_guide('res.partner')
        def provider(rec):
            return [{'title': 'dari penyedia', 'level': 'warning', 'body': rec.name}]
        self.addCleanup(lambda: GUIDE_PROVIDERS['res.partner'].remove(provider))
        guides = self.service.for_record('res.partner', p.id)
        self.assertEqual(guides[0]['title'], 'dari penyedia')
        self.assertEqual(guides[0]['steps'], [])   # nilai bawaan dilengkapi

    def test_07_new_and_screen_scopes(self):
        # panduan bawaan modul lain tidak ikut dihitung
        self.env['clickerp.guide.rule'].search([('model', '=', 'res.partner')]).unlink()
        self._rule('baru', scope='new')
        self._rule('layar', scope='screen', title='Belum ada kontak', body='Klik Baru')
        self.assertEqual([g['code'] for g in self.service.for_new('res.partner')], ['baru'])
        self.assertEqual(self.service.for_screen('res.partner')['title'], 'Belum ada kontak')
        self.assertIsNone(self.service.for_screen('res.users'))


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestEmptyHelp(TransactionCase):

    def test_clickerp_models_get_helpful_empty_state(self):
        text = str(self.env['clickerp.guide.rule'].get_empty_list_help(''))
        self.assertIn('Baru', text)
        self.assertNotIn('Buat dokumen baru', text)
        self.assertNotIn('Create new document', text)

    def test_default_odoo_text_is_replaced_but_custom_text_is_kept(self):
        Rule = self.env['clickerp.guide.rule']
        for default_text in ('Buat dokumen baru', 'Create new document'):     # teks bawaan Odoo, dengan/tanpa terjemahan Indonesia
            default = '<p class="o_view_nocontent_smiling_face">%s</p>' % default_text
            self.assertNotIn(default_text, str(Rule.get_empty_list_help(default)))
        self.assertIn('Teks khusus saya', str(Rule.get_empty_list_help('<p>Teks khusus saya</p>')))

    def test_core_models_untouched_without_screen_rule(self):
        text = str(self.env['res.users'].get_empty_list_help(''))
        self.assertTrue('Buat dokumen baru' in text or 'Create new document' in text)   # teks bawaan Odoo tidak diganti

    def test_screen_rule_feeds_empty_help_even_for_core_models(self):
        self.env['clickerp.guide.rule'].create({
            'code': 'screen_partner_guide', 'model_id': self.env['ir.model']._get('res.partner').id, 'scope': 'screen',
            'title': 'Belum ada kontak', 'body': 'Tambahkan pelanggan pertama.', 'steps': 'Klik Baru\nIsi nama'})
        text = str(self.env['res.partner'].get_empty_list_help(''))
        self.assertIn('Belum ada kontak', text)
        self.assertIn('Isi nama', text)

    def test_actions_report_it_through_read(self):
        action = self.env.ref('clickerp_guide.action_guide_rule')
        action.help = False
        help_text = str(action.read(['help', 'res_model'])[0]['help'])
        self.assertNotIn('Buat dokumen baru', help_text)
        self.assertNotIn('Create new document', help_text)


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestGuideAssets(HttpCase):

    def test_banner_in_backend_bundle(self):
        nodes = self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=True, css=False)
        content = ''.join(self.url_open(a['src']).text for _t, a in nodes if a.get('src'))
        self.assertIn('clickerp_guide.Banner', content)
        self.assertIn('o_clickerp_card', ''.join(self.url_open(a['href']).text for _t, a in
                                                  self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=False, css=True) if a.get('href')))
