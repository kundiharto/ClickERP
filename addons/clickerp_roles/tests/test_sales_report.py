from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_sales_marketing_report.tests.common import COST, JUNE, SalesReportCommon


@tagged('post_install', '-at_install', 'clickerp_roles', 'clickerp_sales_report')
class TestSalesReportBridge(SalesReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'force_report_rendering': True})   # PDF sungguhan, bukan HTML pengganti
        cls.env.user.group_ids += cls.env.ref('clickerp_sign.group_sign_user')
        cls.policy.write({'company_code': 'ABC', 'manager_id': cls.leader.id, 'director_id': cls.boss.id})
        cls.full()
        cls.report = cls.env['clickerp.sales.report']._prepare(JUNE)

    def test_01_signature_uses_the_locked_report(self):
        with self.assertRaisesRegex(UserError, 'Kunci periodenya'):
            self.report.action_request_signature()
        self.report.action_lock()
        with self.allow_pdf_render():   # tanpa ini wkhtmltopdf menunggu server yang sedang dikunci tesnya
            action = self.report.action_request_signature()
        self.env.invalidate_all()
        wizard = self.env['clickerp.sign.send.wizard'].browse(action['res_id'])
        self.assertEqual(wizard.line_ids.sorted('order').partner_id, (self.leader | self.boss).partner_id)
        self.assertEqual((wizard.signing_order, wizard.res_model, wizard.res_id), (True, 'clickerp.sales.report', self.report.id))
        self.assertEqual(wizard.template_id.item_ids.mapped('page'), [wizard.template_id.page_count] * 2)
        self.assertFalse(self.env['clickerp.sign.request'].search([('res_model', '=', 'clickerp.sales.report')]), 'belum ada yang terkirim')
        clerk = self.person('staf_sign_uji', 'sales_team.group_sale_salesman', 'clickerp_sign.group_sign_user')
        self.assertFalse(self.env['clickerp.sign.template'].with_user(clerk).search([('id', '=', wizard.template_id.id)]))
        with self.assertRaises(AccessError):
            self.report.with_user(clerk).action_request_signature()
        self.assertTrue(self.env['clickerp.sales.report.log'].search([('action', '=', 'sign')]))

    def test_02_signed_document_has_no_profit(self):
        self.assertTrue(self.env.user.has_group(COST))
        self.report.action_lock()
        snapshot = self.report.sudo().snapshot_ids.filtered(lambda s: s.scope_type == 'org')
        values = self.env['clickerp.sales.report.export']._pdf_values(self.env['clickerp.sales.report.builder']._from_snapshot(snapshot, cost=False)[0], signing=True)
        for word in ('GP', 'Laba Kotor', 'Margin'):
            self.assertNotIn(word, str(values['tables']))

    def test_03_approval_gate_blocks_locking(self):
        self.assertFalse(self.report.approval_needed)
        gate = self.env.ref('clickerp_roles.gate_sales_report').sudo()
        gate.write({'active': True, 'company_id': self.company.id})
        with self.assertRaisesRegex(UserError, 'persetujuan'):
            self.report.action_lock()
        self.assertEqual(self.report.status, 'open_rolling')

    def test_04_roles(self):
        manager = self.person('manajer_uji', 'clickerp_roles.role_sales_manager')
        director = self.person('dirut_uji', 'clickerp_roles.role_director')
        page = self.env['clickerp.sales.report.page'].with_context(allowed_company_ids=self.company.ids)
        params = {'kind': 'month', 'year': 2026, 'number': 6}
        seen, top = page.with_user(manager).get_page('team', params), page.with_user(director).get_page('team', params)
        self.assertEqual((seen['can_export'], seen['can_lock'], top['can_export'], top['can_lock']), (True, False, True, True))
        self.assertNotIn('Perlu hak lihat biaya', str(top))
        self.assertNotIn('Perlu hak lihat biaya', str(seen))

    def test_05_role_holders_can_open_the_document(self):
        """Sign mencocokkan grup yang diberikan langsung; pemegang paket peran tidak boleh tertolak di tengah jalan."""
        self.report.action_lock()
        for role in ('role_director', 'role_sales_manager'):
            user = self.person(f'{role}_sign', f'clickerp_roles.{role}')
            report = self.report.with_user(user).with_context(allowed_company_ids=self.company.ids, force_report_rendering=True)
            with self.allow_pdf_render():
                action = report.action_request_signature()
            self.env.invalidate_all()
            wizard = report.env['clickerp.sign.send.wizard'].browse(action['res_id'])
            self.assertTrue(wizard.template_id.read(['name', 'page_count']))
            request = report.env['clickerp.sign.request'].browse(wizard.action_save_draft()['res_id'])
            self.assertEqual((request.state, len(request.signer_ids)), ('draft', 2))
