from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_tools import run_tool


@tagged('post_install', '-at_install', 'clickerp_ai_native')
class TestAgent(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env['res.partner'])
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Agen'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Agen', 'type': 'service', 'list_price': 10000, 'invoice_policy': 'order'})
        cls.sales_user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Layanan Penjualan', 'login': 'svc_sales', 'group_ids': [(6, 0, [cls.env.ref('sales_team.group_sale_salesman_all_leads').id])]})
        cls.noacc_user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Layanan Kosong', 'login': 'svc_none', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})

    def _quote(self, price, partner=None, qty=1):
        return self.env['sale.order'].create({'partner_id': (partner or self.customer).id, 'order_line': [(0, 0, {
            'product_id': self.product.id, 'product_uom_qty': qty, 'price_unit': price, 'tax_ids': [(5,)]})]})

    def _policy(self, mode='propose', **kw):
        vals = {'name': 'Konfirmasi kecil', 'code': 'confirm_small_quotations', 'mode': mode, 'max_amount': 500000, 'max_records': 10,
                'daily_cap': 20, 'owner_id': self.env.uid, 'service_user_id': self.sales_user.id}
        vals.update(kw)
        return self.env['clickerp.agent.policy'].create(vals)

    # ---------------------------------------------------------------- paket tindakan (chat)
    def test_01_plan_single_approval_executes_all_in_one_transaction(self):
        a, b = self._quote(100000), self._quote(200000)
        conv = self.env['clickerp.ai.conversation'].create({})
        text, err = run_tool(self.env, conv, 'propose_plan', {'title': 'Konfirmasi', 'reason': 'uji', 'steps': [
            {'kind': 'method', 'model': 'sale.order', 'ids': [a.id], 'method': 'action_confirm', 'reason': 'x'},
            {'kind': 'method', 'model': 'sale.order', 'ids': [b.id], 'method': 'action_confirm', 'reason': 'y'}]}, 'tu1')
        self.assertFalse(err, text)
        plan = self.env['clickerp.ai.action'].search([('conversation_id', '=', conv.id), ('kind', '=', 'plan')])
        self.assertEqual((plan.state, len(plan.steps)), ('pending', 2))
        self.assertEqual(a.state, 'draft')
        plan.action_approve()
        self.assertEqual(plan.state, 'done', plan.result)
        self.assertEqual((a.state, b.state), ('sale', 'sale'))

    def test_02_plan_failure_rolls_back_everything(self):
        a, bad = self._quote(100000), self._quote(200000)
        bad.action_cancel()
        conv = self.env['clickerp.ai.conversation'].create({})
        self.env['clickerp.ai.action'].create({
            'conversation_id': conv.id, 'user_id': self.env.uid, 'kind': 'plan', 'model': 'paket', 'summary': 'uji gagal',
            'steps': [{'kind': 'method', 'model': 'sale.order', 'res_ids': [a.id], 'method': 'action_confirm'},
                      {'kind': 'method', 'model': 'sale.order', 'res_ids': [bad.id], 'method': 'action_confirm'}]})
        plan = self.env['clickerp.ai.action'].search([('conversation_id', '=', conv.id)])
        plan.action_approve()
        self.assertEqual(plan.state, 'failed')
        self.assertEqual(a.state, 'draft', 'langkah pertama harus ikut dibatalkan')

    def test_03_plan_validation_rejects_bad_steps(self):
        a = self._quote(1)
        conv = self.env['clickerp.ai.conversation'].create({})
        for steps in ([], [{'kind': 'method', 'model': 'sale.order', 'ids': [a.id], 'method': 'unlink'}],
                      [{'kind': 'method', 'model': 'res.users', 'ids': [1], 'method': 'action_confirm'}],
                      [{'kind': 'delete', 'model': 'sale.order', 'ids': [a.id]}]):
            _t, err = run_tool(self.env, conv, 'propose_plan', {'title': 't', 'reason': 'r', 'steps': steps}, 'x')
            self.assertTrue(err, steps)
        self.assertFalse(self.env['clickerp.ai.action'].search([('conversation_id', '=', conv.id)]))

    def test_04_undo_plan_reverses_confirmation(self):
        a = self._quote(100000)
        conv = self.env['clickerp.ai.conversation'].create({})
        plan = self.env['clickerp.ai.action'].create({
            'conversation_id': conv.id, 'user_id': self.env.uid, 'kind': 'plan', 'model': 'paket', 'summary': 'u',
            'steps': [{'kind': 'method', 'model': 'sale.order', 'res_ids': [a.id], 'method': 'action_confirm'}]})
        plan.action_approve()
        self.assertEqual(a.state, 'sale')
        plan.action_undo_plan()
        self.assertEqual(a.state, 'cancel')
        self.assertTrue(plan.undone)
        with self.assertRaises(UserError):
            plan.action_undo_plan()

    def test_05_only_owner_approves_plan(self):
        conv = self.env['clickerp.ai.conversation'].create({})
        plan = self.env['clickerp.ai.action'].create({'conversation_id': conv.id, 'user_id': self.env.uid, 'kind': 'plan', 'model': 'paket',
                                                      'summary': 'u', 'steps': []})
        with self.assertRaises(AccessError):
            plan.with_user(self.sales_user).action_approve()

    # ---------------------------------------------------------------- kebijakan agen
    def test_10_propose_mode_creates_one_pending_plan(self):
        small = self._quote(100000)
        self._quote(900000)
        policy = self._policy('propose')
        policy.run()
        plan = self.env['clickerp.ai.action'].search([('policy_id', '=', policy.id)])
        self.assertEqual(len(plan), 1)
        ids = [s['res_ids'][0] for s in plan.steps]
        self.assertIn(small.id, ids)
        policy.run()
        self.assertEqual(self.env['clickerp.ai.action'].search_count([('policy_id', '=', policy.id)]), 1, 'tidak menumpuk paket')
        self.assertEqual(small.state, 'draft')

    def test_11_auto_mode_blocked_until_global_switch(self):
        small = self._quote(100000)
        policy = self._policy('auto')
        policy.run()
        self.assertEqual(small.state, 'draft')
        self.assertIn('dimatikan', policy.last_result)

    def test_12_auto_mode_executes_within_limits_as_service_user(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_agent.auto_enabled', True)
        small, big = self._quote(100000), self._quote(900000)
        debtor = self.env['res.partner'].create({'name': 'Penunggak'})
        inv = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': debtor.id, 'invoice_date': self.today - timedelta(days=60),
                                               'invoice_date_due': self.today - timedelta(days=30),
                                               'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': 1000, 'tax_ids': [(5,)]})]})
        inv.action_post()
        blocked = self._quote(50000, debtor)
        policy = self._policy('auto')
        policy.run()
        self.assertEqual(small.state, 'sale')
        self.assertEqual(big.state, 'draft', 'di atas batas nominal')
        self.assertEqual(blocked.state, 'draft', 'pelanggan menunggak')
        action = self.env['clickerp.ai.action'].search([('policy_id', '=', policy.id), ('auto_run', '=', True)])
        self.assertEqual(action.state, 'done')
        log = self.env['clickerp.ai.log'].search([('kind', '=', 'agent_auto')], limit=1)
        self.assertIn(small.name, log.detail_html, 'administrator melihat dokumen yang diubah agen')
        action.action_undo_plan()
        self.assertEqual(small.state, 'cancel')

    def test_13_auto_mode_respects_record_limits_and_daily_cap(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_agent.auto_enabled', True)
        quotes = [self._quote(10000 + i) for i in range(5)]
        policy = self._policy('auto', max_records=2, daily_cap=3)
        policy.run()
        self.assertEqual(len([q for q in quotes if q.state == 'sale']), 2)
        policy.run()
        self.assertEqual(len([q for q in quotes if q.state == 'sale']), 3, 'batas harian 3')
        policy.run()
        self.assertEqual(len([q for q in quotes if q.state == 'sale']), 3)
        self.assertIn('Batas harian', policy.last_result)

    def test_13b_held_quotation_is_skipped(self):
        if 'quote_hold_note' not in self.env['sale.order']._fields:
            self.skipTest('modul Penawaran tidak terpasang')
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_agent.auto_enabled', True)
        held, fine = self._quote(9000), self._quote(20000)
        self._policy('auto', max_records=1).run()
        self.assertEqual((held.state, fine.state), ('draft', 'sale'), 'yang tertahan tidak memakan jatah')

    def test_14_service_user_without_rights_cannot_act(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_agent.auto_enabled', True)
        small = self._quote(100000)
        policy = self._policy('auto', service_user_id=self.noacc_user.id)
        policy.run()
        self.assertEqual(small.state, 'draft')

    def test_15_service_user_validation(self):
        with self.assertRaises(ValidationError):
            self._policy('auto', service_user_id=self.env.ref('base.user_admin').id)
        with self.assertRaises(ValidationError):
            self._policy('auto', service_user_id=False)
        with self.assertRaises(ValidationError):
            self._policy('propose', max_records=0)

    def test_16_vendor_bills_playbook_skips_duplicates(self):
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_agent.auto_enabled', True)
        acct = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Layanan Akuntansi', 'login': 'svc_acc', 'group_ids': [(6, 0, [self.env.ref('account.group_account_invoice').id])]})
        vendor = self.env['res.partner'].create({'name': 'Vendor Agen'})

        def bill(amount, ref):
            return self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': vendor.id, 'invoice_date': self.today, 'ref': ref,
                                                    'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        clean, dup1, dup2, big = bill(111000, 'c'), bill(222000, 'd1'), bill(222000, 'd2'), bill(9000000, 'big')
        policy = self.env['clickerp.agent.policy'].create({'name': 'Bersih', 'code': 'post_clean_vendor_bills', 'mode': 'auto', 'max_amount': 1000000,
                                                           'owner_id': self.env.uid, 'service_user_id': acct.id})
        policy.run()
        self.assertEqual(clean.state, 'posted')
        self.assertEqual((dup1.state, dup2.state, big.state), ('draft', 'draft', 'draft'))

    def test_17_preview_changes_nothing_and_off_mode_idle(self):
        small = self._quote(100000)
        policy = self._policy('off')
        policy.run()
        policy.action_preview()
        self.assertEqual(small.state, 'draft')
        self.assertFalse(self.env['clickerp.ai.action'].search([('policy_id', '=', policy.id)]))

    def test_18_policy_access(self):
        policy = self._policy('off')
        plain = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Biasa', 'login': 'plain_agent', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            policy.with_user(plain).read(['name'])
