import base64
import io
import os
import re
from unittest.mock import patch

from PIL import Image

from odoo.tests.common import new_test_user
from odoo.tools.binary import BinaryBytes

from .common import MoneyCommon

KEY = 'v1:' + base64.b64encode(b'u' * 32).decode()
PDF = b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n' \
      b'xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n167\n%%EOF\n'


def picture(color=(20, 90, 200), kind='PNG'):
    out = io.BytesIO()
    Image.new('RGB', (40, 30), color).save(out, kind)
    return out.getvalue()


class RefundCommon(MoneyCommon):
    """Portal dalam masa uji coba, dua pelanggan yang sudah diundang, dan kotak masuk untuk kode OTP."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.write({'money_portal_state': 'trial', 'money_refund_limit': 5_000_000})
        cls.Request, cls.Contact = cls.env['clickerp.refund.request'], cls.env['clickerp.refund.contact']
        cls.portal_a = new_test_user(cls.env, 'portal_andal', 'base.group_portal', partner_id=cls.andal.id, password='portal_andal')
        cls.portal_b = new_test_user(cls.env, 'portal_bintang', 'base.group_portal', partner_id=cls.bintang.id, password='portal_bintang')
        cls.andal.write({'name': 'PT Andalan Uji Coba', 'email': 'dana@andalan.example'})       # pembuat akun uji mengganti keduanya
        cls.bintang.write({'name': 'CV Bintang Percontohan', 'email': 'kas@bintang.example'})
        cls.company.email = 'keuangan@perusahaan.example'
        cls.checker = new_test_user(cls.env, 'dana_pemeriksa', 'base.group_user,base.group_partner_manager,account.group_account_user,clickerp_money_control.group_money_verifier')

    def setUp(self):
        super().setUp()
        self.set_key(KEY)
        self.startRegistry()
        self.inbox = []

        def deliver(server, message, *args, **kwargs):
            self.inbox.append(message)
            return message['Message-Id']
        for name, new in (('send_email', deliver), ('_connect__', lambda *args, **kwargs: None)):
            patcher = patch.object(type(self.env['ir.mail_server']), name, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.contact_a, self.contact_b = self.Contact.with_user(self.staff)._invite(self.andal), self.Contact.with_user(self.staff)._invite(self.bintang)

    def startRegistry(self):
        """Penghitung batas laju memakai transaksi sendiri; dalam tes ia harus ikut transaksi tesnya."""
        if not type(self)._registry_patched:
            context = self.registry_test_mode()
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)

    def set_key(self, value):
        patcher = patch.dict(os.environ, {'MONEY_ENCRYPTION_KEY': value})
        patcher.start()
        self.addCleanup(patcher.stop)

    # ------------------------------------------------------------------ bahan
    def _type(self, code):
        return self.env.ref(f'clickerp_money_control.refund_type_{code}')

    def _credit(self, partner, amount=250_000, account='1112223334', name=None, label='LEBIH BAYAR'):
        """Uang masuk yang disimpan sebagai kredit pelanggan."""
        line = self._in(amount, label, account_number=account, partner_name=name or partner.name)
        self._owner(self._case(line), partner, treatment='credit')
        return line.move_id

    def _draft(self, contact, move=None, **values):
        user = self.portal_a if contact == self.contact_a else self.portal_b
        base = {'type': self._type('overpaid').id, 'source': move.id, 'amount': '', 'reason': 'Kami membayar lebih'} if move else {
            'type': self._type('wrong_transfer').id, 'amount': '750.000', 'reason': 'Salah kirim', 'date': str(self.today), 'dest': 'new', 'bank': 'Bank Uji', 'number': '5556667778',
            'holder': contact.partner_id.name, 'dest_reason': 'Rekening pengirimnya'}
        return self.Request.with_user(user)._portal_save(contact.with_user(user), {**base, **values})

    def _code(self, request, ip='10.0.0.1'):
        """Minta kode, lalu baca dari email yang benar-benar dikirim."""
        self.env.cr.execute("UPDATE clickerp_refund_challenge SET create_date = create_date - interval '2 minutes'")     # lewati jeda antar kiriman
        self.env.invalidate_all()
        self.inbox.clear()
        problem = request._send_code(ip)
        self.assertFalse(problem)
        return re.search(r'\b(\d{6})\b', self.inbox[-1].get_body(('plain', 'html')).get_content())[1]

    def _send(self, request):
        return request._submit(self._code(request), '10.0.0.1')

    def _files(self, request, *kinds):
        colors = {'transfer': (1, 2, 3), 'account': (4, 5, 6), 'identity': (7, 8, 9)}
        for kind in kinds:
            request._add_file(kind, f'{kind}.png', picture((*colors[kind][:2], request.id % 250)))


class ApprovalCommon(RefundCommon):
    """Aturan persetujuan yang sudah terisi, dengan orang yang berbeda untuk setiap tugas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        finance = 'base.group_user,base.group_partner_manager,account.group_account_user'
        cls.boss = new_test_user(cls.env, 'dana_penyetuju', finance)
        cls.chief = new_test_user(cls.env, 'dana_direktur', 'base.group_user,account.group_account_readonly')
        cls.admin = new_test_user(cls.env, 'dana_admin', finance + ',base.group_system,account.group_account_manager,clickerp_approvals.group_approval_manager,clickerp_money_control.group_money_verifier')
        cls.Rule, cls.Approval = cls.env['clickerp.refund.rule'], cls.env['clickerp.approval.request']
        for name, users in (('small', cls.boss), ('medium', cls.boss), ('large', cls.boss | cls.chief), ('risky', cls.chief)):
            cls._category(name).approver_ids = [(5, 0, 0), *((0, 0, {'user_id': user.id, 'sequence': index}) for index, user in enumerate(users))]
        cls.company.money_approval_days = 2

    @classmethod
    def _category(cls, name):
        return cls.env.ref(f'clickerp_money_control.approval_category_{name}')

    # ------------------------------------------------------------------ bahan
    def _review(self, move=None, contact=None, amount='', **values):
        """Pengajuan pelanggan yang sudah Ditinjau, dengan rekening asal."""
        request = self._draft(contact or self.contact_a, move or self._credit(self.andal), amount=amount, **values)
        self.assertFalse(self._send(request))
        return request

    def _ask(self, request, user=None):
        request.with_user(user or self.staff).action_request_approval()
        return request.sudo()._approval_requests()[:1]

    def _new_account(self, move=None):
        request = self._draft(self.contact_a, move or self._credit(self.andal), dest='new', bank='Bank Lain', number='777888999', holder=self.andal.name, dest_reason='Rekening lama ditutup')
        self._files(request, 'account')
        self.assertFalse(self._send(request))
        return request

    def _paid_invoice(self, amount=400_000, paid=None, label='BAYAR'):
        invoice = self._inv(self.andal, amount)
        line = self._in(paid or amount, f'{label} {invoice.name}', account_number='1112223334', partner_name=self.andal.name)
        line.clickerp_reconcile([{'aml_id': self._recv(invoice).id}])
        return invoice

    def _note(self, invoice, amount=None):
        note = invoice._reverse_moves([{'invoice_date': invoice.invoice_date, 'date': invoice.date}])
        if amount:
            note.invoice_line_ids.price_unit = amount
        note.action_post()
        return note


class PaymentCommon(ApprovalCommon):
    """Ditambah dua Pelaksana Bayar."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        finance = 'base.group_user,base.group_partner_manager,account.group_account_user'
        cls.payer = new_test_user(cls.env, 'dana_pelaksana', finance + ',clickerp_money_control.group_money_payer')
        cls.payer2 = new_test_user(cls.env, 'dana_pelaksana2', finance + ',clickerp_money_control.group_money_payer')
        cls.ref = 0

    # ------------------------------------------------------------------ bahan
    def _approved(self, move=None, amount=None, **values):
        request = self._review(move, **values)
        if amount:
            request.with_user(self.staff).approved_amount = amount
        self._ask(request).with_user(self.boss).action_approve()
        return request

    def _start(self, request, user=None):
        action = request.with_user(user or self.payer).action_pay()
        return self.env['clickerp.refund.confirm'].with_user(user or self.payer).browse(action['res_id'])

    def _confirm(self, wizard, ref=None, proof=None, **values):
        type(self).ref += 1
        wizard.write({'bank_date': self.today, 'bank_reference': ref or f'TRX{self.ref:06d}', 'proof_name': 'bukti.png', 'proof': BinaryBytes(proof or picture((9, self.ref % 250, wizard.id % 250))), **values})
        return wizard.action_confirm()

    def _paid(self, *args, **kwargs):
        request = self._approved(*args, **kwargs)
        self._confirm(self._start(request))
        return request

    def _payment(self, request):
        return request.sudo().disbursement_ids.filtered(lambda d: d.phase != 'failed').payment_id

    def _bank_out(self, request, amount=None, account='1112223334'):
        """Mutasi keluar yang dicocokkan dengan pembayaran pengajuan ini."""
        payment = self._payment(request)
        line = self._in(-(amount or payment.amount), f'TRF {request.name}', day=self.today, account_number=account)
        out = payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.outstanding_account_id)
        line.with_user(self.staff).clickerp_reconcile([{'aml_id': out.id}])
        return line

    def _open(self, move):
        return sum(move.line_ids.filtered(lambda aml: aml.account_id.account_type in ('asset_receivable', 'liability_payable')).mapped('amount_residual'))
