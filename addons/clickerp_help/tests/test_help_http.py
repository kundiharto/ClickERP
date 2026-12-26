import json
from urllib.parse import urljoin, urlsplit

from odoo.tests import HttpCase, new_test_user, tagged

from .common import use_sample_content


@tagged('post_install', '-at_install')
class TestHelpHttp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        use_sample_content(cls)
        for login, groups in (('help_web_staff', 'base.group_user'), ('help_web_manager', 'base.group_user,clickerp_help.group_help_manager'), ('help_web_portal', 'base.group_portal')):
            new_test_user(cls.env, login, groups=groups, password=login)

    def fetch(self, url, **kw):
        return self.url_open(url, allow_redirects=False, **kw)

    def test_pages_redirect_inside_the_app_only(self):
        self.assertIn('/web/login', self.fetch('/help').headers['Location'])
        self.assertIn('/web/login', self.fetch('/clickerp_help/catalog').headers['Location'])
        self.authenticate('help_web_staff', 'help_web_staff')
        self.assertTrue(self.fetch('/help').headers['Location'].endswith('/odoo/help'))
        self.assertTrue(self.fetch('/help/SLB-L1-01').headers['Location'].endswith('/odoo/help?kasus=SLB-L1-01'))
        self.assertTrue(self.fetch('/help/SLB-L2-01').headers['Location'].endswith('/odoo/help?kasus=SLB-L2-01'), 'kasus yang belum ditulis tetap punya halaman')
        self.assertEqual(self.fetch('/help/SLB-L3-01').status_code, 403)
        for path in ('SLB-L4-99', 'a..b', '..%5c..%5cetc', '%2f%2fevil.example', 'https:%2f%2fevil.example', 'SLB-L1-01%0d%0aX-Y:1'):
            with self.subTest(path=path):
                response = self.fetch(f'/help/{path}')
                target = urljoin(self.base_url(), response.headers.get('Location', ''))
                self.assertEqual(urlsplit(target).netloc, urlsplit(self.base_url()).netloc, 'pengalihan tidak pernah keluar dari ClickERP')
                self.assertNotIn('X-Y', response.headers)
                self.assertIn(response.status_code, (301, 303, 308, 400, 404))
                self.assertNotIn('kasus=', response.headers.get('Location', ''))

    def test_status_codes_and_payload(self):
        self.authenticate('help_web_staff', 'help_web_staff')
        for path, status in (('catalog', 200), ('case/SLB-L1-01', 200), ('case/SLB-L3-01', 403), ('case/SLB-L4-99', 404), ('case/abc', 400), ('friction', 403),
                             ('onboarding?role=karangan', 400), ('onboarding', 200), ('route?route=/odoo/help', 200), ('route?action_id=99999999999999999999', 200), ('route?action_id=-1', 200)):
            with self.subTest(path=path):
                response = self.fetch(f'/clickerp_help/{path}')
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
                self.assertNotIn('RAHASIA', response.text)
        self.authenticate('help_web_manager', 'help_web_manager')
        response = self.fetch('/clickerp_help/friction')
        self.assertEqual(response.status_code, 200)
        self.assertIn('FRIC-UJI-01', response.text)

    def test_portal_is_refused(self):
        self.authenticate('help_web_portal', 'help_web_portal')
        for path in ('catalog', 'case/SLB-L1-01', 'route', 'onboarding', 'friction'):
            with self.subTest(path=path):
                self.assertEqual(self.fetch(f'/clickerp_help/{path}').status_code, 403)

    def test_feedback_needs_token_and_is_rate_limited(self):
        self.authenticate('help_web_staff', 'help_web_staff')
        url, data = '/clickerp_help/feedback', {'tutorial_id': 'SLB-L1-01', 'note': 'Nomor PO harus diketik dua kali.'}
        self.assertEqual(self.fetch(url, data=data).status_code, 400, 'tanpa token CSRF')
        self.assertEqual(self.fetch(url).status_code, 405)
        token = self.csrf_token()
        for number in range(5):
            self.assertEqual(self.fetch(url, data={**data, 'note': f'{data["note"]} {number}', 'csrf_token': token}).status_code, 200)
        response = self.fetch(url, data={**data, 'note': f'{data["note"]} lagi', 'csrf_token': token})
        self.assertEqual(response.status_code, 429)
        self.assertIn('Coba lagi', json.loads(response.text)['message'])
        self.assertEqual(self.fetch(url, data={**data, 'tutorial_id': 'SLB-L3-01', 'csrf_token': token}).status_code, 403)
