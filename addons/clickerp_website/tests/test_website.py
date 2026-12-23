from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestWebsiteBranding(HttpCase):

    def test_01_login_pages_use_clickerp_layout(self):
        for url in ('/web/login', '/web/reset_password', '/web/signup'):
            page = self.url_open(url)
            if page.status_code == 404:
                continue
            self.assertIn('ck-login-brand', page.text, url)
            self.assertNotIn('oe_website_login_container', page.text, url)
            self.assertNotIn('id="footer"', page.text, url)
            self.assertNotIn('odoo.com', page.text, url)

    def test_02_password_page_keeps_website_layout(self):
        page = self.env['website.page'].create({
            'name': 'Terkunci', 'type': 'qweb', 'key': 'clickerp_website.uji_terkunci', 'url': '/uji-terkunci',
            'is_published': True, 'website_id': self.env.ref('base.default_website').id,
            'arch': '<t t-name="uji"><t t-call="website.layout"><div id="wrap">Isi rahasia</div></t></t>',
        })
        page.view_id.write({'visibility': 'password', 'visibility_password_display': 'rahasia'})
        res = self.url_open('/uji-terkunci')
        self.assertEqual(res.status_code, 403)
        self.assertIn('visibility_password', res.text)
        self.assertIn('id="footer"', res.text)
        self.assertNotIn('ck-login', res.text)
        self.assertNotIn('Isi rahasia', res.text)

    def test_03_website_footer_has_no_vendor_link(self):
        res = self.url_open('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('o_brand_promotion', res.text)
        self.assertNotIn('odoo.com', res.text)
