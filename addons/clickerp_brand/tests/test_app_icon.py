import base64
import io
import re

from lxml import html
from PIL import Image

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import file_open

CORE_PURPLE = re.compile('#714B67|#71639e', re.I)


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestAppIcon(HttpCase):
    """ClickERP yang dipasang di ponsel memakai ikon dan warna sendiri, tidak bergantung pada berkas yang ditimpa saat image dibangun."""

    def icon(self, src):
        self.assertTrue(src.startswith('/clickerp_brand/'), src)
        response = self.url_open(src)
        response.raise_for_status()
        return Image.open(io.BytesIO(response.content))

    def test_manifest(self):
        manifest = self.url_open('/web/manifest.webmanifest').json()
        self.assertEqual({icon['sizes'] for icon in manifest['icons']}, {'192x192', '512x512'})
        for icon in manifest['icons']:
            self.assertEqual('%sx%s' % self.icon(icon['src']).size, icon['sizes'])
        self.assertFalse(CORE_PURPLE.search(manifest['theme_color'] + manifest['background_color']))

    def test_single_app_manifest(self):
        manifest = self.url_open('/web/manifest.scoped_app_manifest?app_id=tidak_ada&path=uji&app_name=Uji').json()
        self.icon(manifest['icons'][0]['src'])
        self.assertEqual((manifest['name'], manifest['scope']), ('Uji', 'uji'))
        self.assertFalse(CORE_PURPLE.search(manifest['theme_color'] + manifest['background_color']))

    def test_offline_page(self):
        page = self.url_open('/odoo/offline').text
        with file_open('clickerp_brand/static/img/ikon-192x192.png', 'rb') as handle:
            self.assertIn(base64.b64encode(handle.read()).decode(), page)
        self.assertEqual(re.findall(r'\.card button \{[^}]*?background-color: (#\w+)', page)[-1], '#6552c8', 'aturan terakhir yang berlaku')
        for lang in ('id_ID', 'en_US'):
            self.env['res.lang']._activate_lang(lang)
        for lang, text in (('id-ID', 'ClickERP akan dimuat'), ('en-US', 'ClickERP will load')):
            card = html.fromstring(self.url_open('/odoo/offline', headers={'Accept-Language': lang}).text).find_class('card')[0].text_content()
            self.assertIn(text, card)
            self.assertNotIn('Odoo', card)

    def test_ios_icon(self):
        new_test_user(self.env, 'ikon_ponsel', password='ikon_ponsel')
        self.authenticate('ikon_ponsel', 'ikon_ponsel')
        page = html.fromstring(self.url_open('/odoo').text)
        icon = self.icon(page.xpath("//link[@rel='apple-touch-icon']/@href")[0])
        self.assertEqual(icon.size, (180, 180))
        self.assertEqual(icon.mode, 'RGB', 'iOS mewarnai bagian tembus pandang menjadi hitam')
        self.assertFalse(CORE_PURPLE.search(page.xpath("//meta[@name='theme-color']/@content")[0]))
