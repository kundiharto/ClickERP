from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .refund_common import RefundCommon, picture


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundByStaff(RefundCommon):
    """Pengajuan yang dibuatkan petugas untuk pelanggan yang tidak memakai portal."""

    def setUp(self):
        super().setUp()
        self.contact_b.with_user(self.staff).action_revoke()

    def _create(self, user=None, **values):
        move = values.pop('move', None) or self._credit(self.bintang)
        wizard = self.env['clickerp.refund.new'].with_user(user or self.staff).create({'partner_id': self.bintang.id})
        wizard.write({'source_move_id': move.id, 'type_id': self._type('overpaid').id, 'reason': 'Diminta lewat telepon', **values})
        return self.Request.browse(wizard.action_confirm()['res_id'])

    def _verify(self, request, user, note='Ditelepon ke nomor lama'):
        wizard = self.env['clickerp.refund.manual'].with_user(user).browse(request.with_user(user).action_manual_verify()['res_id'])
        wizard.note = note
        return wizard.action_confirm()

    def test_someone_else_verifies_the_customer(self):
        request = self._create()
        self.assertEqual((request.state, request.staff_id, request.partner_id, request.contact_id), ('submitted', self.staff, self.bintang, self.Contact))
        with self.assertRaises(UserError):
            self._verify(request, self.staff)
        with self.assertRaises(UserError):
            self._verify(request, self.other, note=' ')
        self._verify(request, self.other)
        self.assertEqual((request.state, request.manual_by_id), ('review', self.other))
        self.assertTrue(self.Event.search([('action', '=', 'manual_verified')]))

    def test_only_money_of_that_customer(self):
        with self.assertRaises(UserError):
            self._create(move=self._credit(self.andal))
        with self.assertRaises(AccessError):
            self.env['clickerp.refund.new'].with_user(self.seller).create({'partner_id': self.bintang.id})

    def test_staff_adds_the_files(self):
        request = self._create(new_account=True, bank='Bank Lain', number='777888999', holder=self.bintang.name, dest_reason='Rekening lama ditutup')
        self.assertEqual(request._missing_files(), ['account'])
        wizard = self.env['clickerp.refund.upload'].with_user(self.staff).browse(request.with_user(self.staff).action_upload()['res_id'])
        from odoo.tools.binary import BinaryBytes
        wizard.write({'kind': 'account', 'name': 'buku.png', 'content': BinaryBytes(picture())})
        wizard.action_confirm()
        self.assertFalse(request._missing_files())
        self.assertFalse(wizard.exists().content, 'salinan polosnya tidak tertinggal')
        self.env.flush_all()
        self.assertFalse(self.env['ir.attachment'].sudo().search([('res_model', '=', 'clickerp.refund.upload')]))

    def test_the_creator_is_an_applicant_too(self):
        """Yang membuatkan pengajuan tidak bisa menyetujuinya, walaupun rekannya yang meminta persetujuan."""
        category = self.env.ref('clickerp_money_control.approval_category_small')
        category.approver_ids = [(5, 0, 0), (0, 0, {'user_id': self.staff.id})]
        request = self._create()
        self._verify(request, self.other)
        with self.assertRaises(UserError):
            request.with_user(self.other).action_request_approval()

    def test_no_customer_mail_without_a_contact(self):
        before = self.env['mail.mail'].sudo().search_count([('email_to', 'like', 'kas@bintang.example')])
        self._create()
        self.assertEqual(self.env['mail.mail'].sudo().search_count([('email_to', 'like', 'kas@bintang.example')]), before)
