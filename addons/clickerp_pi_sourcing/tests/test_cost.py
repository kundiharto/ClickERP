from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestCost(SourcingCommon):

    def _full_import(self, fx=16000.0):
        analysis = self.make_analysis(qty=10.0, fx=fx, quotation=self.make_quotation(price=100.0, verify=True))
        add = lambda **kw: self.add_component(analysis, **kw)  # noqa: E731
        add(kind='freight', basis='fixed', amount=200.0, currency_id=self.fcy.id)
        add(kind='insurance', basis='pct_goods', rate_pct=0.5)
        add(kind='duty', basis='pct_cif', rate_pct=5.0)
        add(kind='vat_import', basis='pct_import_value', rate_pct=11.0)
        add(kind='pph22', basis='pct_import_value', rate_pct=2.5)
        add(kind='handling', basis='fixed', amount=500000.0)
        return analysis

    def test_landed_cost_is_deterministic(self):
        a = self._full_import()
        self.assertEqual(a.goods_value, 16000000.0)
        self.assertEqual(a.cif_value, 19280000.0)       # + freight 3.200.000 + asuransi 80.000
        self.assertEqual(a.import_value, 20244000.0)    # + bea masuk 5% CIF = 964.000
        self.assertEqual(a.landed_total, 20744000.0)    # barang + freight + asuransi + bea + biaya lokal (PPN & PPh 22 dapat dikreditkan)
        self.assertEqual(a.landed_per_unit, 2074400.0)
        self.assertEqual(a.cash_total, 23476940.0)      # + PPN 2.226.840 + PPh 22 506.100
        self.assertEqual(a.detail_level, 'import')
        self.assertEqual(a.assumption_count, 6)
        vat = a.component_ids.filtered(lambda c: c.kind == 'vat_import')
        self.assertEqual((vat.amount_company, vat.include_in_cost), (2226840.0, False))

    def test_fx_change_recomputes_deterministically(self):
        a = self._full_import(fx=16000.0)
        before = a.landed_per_unit
        a.with_user(self.buyer).fx_rate = 17000.0
        self.assertEqual(a.goods_value, 17000000.0)
        self.assertEqual(a.cif_value, 17000000.0 + 3400000.0 + 85000.0)
        self.assertNotEqual(a.landed_per_unit, before)
        a.with_user(self.buyer).fx_rate = 16000.0
        self.assertEqual(a.landed_per_unit, before, 'kembali ke kurs semula memberi angka semula')

    def test_basic_level_is_price_times_fx(self):
        a = self.make_analysis(qty=4.0, fx=15000.0, quotation=self.make_quotation(price=50.0, verify=True))
        self.assertEqual((a.detail_level, a.landed_total, a.landed_per_unit, a.cash_total), ('basic', 3000000.0, 750000.0, 3000000.0))

    def test_fx_from_odoo_rate_table_and_missing_rate_warning(self):
        a = self.env['pi.cost.analysis'].with_user(self.buyer).create({
            'quotation_line_id': self.make_quotation(verify=True).line_ids.id, 'fx_mode': 'odoo', 'fx_date': self.today})
        self.assertAlmostEqual(a.fx_rate, 16000.0, places=2)
        self.assertFalse(a.fx_warning)
        self.env['res.currency.rate'].create({'currency_id': self.fcy.id, 'name': self.today + timedelta(days=5),
                                              'inverse_company_rate': 16800.0, 'company_id': self.company.id})
        a.fx_date = self.today + timedelta(days=6)
        self.assertAlmostEqual(a.fx_rate, 16800.0, places=2)
        a.fx_date = self.today - timedelta(days=400)
        self.assertTrue(a.fx_warning)
        with self.assertRaisesRegex(UserError, 'belum punya kurs'):
            a.action_submit()

    def test_manual_fx_needs_reason(self):
        a = self.make_analysis(quotation=self.make_quotation(verify=True), fx_manual_reason=False)
        with self.assertRaisesRegex(UserError, 'alasan'):
            a.action_submit()

    def test_component_basis_rules(self):
        a = self.make_analysis(quotation=self.make_quotation(verify=True))
        with self.assertRaises(ValidationError):
            self.add_component(a, kind='freight', basis='pct_cif', rate_pct=1.0)
        with self.assertRaises(ValidationError):
            self.add_component(a, kind='duty', basis='pct_import_value', rate_pct=1.0)

    def test_approval_by_finance_and_lock(self):
        a = self.make_analysis(quotation=self.make_quotation(verify=True))
        self.add_component(a, kind='freight', basis='fixed', amount=100.0, currency_id=self.fcy.id)
        a.action_submit()
        self.assertEqual(a.state, 'in_review')
        self.assertTrue(a.validity_status in ('valid', 'expiring'))
        with self.assertRaisesRegex(UserError, 'terkunci'):
            a.with_user(self.buyer).qty = 99.0
        with self.assertRaisesRegex(UserError, 'terkunci'):
            self.add_component(a, kind='other', basis='fixed', amount=1.0)
        with self.assertRaises(AccessError):
            a.with_user(self.sales).action_submit()
        a.approval_request_id.with_user(self.finance).action_approve()
        self.assertEqual((a.state, a.approved_by), ('approved', self.finance))
        decision = self.env['pi.decision'].search([('decision_type', '=', 'cost_approval'), ('subject_id', '=', a.id)])
        self.assertEqual(decision.outcome, 'approved')

    def test_requester_cannot_approve_own_submission(self):
        finance_buyer = self.env['res.users'].create({'name': 'fb', 'login': 'src_fb', 'email': 'fb@example.com', 'company_id': self.company.id,
                                                      'company_ids': [(6, 0, self.company.ids)],
                                                      'group_ids': [(6, 0, [self.env.ref(g).id for g in (
                                                          'base.group_user', 'clickerp_pi_core.group_pi_finance', 'clickerp_pi_core.group_pi_purchasing')])]})
        a = self.make_analysis(quotation=self.make_quotation(verify=True))
        a.with_user(finance_buyer).action_submit()
        self.assertNotIn(finance_buyer, a.approval_request_id.approver_ids.user_id)

    def test_bridge_to_version_and_cost_before_price(self):
        a = self.make_analysis(quotation=self.make_quotation(price=100.0, verify=True))
        wizard = self.env['pi.cost.to.version'].with_user(self.buyer).create({
            'analysis_id': a.id, 'currency_id': self.company.currency_id.id, 'selling_price': 5000000.0,
            'valid_until_date': self.today + timedelta(days=20)})
        with self.assertRaisesRegex(UserError, 'belum disetujui Finance'):
            wizard.action_create()
        a.action_submit()
        a.approval_request_id.with_user(self.finance).action_approve()
        version = self.env['pi.offer.version'].browse(wizard.action_create()['res_id'])
        self.assertEqual((version.state, version.purchase_cost, version.cost_analysis_id), ('draft', a.landed_per_unit, a))
        self.assertEqual(version.supplier_id, self.supplier)
        kinds = set(version.validity_ids.filtered('is_current').mapped('kind'))
        self.assertEqual(kinds, {'supplier_quotation', 'purchase_cost', 'lead_time'})
        # Biaya dulu, baru Harga: versi dengan analisis belum disetujui tidak boleh diajukan
        other = self.make_analysis(quotation=self.make_quotation(price=90.0, verify=True, supplier_reference='LAIN'))
        draft = version.copy({'valid_until_date': self.today + timedelta(days=10)})
        internal(draft.sudo()).write({'cost_analysis_id': other.id})
        with self.assertRaisesRegex(UserError, 'belum disetujui Finance'):
            draft.with_user(self.buyer).action_submit()

    def test_sod_cost_approver_cannot_approve_same_version_price(self):
        a = self.make_analysis(quotation=self.make_quotation(price=100.0, verify=True))
        a.action_submit()
        a.approval_request_id.with_user(self.finance_pricer).action_approve()
        version = self.env['pi.offer.version'].browse(self.env['pi.cost.to.version'].with_user(self.buyer).create({
            'analysis_id': a.id, 'currency_id': self.company.currency_id.id, 'selling_price': 5000000.0,
            'valid_until_date': self.today + timedelta(days=20)}).action_create()['res_id'])
        version.with_user(self.buyer).action_submit()
        with self.assertRaisesRegex(UserError, 'pemisahan tugas'):
            version.approval_request_id.with_user(self.finance_pricer).action_approve()
        self.assertEqual(version.state, 'in_review')
        version.approval_request_id.with_user(self.pricer).action_approve()
        self.assertIn(version.state, ('approved', 'active'))

    def test_sod_threshold_parameter(self):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi_sourcing.sod_min_amount', '99999999')
        a = self.make_analysis(quotation=self.make_quotation(price=100.0, verify=True))
        a.action_submit()
        a.approval_request_id.with_user(self.finance_pricer).action_approve()
        version = self.env['pi.offer.version'].browse(self.env['pi.cost.to.version'].with_user(self.buyer).create({
            'analysis_id': a.id, 'currency_id': self.company.currency_id.id, 'selling_price': 5000000.0,
            'valid_until_date': self.today + timedelta(days=20)}).action_create()['res_id'])
        version.with_user(self.buyer).action_submit()
        version.approval_request_id.with_user(self.finance_pricer).action_approve()
        self.assertIn(version.state, ('approved', 'active'), 'di bawah batas nilai, pemisahan tugas tidak berlaku')

    def test_changed_basis_blocks_new_versions_and_requests_revalidation(self):
        a = self.approved_analysis(quotation=self.make_quotation(price=100.0, verify=True))
        version = self.env['pi.offer.version'].browse(self.env['pi.cost.to.version'].with_user(self.buyer).create({
            'analysis_id': a.id, 'currency_id': self.company.currency_id.id, 'selling_price': 9000000.0,
            'valid_until_date': self.today + timedelta(days=20)}).action_create()['res_id'])
        version.with_user(self.buyer).action_submit()
        version.approval_request_id.with_user(self.pricer).action_approve()
        # harga kutipan naik → analisis ditandai, versi (disetujui/aktif) diminta revalidasi
        quotation = a.quotation_id
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(quotation.with_user(self.buyer).action_revise()['res_id'])
        revision.line_ids.unit_price = 130.0
        revision.action_verify()
        self.process_events()
        self.assertTrue(a.basis_changed)
        task = self.env['project.task'].search([('pi_origin_model', '=', 'pi.offer.version'), ('pi_origin_id', '=', version.id)])
        self.assertTrue(task, 'revalidasi diminta untuk versi yang memakai biaya lama')
        draft = version.copy({'valid_until_date': self.today + timedelta(days=10)})
        internal(draft.sudo()).write({'cost_analysis_id': a.id})
        with self.assertRaisesRegex(UserError, 'Dasar biaya'):
            draft.with_user(self.buyer).action_submit()

    def test_withdrawn_quotation_revokes_version_quotation_validity(self):
        a = self.approved_analysis(quotation=self.make_quotation(price=100.0, verify=True))
        version = self.env['pi.offer.version'].browse(self.env['pi.cost.to.version'].with_user(self.buyer).create({
            'analysis_id': a.id, 'currency_id': self.company.currency_id.id, 'selling_price': 9000000.0,
            'valid_until_date': self.today + timedelta(days=20)}).action_create()['res_id'])
        version.with_user(self.buyer).action_submit()
        version.approval_request_id.with_user(self.pricer).action_approve()
        quotation = a.quotation_id
        quotation = quotation.with_user(self.buyer)
        quotation.withdraw_reason = 'Pemasok menarik harga'
        quotation.action_withdraw()
        validity = version.validity_ids.filtered(lambda v: v.kind == 'supplier_quotation')
        self.assertTrue(validity.revoked_at, 'R07 melihat kutipan pemasok dicabut')
        self.assertEqual(validity._status_at(self.env.cr.now()), 'revoked')

    def test_fx_drift_cron_flags_basis(self):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi_sourcing.fx_drift_pct', '5')
        quotation = self.make_quotation(verify=True)
        a = self.env['pi.cost.analysis'].with_user(self.buyer).create({'quotation_line_id': quotation.line_ids.id, 'fx_mode': 'odoo', 'fx_date': self.today})
        a.action_submit()
        a.approval_request_id.with_user(self.finance).action_approve()
        self.env['res.currency.rate'].create({'currency_id': self.fcy.id, 'name': self.today - timedelta(days=1), 'inverse_company_rate': 18000.0, 'company_id': self.company.id})  # Odoo memakai kurs bertanggal SEBELUM tanggal acuan
        self.assertGreater(a.fx_drift_pct, 5.0)
        self.env['pi.cost.analysis']._cron_check_fx_drift()
        self.process_events()
        self.assertTrue(a.basis_changed)
