import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
from odoo.addons.clickerp_ai.models.ai_tools import TOOL_SPECS, ToolError, run_tool
from odoo.addons.clickerp_studio.models.automation_engine import clean_automation
from odoo.addons.clickerp_studio.models.report_engine import clean_report


def notify_def(tag, **extra):
    d = {'name': f'Uji {tag}', 'model': 'res.partner', 'domain': [['name', 'ilike', tag]],
         'schedule': 'hourly', 'mode': 'once_per_record',
         'actions': [{'type': 'notify', 'message': 'Kontak baru: {display_name}'}]}
    d.update(extra)
    return d


@tagged('post_install', '-at_install', 'clickerp_studio')
class TestStudio(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        groups = [cls.env.ref('base.group_user').id, cls.env.ref('base.group_partner_manager').id]
        cls.plain = cls.env['res.users'].create({'name': 'Polos', 'login': 'plain_studio', 'group_ids': [(6, 0, groups)]})
        cls.other = cls.env['res.users'].create({'name': 'Lain', 'login': 'other_studio', 'group_ids': [(6, 0, groups)]})
        cls.noacc = cls.env['res.users'].create({'name': 'Tanpa Akuntansi', 'login': 'noacc_studio',
                                                 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        cls.Auto = cls.env['clickerp.studio.automation']
        cls.Report = cls.env['clickerp.studio.report']

    def _partners(self, tag, n):
        return self.env['res.partner'].create([{'name': f'{tag} {i}'} for i in range(n)])

    def _auto(self, defn, user=None):
        return self.Auto.with_user(user or self.admin)._create_active(defn)

    def _last_run(self, auto):
        return self.env['clickerp.studio.run'].sudo().search([('automation_id', '=', auto.id)], limit=1)

    # ---------------------------------------------------------------- laporan
    def test_grouped_report_by_month(self):
        partner = self.env['res.partner'].create({'name': 'Pelanggan Lap'})
        product = self.env['product.product'].create({'name': 'Brg Lap', 'list_price': 1000})
        for days in (0, 40):
            self.env['sale.order'].create({
                'partner_id': partner.id, 'date_order': fields.Datetime.now() - timedelta(days=days),
                'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': 1})]})
        rep = self.Report.with_user(self.admin).create_from_definition({
            'name': 'Penjualan per bulan', 'model': 'sale.order', 'groupby': ['date_order:month'],
            'measures': [{'field': 'amount_total', 'op': 'sum'}], 'chart': 'bar'})
        res = rep.run()
        self.assertGreaterEqual(len(res['rows']), 2)
        self.assertRegex(res['rows'][0][0], r'^\d{4}-\d{2}$')
        self.assertEqual(res['rows'], sorted(res['rows'], key=lambda r: r[0]))  # tanggal -> urut kronologis
        self.assertTrue(res['chart'] and len(res['chart']['labels']) == len(res['rows']))
        self.assertEqual(res['columns'][-1]['label'], 'Total')

    def test_list_report_and_csv_injection(self):
        self.env['res.partner'].create({'name': '=HYPERLINK("http://x")', 'email': 'a@b.c'})
        rep = self.Report.with_user(self.admin).create_from_definition({
            'name': 'Daftar kontak', 'model': 'res.partner', 'domain': [['name', 'ilike', 'HYPERLINK']],
            'fields': ['display_name', 'email'], 'limit': 5})
        self.assertEqual(rep.run()['kind'], 'list')
        csv_text = rep.export_csv()
        self.assertIn("'=HYPERLINK", csv_text)
        self.assertNotIn(',=HYPERLINK', csv_text.replace("'=HYPERLINK", ''))

    def test_invalid_report_definitions(self):
        bad = [
            {'name': 'x', 'model': 'tidak.ada'},
            {'name': 'x', 'model': 'res.partner', 'groupby': ['a', 'b', 'c']},
            {'name': 'x', 'model': 'res.partner', 'measures': [{'field': 'name', 'op': 'sum'}]},
            {'name': 'x', 'model': 'res.partner', 'measures': [{'field': 'id', 'op': 'DROP'}]},
            {'name': 'x', 'model': 'res.partner', 'fields': ['display_name'], 'order': 'ngawur desc'},
            {'name': 'x', 'model': 'res.partner', 'chart': 'pie'},
            {'name': 'x', 'model': 'res.users'},
            {'name': '', 'model': 'res.partner'},
            {'name': 'x', 'model': 'res.partner', 'domain': [['name', 'DROP', 'x']]},
        ]
        for d in bad:
            with self.assertRaises(ToolError, msg=str(d)):
                clean_report(self.env(user=self.admin), d)

    def test_report_respects_acl_and_ownership(self):
        with self.assertRaises(ToolError):
            clean_report(self.env(user=self.noacc), {'name': 'x', 'model': 'account.move'})
        rep = self.Report.with_user(self.admin).create_from_definition({'name': 'Milik admin', 'model': 'res.partner'})
        with self.assertRaises(AccessError):
            rep.with_user(self.plain).run()
        self.assertFalse(self.Report.with_user(self.plain).search([('id', '=', rep.id)]))

    def test_report_constraint_blocks_forged_definition(self):
        with self.assertRaises(ValidationError):
            self.Report.with_user(self.admin).create({'name': 'x', 'definition': {'name': 'x', 'model': 'res.users'}})

    def test_group_limit_capped(self):
        clean = clean_report(self.env(user=self.admin), {'name': 'x', 'model': 'res.partner', 'groupby': ['name'], 'limit': 99999})
        self.assertLessEqual(clean['limit'], 50)

    # ---------------------------------------------------------------- AI + persetujuan
    def test_ai_tools_registered_and_prompt_extended(self):
        names = {t['name'] for t in TOOL_SPECS}
        self.assertTrue({'preview_report', 'create_report', 'propose_automation', 'list_studio_items'} <= names)
        conv = self.env['clickerp.ai.conversation'].with_user(self.admin).create({})
        self.assertIn('Studio (laporan', conv._system_prompt())

    def test_ai_create_report_and_preview(self):
        conv = self.env['clickerp.ai.conversation'].with_user(self.admin).create({})
        env = self.env(user=self.admin)
        d = {'name': 'Kontak per negara', 'model': 'res.partner', 'groupby': ['country_id']}
        text, err = run_tool(env, conv, 'preview_report', {'definition': d})
        self.assertFalse(err, text)
        self.assertFalse(self.Report.search([('name', '=', 'Kontak per negara')]))
        text, err = run_tool(env, conv, 'create_report', {'definition': d})
        self.assertFalse(err, text)
        self.assertTrue(self.Report.search([('name', '=', 'Kontak per negara'), ('user_id', '=', self.admin.id)]))
        kinds = self.env['clickerp.ai.log'].sudo().search([('conversation_id', '=', conv.id)]).mapped('kind')
        self.assertIn('studio_report', kinds)

    def test_automation_proposal_inactive_until_approved(self):
        tag = 'ZetaProp'
        conv = self.env['clickerp.ai.conversation'].with_user(self.plain).create({})
        text, err = run_tool(self.env(user=self.plain), conv, 'propose_automation',
                             {'definition': notify_def(tag), 'reason': 'tes'}, 'tu_a')
        self.assertFalse(err, text)
        self.assertIn('Cocok saat ini', text)
        self.assertFalse(self.Auto.sudo().search([('name', '=', f'Uji {tag}')]))
        action = conv.action_ids
        self.assertEqual((action.kind, action.state), ('automation', 'pending'))
        with self.assertRaises(AccessError):
            action.with_user(self.other).action_approve()
        action.with_user(self.plain).action_approve()
        self.assertEqual(action.state, 'done', action.result)
        auto = self.Auto.sudo().search([('name', '=', f'Uji {tag}')])
        self.assertEqual((auto.user_id, auto.state), (self.plain, 'active'))

    def test_agent_flow_with_studio_tool(self):
        provider = ScriptedProvider([
            {'content': [{'type': 'tool_use', 'id': 'tu_r', 'name': 'create_report',
                          'input': {'definition': {'name': 'Via agen', 'model': 'res.partner'}}}], 'stop_reason': 'tool_use'},
            {'content': [{'type': 'text', 'text': 'Laporan siap.'}], 'stop_reason': 'end_turn'}])
        conv = self.env['clickerp.ai.conversation'].with_user(self.plain).create({})
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            payload = conv.send_message('Buat laporan kontak')
        self.assertEqual(payload['messages'][-1]['text'], 'Laporan siap.')
        self.assertTrue(self.Report.sudo().search([('name', '=', 'Via agen'), ('user_id', '=', self.plain.id)]))

    # ---------------------------------------------------------------- validasi otomasi
    def test_invalid_automation_definitions(self):
        env = self.env(user=self.admin)
        base = notify_def('Val')
        cases = [
            {**base, 'actions': [{'type': 'jalankan_kode', 'code': 'x'}]},
            {**base, 'actions': [base['actions'][0]] * 4},
            {**base, 'actions': []},
            {**base, 'mode': 'each_run', 'schedule': '15min'},
            {**base, 'schedule': 'tiap_detik'},
            {**base, 'model': 'res.users'},
            {**base, 'model': 'ir.config_parameter'},
            {**base, 'actions': [{'type': 'create_activity', 'summary': 'x'}], 'model': 'res.country'},
            {**base, 'actions': [{'type': 'set_values', 'values': {'kolom_ngawur': 1}}]},
            {**base, 'actions': [{'type': 'notify', 'message': 'x', 'to': 'record_user'}], 'model': 'res.country'},
            {**base, 'actions': [{'type': 'notify'}]},
        ]
        for d in cases:
            with self.assertRaises(ToolError, msg=str(d)):
                clean_automation(env, d)

    # ---------------------------------------------------------------- eksekusi otomasi
    def test_once_per_record_and_notification(self):
        tag = 'OmegaNot'
        auto = self._auto(notify_def(tag))
        self._partners(tag, 2)
        auto.sudo()._run(force=True)
        run = self._last_run(auto)
        self.assertEqual((run.matched, run.processed, run.errors), (2, 2, 0))
        msgs = self.env['mail.message'].sudo().search([('subject', '=', f'Uji {tag}'.replace('Uji', 'Otomasi: Uji'))])
        self.assertEqual(len(msgs), 2)
        self.assertIn(self.admin.partner_id, msgs.partner_ids)
        auto.sudo()._run(force=True)  # tak mengulang
        self.assertEqual(self._last_run(auto).matched, 0)
        self._partners(tag + 'B', 0)
        self.env['res.partner'].create({'name': f'{tag} baru'})
        auto.sudo()._run(force=True)
        self.assertEqual(self._last_run(auto).processed, 1)

    def test_set_values_action_runs(self):
        tag = 'SigmaSet'
        d = notify_def(tag, actions=[{'type': 'set_values', 'values': {'comment': 'diproses otomasi'}}])
        auto = self._auto(d)
        parts = self._partners(tag, 3)
        auto.sudo()._run(force=True)
        self.assertEqual(set(parts.mapped(lambda p: p.comment and 'diproses otomasi' in p.comment)), {True})

    def test_activity_and_message_actions(self):
        tag = 'KappaAkt'
        d = notify_def(tag, actions=[{'type': 'create_activity', 'summary': 'Hubungi {display_name}', 'days': 2},
                                      {'type': 'post_message', 'message': 'Dicatat otomatis'}])
        auto = self._auto(d)
        p = self.env['res.partner'].create({'name': f'{tag} satu'})
        auto.sudo()._run(force=True)
        self.assertEqual(self._last_run(auto).errors, 0, self._last_run(auto).message)
        act = self.env['mail.activity'].sudo().search([('res_model', '=', 'res.partner'), ('res_id', '=', p.id)])
        self.assertEqual(act.summary, f'Hubungi {tag} satu')
        self.assertEqual(act.user_id, self.admin)
        self.assertIn('Dicatat otomatis', ' '.join(p.message_ids.mapped('body')))

    def test_each_run_repeats_and_cap(self):
        tag = 'LambdaCap'
        auto = self._auto(notify_def(tag, mode='each_run', actions=[{'type': 'post_message', 'message': 'ping'}]))
        self._partners(tag, 130)
        auto.sudo()._run(force=True)
        self.assertEqual(self._last_run(auto).matched, 100)  # batas per putaran
        auto.sudo()._run(force=True)
        self.assertEqual(self._last_run(auto).matched, 100)  # each_run: cocok lagi

    def test_runs_with_owner_rights_never_escalates(self):
        tag = 'ThetaEsc'
        # definisi dipalsukan langsung (melewati persetujuan) memakai model yang tak boleh ditulis pemilik
        forged = {'name': 'Palsu', 'model': 'res.country', 'domain': [], 'schedule': 'hourly', 'mode': 'once_per_record',
                  'actions': [{'type': 'set_values', 'values': {'name': 'DIRETAS'}}]}
        auto = self.Auto.sudo().create({'name': 'Palsu', 'user_id': self.plain.id, 'definition': forged})
        auto._run(force=True)
        self.assertEqual(self._last_run(auto).errors, 1)
        self.assertIn('izin', self._last_run(auto).message)
        self.assertFalse(self.env['res.country'].search([('name', '=', 'DIRETAS')]))
        # tak ada efek samping lain
        self.assertEqual(auto.fail_count, 1)

    def test_five_failures_stop_automation(self):
        forged = {'name': 'Gagal', 'model': 'res.country', 'domain': [], 'schedule': 'hourly', 'mode': 'once_per_record',
                  'actions': [{'type': 'set_values', 'values': {'name': 'X'}}]}
        auto = self.Auto.sudo().create({'name': 'Gagal', 'user_id': self.plain.id, 'definition': forged})
        for _i in range(5):
            auto._run(force=True)
        self.assertEqual(auto.state, 'failed')
        before = self.env['clickerp.studio.run'].sudo().search_count([('automation_id', '=', auto.id)])
        self.Auto._cron_run_due()
        self.assertEqual(self.env['clickerp.studio.run'].sudo().search_count([('automation_id', '=', auto.id)]), before)

    def test_archived_owner_pauses(self):
        auto = self._auto(notify_def('ZetaArsip'), self.other)
        self.other.active = False
        auto.sudo()._run(force=True)
        self.assertEqual(auto.state, 'paused')

    def test_schedule_gating_and_cron(self):
        tag = 'PhiJadwal'
        auto = self._auto(notify_def(tag))
        self._partners(tag, 1)
        self.Auto._cron_run_due()
        self.assertEqual(auto.sudo().last_run is not False, True)
        n = self.env['clickerp.studio.run'].sudo().search_count([('automation_id', '=', auto.id)])
        self.Auto._cron_run_due()  # belum jatuh tempo (hourly)
        self.assertEqual(self.env['clickerp.studio.run'].sudo().search_count([('automation_id', '=', auto.id)]), n)
        auto.sudo().last_run = fields.Datetime.now() - timedelta(hours=2)
        self.Auto._cron_run_due()
        self.assertEqual(self.env['clickerp.studio.run'].sudo().search_count([('automation_id', '=', auto.id)]), n + 1)

    def test_paused_is_skipped_and_active_limit(self):
        auto = self._auto(notify_def('PsiJeda'))
        auto.with_user(self.admin).action_pause()
        self.Auto._cron_run_due()
        self.assertFalse(self.env['clickerp.studio.run'].sudo().search([('automation_id', '=', auto.id)]))
        with self.assertRaises(AccessError):
            auto.with_user(self.plain).action_resume()
        for i in range(20):
            self.Auto.sudo().create({'name': f'a{i}', 'user_id': self.other.id, 'definition': notify_def(f'lim{i}')})
        with self.assertRaises(UserError):
            self._auto(notify_def('PsiBatas'), self.other)

    def test_automation_acl(self):
        auto = self._auto(notify_def('ChiAcl'))
        self.assertFalse(self.Auto.with_user(self.plain).search([('id', '=', auto.id)]))
        with self.assertRaises(AccessError):
            self.Auto.with_user(self.plain).create({'name': 'x', 'user_id': self.plain.id, 'definition': notify_def('x')})
        with self.assertRaises(AccessError):
            auto.with_user(self.admin).write({'definition': {}})
        self.assertTrue(json.loads(json.dumps(auto.definition)))
