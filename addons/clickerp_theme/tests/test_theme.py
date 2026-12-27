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
        for bundle, background, chart in (('web.assets_web', '#f7f8fc', '#6a4fd0'), ('web.assets_web_dark', '#13151f', '#8f78ee')):
            css = self.env['ir.qweb']._get_asset_bundle(bundle, css=True, js=False).css().raw.decode()
            self.assertNotIn('css_error_message', css, bundle)
            found = re.findall(r'([^{}]*)\{[^{}]*--ck-bg:\s*(#[0-9a-f]+)', css)
            plain = [value for selector, value in found if 'login' not in selector]
            self.assertTrue(plain, bundle)
            self.assertEqual(plain[-1], background, f'token terakhir yang berlaku di {bundle}')
            self.assertFalse([1 for selector, _value in found if 'ck-neu-on' in selector], 'Ringkasan memakai latar yang sama dengan layar lain')
            self.assertEqual(re.findall(r'ck-neu-on[^{}]*\{[^{}]*--ck-chart-1:\s*(#[0-9a-f]+)', css)[-1], chart, bundle)

    def test_03_light_and_dark_define_the_same_colors(self):
        names = {}
        for name in ('tokens', 'tokens_dark_values', 'tokens_neu', 'tokens_neu_dark'):
            with file_open(f'clickerp_theme/static/src/scss/{name}.scss') as f:
                names[name] = set(re.findall(r'(--ck-[a-z0-9-]+):', f.read()))
        colors = {n for n in names['tokens'] if not re.search(r'radius|space|ease', n)}
        self.assertEqual(colors - names['tokens_dark_values'], set(), 'token warna tanpa pasangan gelap')
        self.assertEqual(names['tokens_neu'] - names['tokens_neu_dark'], set(), 'token grafik tanpa pasangan gelap')

    def test_04_login_pages_follow_the_theme(self):
        for url in ('/web/login', '/web/reset_password'):
            page = self.url_open(url)
            if page.status_code == 404:
                continue
            self.assertIn('ck-login', page.text, url)
            self.assertIn('ck-login-brand', page.text, url)
            self.assertNotIn('ck-login-dark', page.text, url)
            dark = self.opener.get(self.base_url() + url, cookies={'color_scheme': 'dark'}).text
            self.assertIn('ck-login-dark', dark, url)
        css = self.env['ir.qweb']._get_asset_bundle('web.assets_frontend', css=True, js=False).css().raw.decode()
        self.assertNotIn('css_error_message', css)
        self.assertRegex(css, r'\.ck-login-dark[^{]*\{[^}]*--ck-bg:\s*#13151f')

    def test_05_client_actions_can_always_scroll(self):
        """Tanpa aturan ini isi layar khusus yang lebih panjang dari jendela terpotong dan tidak bisa dibaca (mis. Neraca)."""
        for bundle in ('web.assets_web', 'web.assets_web_dark'):
            css = self.env['ir.qweb']._get_asset_bundle(bundle, css=True, js=False).css().raw.decode()
            self.assertRegex(css, r'\.o_action_manager\s*>\s*\.o_action:not\(\.o_view_controller\)\s*\{[^}]*overflow:\s*auto', bundle)

    def test_06_copy_buttons_have_a_fallback_without_https(self):
        """Lewat http://192.168.x.x browser tidak menyediakan clipboard; tombol salin harus tetap punya jalan lain."""
        for bundle in ('web.assets_web', 'web.assets_web_dark'):
            js = self.env['ir.qweb']._get_asset_bundle(bundle, css=False, js=True).js().raw.decode()
            self.assertIn('execCommand("copy")', js, bundle)
