from odoo.tests import tagged

from .common import DossierCommon


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestDossier(DossierCommon):

    def parts(self, product):
        return {p['code']: p for p in self.env['pi.dossier.service'].compute(product)[product.id]['parts']}

    def test_score_follows_content(self):
        product = self.make_air_product(pi_part_number='0560-4251')
        base = product.pi_dossier_score
        self.assertEqual(self.parts(product)['specs']['earned'], 0)
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.assertGreater(product.pi_dossier_score, base)
        before = product.pi_dossier_score
        self.spec(product, self.attr_probe, value_enum='Baling-baling')
        self.assertGreater(product.pi_dossier_score, before)
        self.assertEqual(self.parts(product)['specs']['earned'], 35, 'dua atribut inti kategori terisi semua')
        self.env['pi.product.application'].with_user(self.buyer).create({'product_tmpl_id': product.id, 'name': 'Saluran HVAC'})
        self.env['pi.product.faq'].with_user(self.buyer).create({'product_tmpl_id': product.id, 'question': 'Apakah tahan air?', 'answer': 'IP65'})
        self.assertEqual(self.parts(product)['knowledge']['earned'], 10)

    def test_verification_part_counts_verified_share(self):
        product = self.make_air_product()
        s1 = self.spec(product, self.attr_speed, value_min=1, value_max=5)
        self.spec(product, self.attr_probe, value_enum='Pitot')
        self.assertEqual(self.parts(product)['verification']['earned'], 0)
        s1.with_user(self.tech).action_verify()
        self.assertEqual(self.parts(product)['verification']['earned'], 5)

    def test_score_is_between_0_and_100_and_causes_are_listed(self):
        product = self.make_product('Kosong', pi_brand=False, pi_model=False, description_sale=False)
        data = self.env['pi.dossier.service'].compute(product)[product.id]
        self.assertTrue(0 <= data['score'] <= 100)
        self.assertTrue(data['causes'] and all(p['missing'] for p in data['causes']))
        self.assertLessEqual(len(data['causes']), 3)

    def test_required_document_lowers_score_and_blocks_r10_until_valid(self):
        product, _version = self.ready()
        doc_type = self.env.ref('clickerp_pi_dossier.doctype_calibration')
        doc_type.required = True
        self.assertIn('R10', self.codes(self.evaluate(product)))
        self.assertEqual(self.parts(product)['documents']['earned'], 0)
        doc = self.make_doc(product, doc_type)
        self.assertIn('R10', self.codes(self.evaluate(product)), 'dokumen tanpa masa berlaku belum cukup')
        validity = self.set_doc_validity(doc, 100)
        self.assertNotIn('R10', self.codes(self.evaluate(product)))
        self.assertEqual(self.parts(product)['documents']['earned'], 20)
        self.shift_doc(validity, -10)
        self.assertIn('R10', self.codes(self.evaluate(product)), 'dokumen wajib kedaluwarsa memengaruhi R10')
        self.assertEqual(self.parts(product)['documents']['earned'], 0)

    def shift_doc(self, validity, end_days):
        from datetime import timedelta
        from odoo.addons.clickerp_pi_core.models.util import internal
        internal(validity).write({'valid_from': self.now - timedelta(days=200), 'valid_until': self.now + timedelta(days=end_days)})

    def test_document_wizard_sets_and_renews_validity(self):
        from datetime import timedelta
        product = self.make_air_product()
        doc = self.make_doc(product, self.env.ref('clickerp_pi_dossier.doctype_calibration'))
        wizard = self.env['pi.document.validity.wizard'].with_user(self.buyer).create({'document_id': doc.id, 'end_date': (self.now + timedelta(days=60)).date()})
        wizard.action_apply()
        current = self.env['pi.validity'].search([('target_model', '=', doc._name), ('target_id', '=', doc.id), ('is_current', '=', True)])
        self.assertEqual(len(current), 1)
        wizard2 = self.env['pi.document.validity.wizard'].with_user(self.buyer).create({'document_id': doc.id, 'end_date': (self.now + timedelta(days=200)).date()})
        wizard2.action_apply()
        current2 = self.env['pi.validity'].search([('target_model', '=', doc._name), ('target_id', '=', doc.id), ('is_current', '=', True)])
        self.assertEqual(len(current2), 1)
        self.assertNotEqual(current, current2, 'perpanjangan membuat catatan baru (rantai riwayat)')

    def test_r15_core_specs_is_opt_in(self):
        product, _version = self.ready()
        product.write({'categ_id': self.categ_air.id})
        self.assertNotIn('R15', self.codes(self.evaluate(product)), 'bawaan mati (DK-23)')
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_pi.dossier_enforce_core_specs', True)
        result = self.evaluate(product)
        self.assertIn('R15', self.codes(result))
        self.assertIn('Rentang kecepatan udara', ' '.join(r['message'] for r in result['reasons']))
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.spec(product, self.attr_probe, value_enum='Pitot')
        self.assertNotIn('R15', self.codes(self.evaluate(product)))

    def test_cron_refresh_runs(self):
        product = self.make_air_product()
        self.env.cr.execute('UPDATE product_template SET pi_dossier_score = 99 WHERE id = %s', [product.id])
        product.invalidate_recordset()
        self.env['pi.dossier.service']._refresh_all()
        product.invalidate_recordset()
        self.assertLess(product.pi_dossier_score, 99)
