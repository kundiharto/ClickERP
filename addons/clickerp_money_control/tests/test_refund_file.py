import io
import zlib
from datetime import timedelta

from PIL import Image

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .refund_common import PDF, RefundCommon, picture


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestRefundFile(RefundCommon):

    def setUp(self):
        super().setUp()
        self.request = self._draft(self.contact_a)

    def test_content_is_sealed_on_disk(self):
        self.request._add_file('identity', 'ktp.pdf', PDF)
        evidence = self.request.evidence_ids
        self.env.flush_all()
        raw = self.env['ir.attachment'].sudo().search([('res_model', '=', evidence._name), ('res_id', '=', evidence.id), ('res_field', '=', 'sealed')]).raw.content
        self.assertTrue(raw.startswith(b'uang1:'))
        self.assertNotIn(b'PDF', raw)
        self.assertEqual(evidence._open(), PDF)

    def test_no_key_no_upload(self):
        self.set_key('')
        with self.assertRaises(UserError):
            self.request._add_file('identity', 'ktp.pdf', PDF)
        self.assertFalse(self.request.evidence_ids)
        self.assertFalse(self.Contact._for_user(self.portal_a), 'portalnya ikut tertutup')

    def test_only_real_pictures_and_plain_pdf(self):
        bad = {
            'html': b'<html><script>alert(1)</script></html>', 'exe': b'MZ' + b'\0' * 200, 'kosong': b'', 'png palsu': b'\x89PNG\r\n\x1a\n' + b'x' * 50,
            'pdf berskrip': PDF.replace(b'/Type/Catalog', b'/Type/Catalog/OpenAction<</S/JavaScript/JS(app.alert(1))>>'),
            'pdf berskrip tersamar': PDF.replace(b'/Type/Catalog', b'/Type/Catalog/Open#41ction<</S/J#61vaScript/J#53(app.alert(1))>>'),
            'pdf berlampiran': PDF.replace(b'/Type/Catalog', b'/Type/Catalog/Names<</EmbeddedFiles 3 0 R>>'), 'pdf rusak': b'%PDF-1.4 bukan apa-apa',
            'pdf yang mengembang di memori': PDF.replace(b'xref\n0 4', b'9 0 obj<</Filter/FlateDecode>>stream\n' + zlib.compress(b'\0' * 300_000_000, 9) + b'\nendstream endobj\nxref\n0 4'),
            'terlalu besar': PDF + b' ' * (5 * 1024 * 1024)}
        for name, content in bad.items():
            with self.assertRaises(UserError, msg=name):
                self.request._add_file('identity', 'ktp.pdf', content)
        self.assertFalse(self.request.evidence_ids)

    def test_photo_location_is_removed(self):
        out, exif = io.BytesIO(), Image.Exif()
        exif[0x010F] = 'KAMERA-RAHASIA'
        Image.new('RGB', (30, 30)).save(out, 'JPEG', exif=exif)
        self.assertIn(b'KAMERA-RAHASIA', out.getvalue())
        self.request._add_file('identity', 'foto.jpg', out.getvalue())
        self.assertNotIn(b'KAMERA-RAHASIA', self.request.evidence_ids._open())

    def test_new_file_replaces_the_old_draft_file(self):
        self.request._add_file('identity', 'satu.pdf', PDF)
        self.request._add_file('identity', 'dua.png', picture())
        self.assertEqual(self.request.evidence_ids.mapped('name'), ['dua.png'])

    def test_transfer_proof_is_used_once(self):
        self.request._add_file('transfer', 'bukti.png', picture())
        with self.assertRaises(UserError):
            self._draft(self.contact_b)._add_file('transfer', 'nama lain.png', picture())
        self.request._portal_cancel()
        self._draft(self.contact_b)._add_file('transfer', 'nama lain.png', picture())

    def test_opening_is_for_finance_and_recorded(self):
        self.request._add_file('identity', 'ktp.pdf', PDF)
        evidence = self.request.evidence_ids
        with self.assertRaises(AccessError):
            evidence.with_user(self.seller).read(['name'])
        with self.assertRaises(AccessError):
            evidence.with_user(self.staff).read(['sealed'])
        with self.assertRaises(AccessError):
            evidence.with_user(self.manager).unlink()

    def test_files_disappear_after_the_retention_period(self):
        self._files(self.request, 'transfer', 'account', 'identity')
        self._send(self.request)
        self.request._portal_cancel()
        evidence = self.request.evidence_ids
        self.Request._cron_purge()
        self.assertTrue(all(evidence.sudo().mapped(lambda e: bool(e.sealed))))
        self.request.sudo().closed_at -= timedelta(days=91)
        self.Request._cron_purge()
        self.assertFalse(any(evidence.sudo().mapped(lambda e: bool(e.sealed))))
        self.assertTrue(all(evidence.mapped('sha256')) and all(evidence.mapped('purged_at')))
        with self.assertRaises(UserError):
            evidence[0]._open()

    def test_permanent_trail_holds_no_personal_data(self):
        self.request._add_file('identity', '3174010101010001 Budi.pdf', PDF)
        self._files(self.request, 'transfer', 'account')
        self._send(self.request)
        self.request.evidence_ids.with_user(self.checker).action_accept()
        self.request.evidence_ids[:1].with_user(self.staff).action_open()
        self.request.with_user(self.staff).action_show_account()
        self.request._portal_cancel()
        self.request.sudo().closed_at -= timedelta(days=91)
        self.Request._cron_purge()
        self.env.flush_all()
        self.env.cr.execute('SELECT string_agg(e::text, chr(10)) FROM clickerp_money_event e')
        trail = self.env.cr.fetchone()[0]
        self.assertIn('evidence_purged', trail)
        for secret in ('3174010101010001', '5556667778', 'dana@andalan.example'):
            self.assertNotIn(secret, trail)
        self.assertNotIn('3174010101010001', ' '.join(self.request.evidence_ids.mapped('name')))

    def test_abandoned_draft_is_cleaned(self):
        self.request._add_file('identity', 'ktp.pdf', PDF)
        self.env.cr.execute("UPDATE clickerp_refund_request SET write_date = write_date - interval '8 days'")
        self.env.invalidate_all()
        self.Request._cron_purge()
        self.assertEqual(self.request.state, 'cancelled')
        self.assertFalse(self.request.evidence_ids)
