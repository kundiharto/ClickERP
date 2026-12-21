from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestSupplierVerification(SourcingCommon):

    def _profile(self):
        return self.env['pi.supplier.profile'].with_user(self.buyer).create({'partner_id': self.supplier.id})

    def _pass_all_items(self, verification, who=None):
        for item in verification.item_ids:
            item.with_user(who or self.buyer).write({'result': 'passed', 'evidence': 'Dokumen diperiksa'})

    def test_supplier_approval_flow(self):
        profile = self._profile()
        self.assertEqual(profile.state, 'draft')
        profile.action_start_review()
        verification = profile.verification_ids
        self.assertEqual((profile.state, verification.kind, len(verification.item_ids)), ('under_review', 'supplier', 5))
        with self.assertRaisesRegex(UserError, 'Verifikasi pemasok belum lulus'):
            profile.action_submit_approval()
        with self.assertRaisesRegex(UserError, 'belum diperiksa'):
            verification.with_user(self.buyer).action_pass()
        self._pass_all_items(verification)
        verification.with_user(self.buyer).action_pass()
        self.assertEqual(profile.latest_verification_result, 'passed')
        profile.with_user(self.buyer).action_submit_approval()
        request = profile.approval_request_id
        self.assertNotIn(self.buyer, request.approver_ids.user_id)
        self.assertIn(self.manager, request.approver_ids.user_id)
        request.with_user(self.manager).action_approve()
        self.assertEqual((profile.state, profile.approved_by), ('approved', self.manager))
        self.assertTrue(self.env['pi.decision'].search([('decision_type', '=', 'supplier_approval'), ('subject_id', '=', profile.id)]))
        # tertutup untuk pemutus yang salah
        with self.assertRaises((AccessError, UserError)):
            profile.with_user(self.tech).action_suspend()
        profile.state_reason = False
        with self.assertRaisesRegex(UserError, 'Alasan'):
            profile.with_user(self.buyer).action_suspend()
        profile.with_user(self.buyer).with_context(pi_reason='Barang palsu ditemukan').action_suspend()
        self.assertEqual(profile.state, 'suspended')

    def test_mandatory_failed_item_blocks_pass_and_fail_rejects_supplier(self):
        profile = self._profile()
        profile.action_start_review()
        verification = profile.verification_ids
        self._pass_all_items(verification)
        verification.item_ids[1].with_user(self.buyer).result = 'failed'
        with self.assertRaisesRegex(UserError, 'tidak sesuai'):
            verification.with_user(self.buyer).action_pass()
        with self.assertRaisesRegex(UserError, 'catatan'):
            verification.with_user(self.buyer).action_pass_conditional()
        verification.action_fail()
        self.assertEqual(verification.result, 'failed')
        self.process_events()
        self.assertEqual(profile.state, 'rejected')
        with self.assertRaises(UserError):
            verification.item_ids[0].with_user(self.buyer).result = 'passed'

    def test_decision_group_depends_on_kind(self):
        profile = self._profile()
        profile.action_start_review()
        verification = profile.verification_ids
        self._pass_all_items(verification)
        with self.assertRaises(AccessError):
            verification.with_user(self.tech).action_pass()
        product = self.make_product('Alat Evaluasi')
        commercial = self.env['pi.verification'].with_user(self.buyer).create({'kind': 'commercial', 'product_tmpl_id': product.id})
        self.assertEqual(len(commercial.item_ids), 4)
        with self.assertRaises(AccessError):
            commercial.with_user(self.buyer).action_pass()   # evaluasi komersial diputuskan Finance

    def test_technical_verification_and_r03_ignore_other_kinds(self):
        product = self.make_product('Alat R03')
        self.make_version(product, approve=True)
        failed = self.env['pi.verification'].with_user(self.buyer).create({'kind': 'commercial', 'product_tmpl_id': product.id})
        failed.with_user(self.finance).action_fail()
        result = self.evaluate(product)
        self.assertIn('R03', self.codes(result), 'evaluasi komersial tidak dihitung sebagai verifikasi teknis')
        self.verify(product)
        self.assertNotIn('R03', self.codes(self.evaluate(product)))

    def test_failed_commercial_evaluation_blocks_product_approval(self):
        product = self.env['product.template'].with_context(default_pi_state='candidate').create({'name': 'Kandidat Komersial', 'pi_brand': 'X', 'pi_model': 'Y'})
        product.with_user(self.buyer).action_pi_submit_review()
        self.verify(product)
        evaluation = self.env['pi.verification'].with_user(self.buyer).create({'kind': 'commercial', 'product_tmpl_id': product.id})
        evaluation.with_user(self.finance).action_fail()
        with self.assertRaisesRegex(UserError, 'Evaluasi komersial'):
            product.with_user(self.admin_product).action_pi_approve()
        evaluation2 = self.env['pi.verification'].with_user(self.buyer).create({'kind': 'commercial', 'product_tmpl_id': product.id})
        for item in evaluation2.item_ids:
            item.with_user(self.finance).result = 'passed'
        evaluation2.with_user(self.finance).action_pass()
        product.with_user(self.admin_product).action_pi_approve()
        self.assertEqual(product.pi_state, 'approved')

    def test_new_supplier_duplicate_is_detected(self):
        twin = self.env['res.partner'].create({'name': 'PT Sumber Alat Jaya Tbk', 'is_company': True})
        profile = self.env['pi.supplier.profile'].with_user(self.buyer).create({'partner_id': twin.id})
        self.assertIn('Sumber Alat Jaya', profile.duplicate_note or '')

    def test_profile_unique_per_company_and_quotation_flags_unapproved(self):
        self._profile()
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.cr.savepoint():
            self._profile()
        quotation = self.make_quotation()
        self.assertEqual(quotation.supplier_state, 'draft')
        self.assertIn('belum berstatus Disetujui', quotation.warning_text)
