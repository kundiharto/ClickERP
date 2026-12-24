from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CapabilityCommon


@tagged('post_install', '-at_install')
class TestSmartFourEyes(CapabilityCommon):

    def setUp(self):
        super().setUp()
        self.product = self.make_product()

    def log(self, row):
        return self.env['pi.decision'].sudo().search([('decision_type', '=', 'tech_verify'), ('subject_id', '=', row.id), ('subject_model', '=', row._name)], limit=1)

    def system_row(self, source):
        """Baris yang dibuat sistem atas perintah pemeriksa itu sendiri."""
        return internal(self.env['pi.product.capability'].with_user(self.tech)).create({
            'product_tmpl_id': self.product.id, 'parameter_id': self.parameter('temperature').id, 'unit_id': self.unit('celsius').id,
            'range_max': 50, 'data_source': source, 'source_document_ref': 'Datasheet rev. 3, hal. 2'}).with_context(pi_internal=None)

    def test_system_data_needs_one_reviewer(self):
        for source in ('rule_regex', 'ai_extracted', 'file_import'):
            row = self.system_row(source)
            row.with_user(self.tech).action_verify()
            self.assertEqual((row.tech_status, row.verified_by, row.self_verified_override), ('verified', self.tech, False), source)
            self.assertTrue(row.verified_at)
            row.unlink()

    def test_document_reference_is_required(self):
        row = self.cap(self.product, 'temperature', 0, 50)
        with self.assertRaisesRegex(UserError, 'Rujukan Dokumen'):
            row.with_user(self.tech).action_verify()
        with self.assertRaises(UserError):
            self.system_row('rule_regex').with_user(self.admin_product).with_context(pi_internal=None).browse(
                self.cap(self.product, 'relative_humidity', 0, 90).id).action_verify()

    def test_manual_data_needs_someone_else(self):
        row = self.cap(self.product, 'temperature', 0, 50, user=self.tech, source_document_ref='Datasheet hal. 1')
        with self.assertRaisesRegex(UserError, 'rekan lain'):
            row.with_user(self.tech).action_verify()
        with self.assertRaises(AccessError):
            row.with_user(self.buyer).action_verify()
        with self.assertRaises(AccessError):
            row.with_user(self.tech)._pi_self_verify('datasheet')
        colleague = self.tech.copy({'login': 'pi_tech_2', 'name': 'pi_tech_2'})
        row.with_user(colleague).action_verify()
        self.assertEqual((row.tech_status, row.self_verified_override), ('verified', False))

    def test_editing_someone_elses_draft_makes_you_a_maker(self):
        row = self.cap(self.product, 'temperature', 0, 50, source_document_ref='Datasheet hal. 1')
        row.with_user(self.tech).write({'range_max': 60})
        self.assertEqual(row.maker_ids, self.buyer | self.tech)
        with self.assertRaises(UserError):
            row.with_user(self.tech).action_verify()

    def test_editing_system_data_turns_it_manual(self):
        row = self.system_row('rule_regex')
        row.with_user(self.tech).write({'range_max': 70})
        self.assertEqual(row.data_source, 'manual')
        with self.assertRaises(UserError):
            row.with_user(self.tech).action_verify()

    def test_product_admin_verifies_own_data_with_a_reason(self):
        row = self.cap(self.product, 'temperature', 0, 50, user=self.admin_product, source_document_ref='Datasheet hal. 1').with_user(self.admin_product)
        action = row.action_verify()
        self.assertEqual((action['res_model'], row.tech_status), ('pi.self.verify.wizard', 'draft'))
        wizard = self.env['pi.self.verify.wizard'].with_user(self.admin_product).with_context(**action['context']).create({'reason': 'single_team', 'note': 'Baru satu orang'})
        wizard.action_confirm()
        self.assertEqual((row.tech_status, row.self_verified_override, row.self_verify_reason), ('verified', True, 'single_team'))
        log = self.log(row)
        self.assertEqual((log.outcome, log.reason), ('self_verified_override', 'Tim tunggal — Baru satu orang'))
        self.assertIn('"self_verified_override": true', log.evidence_json)

    def test_owner_may_verify_own_data_too(self):
        owner = self.buyer.copy({'login': 'pi_owner', 'name': 'pi_owner', 'group_ids': [(6, 0, [self.env.ref(g).id for g in (
            'base.group_user', 'clickerp_pi_measure.group_pi_self_verify')])]})
        row = self.cap(self.product, 'temperature', 0, 50, user=owner, source_document_ref='Datasheet hal. 1')
        self.assertEqual(row.with_user(owner).action_verify()['res_model'], 'pi.self.verify.wizard')
        row.with_user(owner)._pi_self_verify('urgent_inquiry')
        self.assertEqual((row.tech_status, row.self_verify_reason), ('verified', 'urgent_inquiry'))

    def test_any_change_cancels_verification(self):
        row = self.system_row('rule_regex')
        row.with_user(self.tech).action_verify()
        row.with_user(self.tech).action_confirm_manufacturer()
        self.assertEqual(row.tech_status, 'manufacturer_confirmed')
        row.with_user(self.buyer).write({'range_max': 55})
        self.assertEqual((row.tech_status, row.verified_by.id, row.maker_ids), ('draft', False, self.buyer))

    def test_status_cannot_be_written_directly(self):
        row = self.cap(self.product, 'temperature', 0, 50, tech_status='verified', data_source='rule_regex', verified_by=self.buyer.id)
        self.assertEqual((row.tech_status, row.data_source, row.verified_by.id, row.maker_ids), ('draft', 'manual', False, self.buyer))
        for vals in ({'tech_status': 'verified'}, {'data_source': 'ai_extracted'}, {'maker_ids': [(5,)]}, {'self_verified_override': False}):
            with self.assertRaises(AccessError):
                row.with_user(self.admin_product).write(vals)

    def test_empty_rows_cannot_be_verified(self):
        row = self.cap(self.product, 'temperature', source_document_ref='Datasheet hal. 1')
        with self.assertRaisesRegex(UserError, 'rentang'):
            row.with_user(self.tech).action_verify()
