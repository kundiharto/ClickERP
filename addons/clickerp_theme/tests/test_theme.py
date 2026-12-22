import re

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import file_open


@tagged('post_install', '-at_install')
class TestTheme(HttpCase):

    def test_01_dark_bundle_only_when_chosen(self):
        new_test_user(self.env, 'tema_uji', groups='base.group_user', password='tema_uji_pw')
        self.authenticate('tema_uji', 'tema_uji_pw')
        self.assertNotIn('assets_web_dark', self.url_open('/odoo').text)
        page = self.opener.get(self.base_url() + '/odoo', cookies={'color_scheme': 'dark'})
        self.assertIn('assets_web_dark', page.text)

    def test_02_both_bundles_compile_with_their_own_tokens(self):
        for bundle, background in (('web.assets_web', '#f7f8fc'), ('web.assets_web_dark', '#13151f')):
            css = self.env['ir.qweb']._get_asset_bundle(bundle, css=True, js=False).css().raw.decode()
            self.assertNotIn('css_error_message', css, bundle)
            values = re.findall(r'--ck-bg:\s*(#[0-9a-f]+)', css)
            self.assertTrue(values, bundle)
            self.assertEqual(values[-1], background, f'token terakhir yang berlaku di {bundle}')

    def test_03_light_and_dark_define_the_same_colors(self):
        names = {}
        for name in ('tokens', 'tokens_dark'):
            with file_open(f'clickerp_theme/static/src/scss/{name}.scss') as f:
                names[name] = set(re.findall(r'(--ck-[a-z0-9-]+):', f.read()))
        colors = {n for n in names['tokens'] if not re.search(r'radius|space|ease', n)}
        self.assertEqual(colors - names['tokens_dark'], set(), 'token warna tanpa pasangan gelap')
