import re

from lxml import html

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from .refund_common import PDF, RefundCommon, picture

HOME = '/my/pengembalian'


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundPortal(RefundCommon, HttpCase):

    def _page(self, url, status=200):
        response = self.url_open(url)
        self.assertEqual(response.status_code, status, url)
        return response.text

    def _post(self, url, data=None, files=None):
        token = re.search(r'name="csrf_token" value="([^"]+)"', self._page(f'{HOME}/baru'))
        return self.url_open(url, data={**(data or {}), 'csrf_token': token[1] if token else ''}, files=files)

    def _card(self):
        """Kartu di beranda portal benar-benar tampil, bukan sekadar ada di halamannya."""
        card = html.fromstring(self._page('/my')).xpath(f'//a[@href="{HOME}"]/parent::div')
        return bool(card) and 'd-none' not in card[0].get('class').split()

    def _mine(self):
        return self.Request.search([('requester_id', '=', self.andal.id)], order='id desc', limit=1)

    def _new(self, move, **values):
        self._post(f'{HOME}/simpan', {'contact': self.contact_a.id, 'type': self._type('overpaid').id, 'source': move.id, 'amount': '250.000', 'reason': 'Lebih bayar', **values})
        return self._mine()

    # ------------------------------------------------------------------ alur
    def test_customer_journey_from_a_phone(self):
        move = self._credit(self.andal)
        self.authenticate('portal_andal', 'portal_andal')
        self.assertTrue(self._card())
        self.assertIn(f'sumber={move.id}', self._page(f'{HOME}/baru'))
        form = html.fromstring(self._page(f'{HOME}/baru?sumber={move.id}'))
        empty = [field.get('name') for field in form.xpath('//form[@id="refund_form"]//*[@required]') if not (field.get('value') or field.xpath('.//option[@selected]') or field.text)]
        self.assertEqual(empty, ['reason'], 'hanya satu isian yang perlu ditulis')
        request = self._new(move)
        page = self._page(f'{HOME}/{request.token}')
        self.assertIn('3334', page)
        self.assertNotIn('1112223334', page)
        self.inbox.clear()
        self._post(f'{HOME}/{request.token}/kode')
        code = re.search(r'\b(\d{6})\b', self.inbox[-1].get_body(('plain', 'html')).get_content())[1]
        page = self._post(f'{HOME}/{request.token}/kirim', {'code': code}).text
        request.invalidate_recordset()
        self.assertEqual(request.state, 'review')
        self.assertIn('Ditinjau', page)
        self.assertIn(request.name, self._page(HOME))

    def test_wrong_transfer_form_has_no_order_question(self):
        self.authenticate('portal_andal', 'portal_andal')
        page = self._page(f'{HOME}/baru?sumber=lain')
        for word in ('faktur', 'pesanan'):
            self.assertNotIn(word, html.fromstring(page).xpath('string(//form[@id="refund_form"])').lower())
        names = html.fromstring(page).xpath('//form[@id="refund_form"]//@name')
        self.assertTrue({'date', 'amount', 'number'} <= set(names))

    def test_upload_from_the_portal(self):
        request = self._draft(self.contact_a)
        self.authenticate('portal_andal', 'portal_andal')
        page = self._post(f'{HOME}/{request.token}/berkas', {}, {
            'file_identity': ('ktp.pdf', PDF, 'application/pdf'), 'file_rahasia': ('ktp.pdf', PDF, 'application/pdf'), 'file_account': ('x.png', b'<svg/>', 'image/png')}).text
        self.assertEqual(request.evidence_ids.mapped('kind'), ['identity'], 'yang benar tersimpan walaupun yang lain ditolak')
        self.assertIn('PDF, JPG, atau PNG', page)

    def test_post_without_token_is_refused(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.authenticate('portal_andal', 'portal_andal')
        self.assertEqual(self.url_open(f'{HOME}/{request.token}/batal', data={'x': '1'}).status_code, 400)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'draft')

    def test_customer_text_is_escaped(self):
        move = self._credit(self.andal)
        self.authenticate('portal_andal', 'portal_andal')
        request = self._new(move, reason='<img src=x onerror=alert(1)>')
        self.assertNotIn('<img src=x', self._page(f'{HOME}/{request.token}'))

    def test_replayed_request_counts_once(self):
        """Permintaan yang diulang server karena bentrok memakai lingkungan yang sama."""
        from types import SimpleNamespace
        from unittest.mock import patch
        Throttle, page = self.env['clickerp.refund.throttle'].sudo(), lambda: SimpleNamespace(httprequest=SimpleNamespace(environ={}))
        with patch('odoo.addons.clickerp_money_control.models.refund_throttle.http', page()):
            self.assertEqual([Throttle._touch('ulang', 60), Throttle._touch('ulang', 60)], [1, 1])
        with patch('odoo.addons.clickerp_money_control.models.refund_throttle.http', page()):
            self.assertEqual(Throttle._touch('ulang', 60), 2)

    # ------------------------------------------------------------------ kebocoran
    def test_other_customers_request_looks_like_it_does_not_exist(self):
        move = self._credit(self.andal)
        request = self._draft(self.contact_a, move)
        self._files(request, 'identity')
        self.authenticate('portal_bintang', 'portal_bintang')
        pages = {self.url_open(f'{HOME}/{token}').status_code for token in (request.token, 'x' * 22)}
        self.assertEqual(pages, {404})
        for action in ('kode', 'kirim', 'batal', 'lengkapi', 'berkas'):
            answers = {self._post(f'{HOME}/{token}/{action}', {'code': '123456', 'kind': 'identity'}).status_code for token in (request.token, 'x' * 22)}
            self.assertEqual(answers, {404}, action)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'draft')
        self.assertFalse(self.inbox)
        self.assertNotIn(request.name, self._page(HOME))
        self.assertNotIn(f'sumber={move.id}', self._page(f'{HOME}/baru'))
        answers = {re.sub(r'csrf_token[^>]+|\d{6,}', '', self._page(f'{HOME}/baru?sumber={source}')) for source in (move.id, 99_999_999)}
        self.assertEqual(len(answers), 1)
        self._post(f'{HOME}/simpan', {'contact': self.contact_a.id, 'type': self._type('overpaid').id, 'source': move.id, 'amount': '1', 'reason': 'x'})
        self.assertEqual(self.Request.search_count([('source_move_id', '=', move.id)]), 1)

    def test_colleague_sees_it_only_when_appointed(self):
        colleague = self.env['res.partner'].create({'name': 'Rekan', 'parent_id': self.andal.id, 'email': 'rekan@andalan.example'})
        new_test_user(self.env, 'portal_rekan', 'base.group_portal', partner_id=colleague.id, password='portal_rekan')
        colleague.email = 'rekan@andalan.example'
        contact = self.Contact.with_user(self.staff)._invite(colleague)
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.assertFalse(self._send(request))
        self.authenticate('portal_rekan', 'portal_rekan')
        self._page(f'{HOME}/{request.token}', 404)
        contact.sudo().sees_company = True
        self._page(f'{HOME}/{request.token}')
        self.assertEqual(self._post(f'{HOME}/{request.token}/kirim', {'code': '1'}).status_code, 404, 'melihat bukan berarti boleh mengirim')

    def test_portal_user_cannot_read_records_directly(self):
        self._draft(self.contact_a, self._credit(self.andal))
        for model in ('request', 'contact', 'evidence', 'challenge', 'throttle', 'type'):
            self.assertFalse(self.env[f'clickerp.refund.{model}'].with_user(self.portal_a).has_access('read'), model)

    def test_uninvited_user_learns_nothing(self):
        new_test_user(self.env, 'portal_asing', 'base.group_portal', password='portal_asing')
        self.authenticate('portal_asing', 'portal_asing')
        page = self._page(HOME)
        self.assertIn('hubungi', page.lower())
        self.assertNotIn('refund_form', self._page(f'{HOME}/baru?sumber=lain'))
        self.assertFalse(self._card())

    def test_anonymous_goes_to_login(self):
        self.assertIn('/web/login', self.url_open(HOME).url)

    def test_closed_portal(self):
        request = self._draft(self.contact_a, self._credit(self.andal))
        self.company.money_portal_state = 'closed'
        self.authenticate('portal_andal', 'portal_andal')
        self._page(f'{HOME}/{request.token}', 404)
        self.assertFalse(self._card())

    def test_other_company_is_separate(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Refund Lain'})
        self.assertFalse(self.Contact.search([('company_id', '=', other.id)]))
        request = self._draft(self.contact_a, self._credit(self.andal))
        stranger = new_test_user(self.env, 'refund_lain', 'base.group_user,account.group_account_user,account.group_account_manager', company_id=other.id, company_ids=[(6, 0, other.ids)])
        for model in ('request', 'contact', 'evidence'):
            self.assertFalse(self.env[f'clickerp.refund.{model}'].with_user(stranger).search([]))
        self.assertTrue(self.Request.with_user(self.staff).search([('id', '=', request.id)]))

    # ------------------------------------------------------------------ berkas untuk petugas
    def test_file_route_needs_a_recorded_opening(self):
        request = self._draft(self.contact_a)
        request._add_file('identity', 'ktp "uji".png', picture())
        evidence = request.evidence_ids
        staff = new_test_user(self.env, 'dana_web', 'base.group_user,account.group_account_user', password='dana_web')
        self.authenticate('dana_web', 'dana_web')
        self._page(f'/uang-masuk/berkas/{evidence.id}', 404)
        opened = self.make_jsonrpc_request('/web/dataset/call_kw', {'model': evidence._name, 'method': 'action_open', 'args': [evidence.ids], 'kwargs': {}})
        response = self.url_open(opened['url'])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers['Content-Disposition'].startswith('attachment'))
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertEqual(self.Event.search([('action', '=', 'evidence_opened')], limit=1).user_id, staff)
        self._page(opened['url'], 404)
        self.authenticate('portal_andal', 'portal_andal')
        self._page(f'/uang-masuk/berkas/{evidence.id}', 404)
