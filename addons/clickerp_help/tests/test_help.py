import json
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from lxml.html import fromstring

from odoo import fields
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.clickerp_help.models import service
from odoo.addons.clickerp_help.models.feedback import NOTE_MAX, TooManyRequests

from .common import INTERNAL, use_sample_content

NOTE = 'Nomor PO harus diketik dua kali.'


@tagged('post_install', '-at_install')
class TestHelpService(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        folder = use_sample_content(cls)
        cls.public = Path(tempfile.mkdtemp(prefix='clickerp-help-publik-'))
        cls.addClassCleanup(shutil.rmtree, cls.public)
        shutil.copy(folder / 'tutorials_index.json', cls.public)
        shutil.copytree(folder / 'isi', cls.public / 'isi')
        cls.staff = new_test_user(cls.env, 'help_staff', groups='base.group_user')
        cls.sales = new_test_user(cls.env, 'help_sales', groups='base.group_user,base.group_partner_manager')
        cls.manager = new_test_user(cls.env, 'help_manager', groups='base.group_user,clickerp_help.group_help_manager')
        cls.admin = new_test_user(cls.env, 'help_admin', groups='base.group_user,base.group_system')
        cls.portal = new_test_user(cls.env, 'help_portal', groups='base.group_portal')

    def service(self, user):
        return self.env['clickerp.help.service'].with_user(user)

    def codes(self, user):
        return {t['id'] for t in self.service(user).get_catalog()['tutorials']}

    # ---- siapa melihat apa
    def test_catalog_follows_visibility(self):
        everyone = {'SLB-L1-01', 'SLB-L1-02', 'SLB-L2-01'}
        self.assertEqual(self.codes(self.staff), everyone)
        self.assertEqual(self.codes(self.sales), everyone | {'SLB-L3-01'})
        self.assertEqual(self.codes(self.manager), everyone | {'SLB-L3-01', 'MGT-L4-01'})
        self.assertEqual(self.codes(self.admin), everyone | {'SLB-L3-01', 'MGT-L4-01', 'ITM-L4-01', 'ITM-L4-02'})

    def test_every_method_refuses_portal(self):
        for name, args in (('get_catalog', ()), ('get_case', ('SLB-L1-01',)), ('get_tutorials_for_route', ('/odoo/help',)), ('get_onboarding_checklist', ()),
                           ('get_friction', ()), ('send_feedback', ('SLB-L1-01', NOTE))):
            with self.subTest(name=name), self.assertRaises(AccessError):
                getattr(self.service(self.portal), name)(*args)

    def test_staff_payload_has_no_internal_data(self):
        Service = self.service(self.staff)
        for payload in (Service.get_catalog(), Service.get_case('SLB-L1-01'), Service.get_tutorials_for_route('/odoo/help'), Service.get_onboarding_checklist('sales-b2b')):
            text = json.dumps(payload)
            for secret in (INTERNAL, 'FRIC-', 'RAHASIA', 'friction_level', 'review_reasons', 'required_permissions', 'ITM-L4'):
                self.assertNotIn(secret, text)

    def test_manager_gets_internal_part_and_friction(self):
        case = self.service(self.manager).get_case('SLB-L1-01')
        self.assertIn(INTERNAL, case['internal']['html'])
        self.assertEqual([f['id'] for f in case['internal']['friction']], ['FRIC-UJI-01'])
        item = self.service(self.manager).get_friction()['items'][0]
        self.assertEqual([t['id'] for t in item['tutorials']], ['SLB-L1-01'], 'kasus khusus administrator tidak ikut disebut judulnya')
        with self.assertRaises(AccessError):
            self.service(self.staff).get_friction()

    def test_server_without_the_private_list(self):
        """Daftar kelemahan tidak ikut di repo. Pemasangan tanpa berkas itu tetap bisa dibaca, dan usulan pengguna tetap terlihat."""
        self.service(self.staff).send_feedback('SLB-L1-01', NOTE)
        with patch.object(service, 'CONTENT', self.public), patch.object(service, '_cache', {}):
            answer = self.service(self.manager).get_friction()
            case = self.service(self.manager).get_case('SLB-L1-01')
        self.assertEqual((answer['items'], answer['installed'], answer['summary']['total']), ([], False, 0))
        self.assertEqual(len(answer['feedback']), 1)
        self.assertEqual((case['internal']['html'], case['internal']['friction']), ('', []))
        answer = self.service(self.manager).get_friction()
        self.assertEqual((answer['installed'], answer['summary']), (True, {'total': 1, 'by_priority': {'P1': 1}}))

    def test_case_errors(self):
        with self.assertRaises(AccessError):
            self.service(self.staff).get_case('SLB-L3-01')
        with self.assertRaises(MissingError):
            self.service(self.staff).get_case('SLB-L4-99')
        for code in ('../../etc/passwd', 'SLB-L1-01/../x', 'SLB-L1-01\n', '', None, 7, ['SLB-L1-01']):
            with self.subTest(code=code), self.assertRaises(UserError):
                self.service(self.admin).get_case(code)

    # ---- isi
    def test_article_is_safe_html(self):
        html = self.service(self.staff).get_case('SLB-L1-01')['html']
        self.assertIn('<h2>1. Kartu Identitas</h2>', html)
        for bad in ('<script', '<img src=x', '<img src="x', 'href="javascript', 'evil.example"', 'href="/odoo/users"', '/help/ITM-L4-01'):
            self.assertNotIn(bad, html)
        self.assertIn('href="/odoo/help"', html)
        self.assertIn('terkunci', html, 'labelnya tetap terbaca')

    def test_pictures_follow_the_steps(self):
        page = fromstring(self.service(self.staff).get_case('SLB-L1-01')['html'])
        [image] = page.xpath('//img')
        self.assertEqual((image.get('src'), image.get('alt')), ('/clickerp_help/static/panduan/bank/01-impor.webp', 'Jendela "impor" <b>'))
        self.assertEqual((image.getparent().get('href'), image.getparent().get('target')), (image.get('src'), '_blank'))
        order = [e.text_content().strip()[:12] for e in page.iter('h2', 'ol', 'img')]
        self.assertEqual(order, ['1. Kartu Ide', '4. Langkah P', 'Klik Impor.', '', '5. Aturan & '])
        self.assertFalse(fromstring(self.service(self.manager).get_case('SLB-L3-01')['html']).xpath('//img'))

    def test_links_follow_menu_access(self):
        staff = self.service(self.staff).get_case('SLB-L1-01')['links']
        self.assertEqual(staff[0]['url'], '/odoo/help')
        self.assertFalse(staff[1]['url'])
        self.assertTrue(staff[1]['badge'])
        admin = self.service(self.admin).get_case('SLB-L1-01')['links']
        self.assertEqual(admin[1]['url'], '/odoo/users')

    def test_unwritten_case_is_a_card_not_an_error(self):
        planned = self.service(self.staff).get_case('SLB-L1-02')
        waiting = self.service(self.staff).get_case('SLB-L2-01')
        self.assertEqual((planned['availability'], planned['html']), ('planned', ''))
        self.assertEqual((waiting['availability'], waiting['html'], waiting['links']), ('gap_waiting_feature', '', []))
        self.assertEqual(waiting['problem'], 'Masalah SLB-L2-01')

    def test_previous_and_next_skip_hidden_cases(self):
        self.assertIsNone(self.service(self.staff).get_case('SLB-L2-01')['next'])
        self.assertEqual(self.service(self.sales).get_case('SLB-L2-01')['next']['id'], 'SLB-L3-01')
        self.assertEqual(self.service(self.staff).get_case('SLB-L2-01')['previous']['id'], 'SLB-L1-02')

    # ---- layar dan daftar belajar
    def test_route_helper(self):
        action = self.env.ref('clickerp_help.action_help').id
        for args in ({'route': '/odoo/help'}, {'route': '/odoo/help/new'}, {'action_id': action}):
            with self.subTest(args=args):
                found = self.service(self.staff).get_tutorials_for_route(**args)
                self.assertEqual((found['tutorials'][0]['id'], found['tutorials'][0]['match']), ('SLB-L1-01', 'screen'))
                self.assertNotIn('ITM-L4-01', [t['id'] for t in found['tutorials']])
        for args in ({'route': 'https://evil.example'}, {'route': '/odoo/../web'}, {'route': '/odoo/tidak-ada'}, {'action_id': 10 ** 8}, {'model': 'tidak.ada'}, {'action_id': 'x', 'model': 5}):
            with self.subTest(args=args):
                self.assertEqual(self.service(self.staff).get_tutorials_for_route(**args)['tutorials'], [])

    def test_onboarding(self):
        steps = self.service(self.sales).get_onboarding_checklist()['steps']
        self.assertEqual([s['id'] for s in steps], ['SLB-L1-01', 'SLB-L3-01', 'SLB-L1-02'], 'yang siap dibaca lebih dulu; yang menunggu fitur tidak ikut')
        self.assertEqual([s['order'] for s in steps], [1, 2, 3])
        self.assertEqual(self.service(self.staff).get_onboarding_checklist('it-markom')['steps'], [], 'peran lain tidak membuka kasus tertutup')
        with self.assertRaises(UserError):
            self.service(self.staff).get_onboarding_checklist('peran-karangan')

    # ---- usulan
    def test_feedback_is_cleaned_and_deduplicated(self):
        Service = self.service(self.staff)
        Service.send_feedback('SLB-L1-01', f'<b>{NOTE}</b><scr<b>ipt>alert(1)</script> javascript:x')
        Service.send_feedback('SLB-L1-01', f'  {NOTE}  ')
        Service.send_feedback('SLB-L1-01', NOTE)
        notes = self.env['clickerp.help.feedback'].search([('user_id', '=', self.staff.id)]).mapped('note')
        self.assertEqual(len(notes), 2)
        for note in notes:
            self.assertNotRegex(note, r'<|javascript:')
        self.assertEqual(self.service(self.manager).get_friction()['feedback'][0]['user'], self.staff.name)

    def test_feedback_limits(self):
        Service = self.service(self.staff)
        for bad in ('', 'pendek', None, 'x' * (NOTE_MAX + 1), '<b></b>          '):
            with self.subTest(bad=bad and bad[:12]), self.assertRaises(UserError):
                Service.send_feedback('SLB-L1-01', bad)
        with self.assertRaises(AccessError):
            Service.send_feedback('SLB-L3-01', NOTE)
        for number in range(5):
            Service.send_feedback('SLB-L1-01', f'{NOTE} {number}')
        with self.assertRaises(TooManyRequests):
            Service.send_feedback('SLB-L1-01', f'{NOTE} lagi')
        self.service(self.sales).send_feedback('SLB-L1-01', NOTE)
        self.env['clickerp.help.feedback'].search([('user_id', '=', self.staff.id)]).write({'created_at': fields.Datetime.now() - timedelta(minutes=11)})
        Service.send_feedback('SLB-L1-01', f'{NOTE} sesudah jeda')

    def test_feedback_table_is_closed(self):
        self.service(self.staff).send_feedback('SLB-L1-01', NOTE)
        row = self.env['clickerp.help.feedback'].search([('user_id', '=', self.staff.id)])
        self.assertEqual(self.env.cr.execute("SELECT count(*) FROM tutorial_friction_feedback WHERE id = %s", [row.id]) or self.env.cr.fetchone()[0], 1)
        with self.assertRaises(AccessError):
            row.with_user(self.staff).read(['note'])
        for user in (self.staff, self.manager, self.admin):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.env['clickerp.help.feedback'].with_user(user).create({'tutorial_id': 'SLB-L1-01', 'user_id': user.id, 'note': NOTE})


@tagged('post_install', '-at_install')
class TestHelpContent(TransactionCase):
    """Isi sungguhan yang ikut terpasang."""

    def test_packaged_content_is_usable(self):
        index = service.content('tutorials_index.json')
        ready = [t for t in index['tutorials'] if t['availability'] == 'ready']
        self.assertGreaterEqual(len(index['tutorials']), 60)
        self.assertGreaterEqual(len(ready), 3)
        admin = self.env['clickerp.help.service'].with_user(new_test_user(self.env, 'help_content', groups='base.group_user,base.group_system'))
        for item in ready:
            with self.subTest(code=item['id']):
                case = admin.get_case(item['id'])
                self.assertEqual(case['html'].count('<h2>'), 7)
                self.assertTrue('FRIC-' in json.dumps(case['internal']) or case['internal']['friction_level'] == 'smooth')
                self.assertNotIn('FRIC-', case['html'])
