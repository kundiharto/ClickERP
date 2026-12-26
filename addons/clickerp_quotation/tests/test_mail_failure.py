import ast

from odoo.tests import Form, tagged

from odoo.addons.mail.tests.common import MockEmail

from .test_revision import RevisionCommon


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestMailFailure(RevisionCommon, MockEmail):
    """Email penawaran yang gagal keluar disebutkan di atas formulir sampai kiriman ulangnya berhasil."""

    def _send_mail(self, fail=None):
        """Kirim dari tombol Kirim. `fail` = alasan server email menolak kiriman ke pelanggan."""
        action = self.order.action_quotation_send()
        with self.mock_mail_gateway():
            composer = Form(self.env['mail.compose.message'].with_user(self.seller).with_context(action['context'])).save()
            if fail:
                with self.mock_send_email_delivery_exception([self.partner.email_formatted], error=fail):
                    composer._action_send_mail()
            else:
                composer._action_send_mail()
        self.order.invalidate_recordset()
        return self.order.quote_mail_failure

    def _notification(self):
        return self.order.sudo().message_ids.notification_ids.filtered(lambda n: n.res_partner_id == self.partner)[:1]

    def test_01_success_shows_nothing(self):
        self.assertFalse(self.order.quote_mail_failure)
        self.assertFalse(self._send_mail())
        self.assertEqual(self.order.state, 'sent')

    def test_02_failure_names_recipient_and_reason_until_resent(self):
        message = self._send_mail(fail='Kotak surat ditolak')
        self.assertEqual(self.order.state, 'sent', 'statusnya sengaja tidak diubah')
        self.assertIn(self.partner.email, message)
        self.assertIn('Kotak surat ditolak', message)
        self.assertFalse(self._send_mail(), 'hilang setelah kiriman ulang berhasil')

    def test_03_failure_again_after_success(self):
        self._send_mail()
        self.assertTrue(self._send_mail(fail='Kotak surat ditolak'), 'yang dilihat adalah kiriman terakhir')

    def test_04_missing_address(self):
        self.partner.email = False
        message = self._send_mail()
        self.assertIn(self.partner.name, message)
        self.assertIn('kosong atau tidak sah', message)

    def test_05_server_down_points_to_administrator(self):
        self._send_mail(fail='x')
        self._notification().write({'failure_type': 'mail_smtp', 'failure_reason': 'Connection refused'})
        self.order.invalidate_recordset()
        self.assertIn('Server email tidak bisa dihubungi', self.order.quote_mail_failure)
        self.assertIn('administrator', self.order.quote_mail_failure)

    def test_06_retry_from_history_clears_it(self):
        self._send_mail(fail='x')
        self._notification().write({'notification_status': 'sent', 'failure_type': False, 'failure_reason': False})
        self.order.invalidate_recordset()
        self.assertFalse(self.order.quote_mail_failure)

    def test_07_other_messages_do_not_count(self):
        """Obrolan biasa, dan salinan ke rekan yang gagal, bukan kegagalan mengirim penawaran."""
        self._send_mail()
        self.order.message_subscribe(self.other.partner_id.ids)
        with self.mock_mail_gateway(), self.mock_send_email_delivery_exception([self.partner.email_formatted]):
            self.order.message_post(body='Halo', partner_ids=self.partner.ids, message_type='comment', subtype_xmlid='mail.mt_comment')
        self.order.invalidate_recordset()
        self.assertFalse(self.order.quote_mail_failure)

        last = self.order.sudo().quote_mail_message_id
        self.env['mail.notification'].sudo().create({
            'mail_message_id': last.id, 'res_partner_id': self.other.partner_id.id, 'notification_type': 'email',
            'notification_status': 'exception', 'failure_type': 'mail_smtp'})
        self.order.invalidate_recordset()
        self.assertFalse(self.order.quote_mail_failure)

    def test_08_only_while_it_is_a_quotation(self):
        self._send_mail(fail='x')
        copy = self.order.copy()
        self.assertFalse(copy.quote_mail_failure)
        self.order.action_confirm()
        self.assertFalse(self.order.quote_mail_failure)

    def test_09_cannot_peek_at_other_documents(self):
        """Menunjuk pesan dokumen lain tidak membocorkan penerimanya."""
        other = self.order.copy()
        self._send_mail(fail='x')
        other.sudo().write({'state': 'sent', 'quote_mail_message_id': self.order.sudo().quote_mail_message_id.id})
        self.assertFalse(other.quote_mail_failure)

    def test_10_guide_does_not_claim_it_arrived(self):
        rule = self.env.ref('clickerp_quotation.guide_quotation_sent')
        domain = ast.literal_eval(rule.domain)
        self._send_mail(fail='x')
        self.assertFalse(self.order.filtered_domain(domain))
        self._send_mail()
        self.assertTrue(self.order.filtered_domain(domain))
