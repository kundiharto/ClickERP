import base64
import io
import re

from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfReader, PdfWriter

# PNG 1x1 valid
PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='


def make_pdf(pages=2):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=300, height=400)
    buf = io.BytesIO()
    writer.write(buf)
    return base64.b64encode(buf.getvalue()).decode()


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.p1 = cls.env['res.partner'].create({'name': 'Budi Penandatangan', 'email': 'budi@example.com', 'phone': '0812'})
        cls.p2 = cls.env['res.partner'].create({'name': 'Sari Penandatangan', 'email': 'sari@example.com'})
        cls.r1 = cls.env.ref('clickerp_sign.role_party1')
        cls.r2 = cls.env.ref('clickerp_sign.role_party2')
        cls.template = cls.env['clickerp.sign.template'].create({
            'name': 'Perjanjian', 'datas': make_pdf(2),
            'item_ids': [
                (0, 0, {'name': 'TTD Pihak 1', 'type': 'signature', 'role_id': cls.r1.id, 'page': 2, 'pos_x': 10, 'pos_y': 80, 'width': 30, 'height': 10}),
                (0, 0, {'name': 'Nama', 'type': 'text', 'role_id': cls.r1.id, 'page': 1, 'pos_x': 10, 'pos_y': 10, 'linked_field': 'name', 'read_only': True}),
                (0, 0, {'name': 'Setuju', 'type': 'checkbox', 'role_id': cls.r1.id, 'page': 1, 'pos_x': 10, 'pos_y': 20, 'width': 5, 'height': 5}),
                (0, 0, {'name': 'TTD Pihak 2', 'type': 'signature', 'role_id': cls.r2.id, 'page': 2, 'pos_x': 60, 'pos_y': 80, 'width': 30, 'height': 10}),
                (0, 0, {'name': 'Tanggal', 'type': 'date', 'role_id': cls.r2.id, 'page': 2, 'pos_x': 60, 'pos_y': 70, 'required': False}),
            ]})

    def _request(self, order=False, auth='none', **kw):
        vals = {'name': 'Kontrak A', 'template_id': self.template.id, 'signing_order': order,
                'signer_ids': [(0, 0, {'role_id': self.r1.id, 'partner_id': self.p1.id, 'order': 1, 'extra_auth': auth}),
                               (0, 0, {'role_id': self.r2.id, 'partner_id': self.p2.id, 'order': 2})]}
        vals.update(kw)
        return self.env['clickerp.sign.request'].create(vals)

    def _item(self, name):
        return self.template.item_ids.filtered(lambda i: i.name == name)

    def _values(self, signer):
        out = {}
        for item in signer._items():
            if item.type == 'signature':
                out[str(item.id)] = PNG
            elif item.type == 'checkbox':
                out[str(item.id)] = 'true'
        return out


@tagged('post_install', '-at_install', 'clickerp_sign')
class TestSign(Common):

    def test_01_template_validation(self):
        with self.assertRaises(ValidationError):
            self.env['clickerp.sign.item'].create({'template_id': self.template.id, 'type': 'text', 'role_id': self.r1.id, 'page': 9})
        with self.assertRaises(ValidationError):
            self.env['clickerp.sign.item'].create({'template_id': self.template.id, 'type': 'text', 'role_id': self.r1.id, 'pos_x': 90, 'width': 30})
        with self.assertRaises(ValidationError):
            self.env['clickerp.sign.template'].create({'name': 'X', 'datas': base64.b64encode(b'bukan pdf').decode()})
        self.assertEqual(self.template.page_count, 2)

    def test_02_template_locked_after_use(self):
        self._request()
        with self.assertRaises(UserError):
            self.template.write({'item_ids': [(0, 0, {'type': 'text', 'role_id': self.r1.id})]})
        copy = self.template.action_duplicate_template()
        dup = self.env['clickerp.sign.template'].browse(copy['res_id'])
        self.assertEqual(len(dup.item_ids), 5)
        dup.write({'item_ids': [(0, 0, {'name': 'Baru', 'type': 'text', 'role_id': self.r1.id})]})

    def test_03_send_validations(self):
        req = self.env['clickerp.sign.request'].create({'name': 'Kosong', 'template_id': self.template.id})
        with self.assertRaises(UserError):
            req.action_send()
        req.signer_ids = [(0, 0, {'role_id': self.r1.id, 'partner_id': self.p1.id})]
        with self.assertRaises(UserError):
            req.action_send()  # peran Pihak Kedua belum ada
        nomail = self.env['res.partner'].create({'name': 'Tanpa Email'})
        req.signer_ids = [(0, 0, {'role_id': self.r2.id, 'partner_id': nomail.id})]
        with self.assertRaises(UserError):
            req.action_send()

    def test_04_full_flow_unordered(self):
        req = self._request()
        req.action_send()
        self.assertEqual(req.state, 'sent')
        s1, s2 = req.signer_ids
        self.assertTrue(s1.token and s2.token and s1.token != s2.token)
        self.assertEqual({s.state for s in req.signer_ids}, {'sent'})
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('model', '=', 'clickerp.sign.request'), ('res_id', '=', req.id)]), 2)
        s1.submit(self._values(s1), '1.2.3.4', 'UA')
        self.assertEqual(s1.state, 'completed')
        self.assertEqual(req.state, 'sent')
        self.assertTrue(s1.signatory_hash)
        s2.submit(self._values(s2), '5.6.7.8', 'UA')
        self.assertEqual(req.state, 'signed')
        self.assertTrue(req.signed_datas and req.certificate_datas)
        self.assertNotEqual(req.signed_hash, req.doc_hash)
        pdf = PdfReader(io.BytesIO(req.signed_datas.content))
        self.assertEqual(len(pdf.pages), 2)
        self.assertFalse(req.signer_ids.mapped('token') and any(req.signer_ids.mapped('token')))
        docs = self.env['clickerp.documents.document'].search([('res_model', '=', 'clickerp.sign.request'), ('res_id', '=', req.id)])
        self.assertEqual(len(docs), 2)

    def test_05_ordered_signing(self):
        req = self._request(order=True)
        req.action_send()
        s1, s2 = req.signer_ids
        self.assertEqual((s1.state, s2.state), ('sent', 'waiting'))
        self.assertTrue(self.env['clickerp.sign.signer']._by_token(s1.token))
        self.assertFalse(self.env['clickerp.sign.signer']._by_token(s2.token))
        s1.submit(self._values(s1))
        self.assertEqual(s2.state, 'sent')
        self.assertTrue(self.env['clickerp.sign.signer']._by_token(s2.token))
        s2.submit(self._values(s2))
        self.assertEqual(req.state, 'signed')

    def test_06_field_validation(self):
        req = self._request()
        req.action_send()
        s1 = req.signer_ids[0]
        values = self._values(s1)
        sig_id = str(self._item('TTD Pihak 1').id)
        with self.assertRaises(UserError):
            s1.submit({k: v for k, v in values.items() if k != sig_id})
        bad = dict(values, **{sig_id: 'data:image/jpeg;base64,AAAA'})
        with self.assertRaises(UserError):
            s1.submit(bad)
        with self.assertRaises(UserError):
            s1.submit(dict(values, **{sig_id: 'data:image/png;base64,' + base64.b64encode(b'bukan png').decode()}))
        check_id = str(self._item('Setuju').id)
        with self.assertRaises(UserError):
            s1.submit(dict(values, **{check_id: 'false'}))
        self.assertEqual(s1.state, 'sent')
        s2 = req.signer_ids[1]
        date_id = str(self._item('Tanggal').id)
        with self.assertRaises(UserError):
            s2.submit(dict(self._values(s2), **{date_id: '20/12/2026'}))

    def test_07_autofill_readonly(self):
        req = self._request()
        req.action_send()
        s1 = req.signer_ids[0]
        name_id = str(self._item('Nama').id)
        s1.submit(dict(self._values(s1), **{name_id: 'DIPALSUKAN'}))
        saved = s1.value_ids.filtered(lambda v: v.item_id.name == 'Nama')
        self.assertEqual(saved.text, 'Budi Penandatangan')

    def test_08_decline(self):
        req = self._request()
        req.action_send()
        s1, s2 = req.signer_ids
        req._refuse(s1, 'Tidak setuju')
        self.assertEqual(req.state, 'refused')
        self.assertFalse(self.env['clickerp.sign.signer']._by_token(s2.token or 'x'))
        req.action_back_to_draft()
        self.assertEqual(req.state, 'draft')

    def test_09_cancel_expire_and_audit_chain(self):
        req = self._request()
        req.action_send()
        logs = req.log_ids.sorted('id')
        self.assertTrue(len(logs) >= 3)
        self.assertEqual(len({l.hash for l in logs}), len(logs))
        req.valid_until = '2020-01-01'
        self.env['clickerp.sign.request']._cron_expire_and_remind()
        self.assertEqual(req.state, 'expired')
        self.assertFalse(self.env['clickerp.sign.signer']._by_token(req.signer_ids[0].token))
        req2 = self._request()
        req2.action_send()
        req2.action_cancel()
        self.assertEqual(req2.state, 'cancel')
        self.assertFalse(any(req2.signer_ids.mapped('token')))

    def test_10_otp(self):
        req = self._request(auth='email_code')
        req.action_send()
        s1 = req.signer_ids[0]
        with self.assertRaises(UserError):
            s1.submit(self._values(s1))
        s1.send_otp('1.1.1.1')
        mail = self.env['mail.mail'].sudo().search([('email_to', '=', s1.email), ('subject', 'ilike', 'Kode verifikasi')], order='id desc', limit=1)
        code = re.search(r'<b>(\d{6})</b>', mail.body_html).group(1)
        self.assertFalse(s1.verify_otp('000000') and code != '000000')
        self.assertTrue(s1.verify_otp(code))
        s1.submit(self._values(s1))
        self.assertEqual(s1.state, 'completed')

    def test_11_otp_attempt_limit(self):
        req = self._request(auth='email_code')
        req.action_send()
        s1 = req.signer_ids[0]
        s1.send_otp()
        for _i in range(5):
            s1.verify_otp('999999')
        self.assertFalse(s1.verify_otp('999999'))
        self.assertFalse(s1.otp_verified)

    def test_12_replace_signer_and_reminders(self):
        req = self._request(reminder_days=1)
        req.action_send()
        s2 = req.signer_ids[1]
        new = self.env['res.partner'].create({'name': 'Pengganti', 'email': 'ganti@example.com'})
        old_token = s2.token
        req.replace_signer(s2.id, new.id)
        self.assertEqual(s2.email, 'ganti@example.com')
        self.assertNotEqual(s2.token, old_token)
        req.action_resend()
        self.assertTrue(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'ganti@example.com')]) >= 2)

    def test_13_document_integration(self):
        doc = self.env['clickerp.documents.document'].create({
            'name': 'Surat.pdf', 'folder_id': self.env.ref('clickerp_documents.folder_inbox').id, 'datas': make_pdf(3)})
        act = doc.action_request_signature()
        wiz = self.env['clickerp.sign.send.wizard'].browse(act['res_id'])
        self.assertEqual(wiz.template_id.item_ids.page, 1)
        wiz.line_ids.partner_id = self.p1
        res = wiz.action_send()
        req = self.env['clickerp.sign.request'].browse(res['res_id'])
        self.assertEqual(req.state, 'sent')
        txt = self.env['clickerp.documents.document'].create({'name': 'a.txt', 'folder_id': doc.folder_id.id, 'datas': base64.b64encode(b'x').decode()})
        with self.assertRaises(UserError):
            txt.action_request_signature()

    def test_14_views(self):
        for model, views in (('clickerp.sign.template', ['form', 'list']), ('clickerp.sign.request', ['form', 'list', 'search']),
                             ('clickerp.sign.send.wizard', ['form']), ('clickerp.documents.document', ['form'])):
            self.env[model].get_views([(False, v) for v in views])


@tagged('post_install', '-at_install', 'clickerp_sign')
class TestSignHttp(Common, HttpCase):

    def test_public_signing(self):
        req = self._request(auth='email_code')
        req.action_send()
        s1, s2 = req.signer_ids
        page = self.url_open('/sign/%s' % s1.token)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Kontrak A', page.text)
        self.assertIn('otp-send', page.text)
        self.assertEqual(self.url_open('/sign/%s/pdf' % s1.token).headers['Content-Type'], 'application/pdf')
        self.assertIn('tidak berlaku', self.url_open('/sign/tokensalah').text)
        # tanpa OTP, kirim ditolak
        res = self.make_jsonrpc_request('/sign/%s/submit' % s1.token, {'values': self._values(s1)})
        self.assertFalse(res['ok'])
        self.make_jsonrpc_request('/sign/%s/otp/send' % s1.token, {})
        mail = self.env['mail.mail'].sudo().search([('email_to', '=', s1.email), ('subject', 'ilike', 'Kode verifikasi')], order='id desc', limit=1)
        code = re.search(r'<b>(\d{6})</b>', mail.body_html).group(1)
        self.assertFalse(self.make_jsonrpc_request('/sign/%s/otp/verify' % s1.token, {'code': '111111'})['ok'] and code != '111111')
        self.assertTrue(self.make_jsonrpc_request('/sign/%s/otp/verify' % s1.token, {'code': code})['ok'])
        self.assertTrue(self.make_jsonrpc_request('/sign/%s/submit' % s1.token, {'values': self._values(s1)})['ok'])
        s1.invalidate_recordset()
        self.assertEqual(s1.state, 'completed')
        self.assertTrue(s1.ip)
        # penolakan oleh penandatangan kedua
        res = self.make_jsonrpc_request('/sign/%s/decline' % s2.token, {'reason': ''})
        self.assertFalse(res['ok'])
        res = self.make_jsonrpc_request('/sign/%s/decline' % s2.token, {'reason': 'Belum siap'})
        self.assertTrue(res['ok'])
        req.invalidate_recordset()
        self.assertEqual(req.state, 'refused')
        self.assertIn('tidak berlaku', self.url_open('/sign/%s' % s2.token).text)
