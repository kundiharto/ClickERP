from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from ..lib.numbers import D
from ..lib.periods import Period
from .common import GROUP, JUNE, SalesReportCommon


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestTarget(SalesReportCommon):

    def target(self, user=None, month='6', lines=(('so_value', 2000, 100),), **vals):
        scope = {'scope_type': 'user', 'user_id': (user or self.ani).id} if 'scope_type' not in vals else {}
        return self.env['clickerp.sales.target'].create({'year': 2026, 'month': month, **scope, 'line_ids': [Command.create({'metric_key': k, 'target_value': v, 'weight_pct': w, **(rest[0] if rest else {})}) for k, v, w, *rest in lines], **vals})

    def test_01_draft_needs_only_a_person(self):
        form = Form(self.env['clickerp.sales.target'])
        form.user_id = self.ani
        target = form.save()
        self.assertEqual((target.weight_total, target.team_id, target.has_empty), (100, self.north, True))
        form = Form(target)
        with form.line_ids.edit(0) as line:
            line.target_value = 5000
        form.role_archetype = 'farmer'
        target = form.save()
        self.assertEqual({li.metric_key: li.target_value for li in target.line_ids}['net_sales'], 5000, 'angka yang sudah diisi tidak hilang')
        self.assertIn('retention_rate', target.line_ids.mapped('metric_key'))

    def test_02_rules(self):
        with self.assertRaisesRegex(ValidationError, '100%'):
            self.target(lines=[('so_value', 1, 60)])
        with self.assertRaises(ValidationError):
            self.target(scope_type='team')
        self.target()
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception), self.cr.savepoint():
            self.target()
        self.target(is_active=False)
        self.target(month=False)

    def test_03_weighted_score(self):
        self.target(lines=[('so_value', 2000, 60), ('so_count', 4, 40)])
        self.sell(lines=[(self.tool, 1, 1000)])
        target = self.build('user', self.ani.id)['target']
        # 50% × 60 + 25% × 40 = 40
        self.assertEqual((D(target['score']), target['status'], target['source']), (D('0.4'), 'ok', 'target bulanan'))

    def test_04_unmeasured_metrics_share_their_weight(self):
        self.target(lines=[('so_value', 2000, 70), ('win_rate', 50, 30, {'min_sample_size': 5})])
        self.sell(lines=[(self.tool, 1, 1000)])
        target = self.build('user', self.ani.id)['target']
        self.assertEqual((D(target['score']), D(target['coverage']), target['status']), (D('0.5'), D('0.7'), 'partial'))
        self.assertEqual({li['key']: li['reason'] for li in target['lines']}, {'so_value': '', 'win_rate': 'sample'})
        self.policy.min_coverage = 80
        self.assertEqual(self.build('user', self.ani.id)['target']['status'], 'withheld')

    def test_05_no_activity_scores_zero_but_no_data_does_not(self):
        self.target(lines=[('so_value', 2000, 60), ('win_rate', 50, 40)])
        target = self.build('user', self.ani.id)['target']
        self.assertEqual({li['key']: li['attainment'] for li in target['lines']}, {'so_value': '0', 'win_rate': None})
        self.assertEqual(D(target['score']), 0)

    def test_06_yearly_target_is_spread(self):
        self.target(month=False, lines=[('so_value', 12000, 60), ('win_rate', 40, 40)])
        lines = {li['key']: li['target'] for li in self.build('user', self.ani.id)['target']['lines']}
        self.assertEqual((lines['so_value'], lines['win_rate']), ('1000', '0.4'))
        self.target(month='5', lines=[('so_value', 3000, 100)])
        quarter = self.build('user', self.ani.id, period=Period('quarter', 2026, 2))['target']
        self.assertEqual({li['key']: li['target'] for li in quarter['lines']}['so_value'], '5000', '1000 + 3000 + 1000')
        year = self.build('user', self.ani.id, period=Period('year', 2026))['target']
        self.assertEqual({li['key']: li['target'] for li in year['lines']}['so_value'], '12000')

    def test_07_prorate_only_touches_sums(self):
        self.target(prorate_factor=0.5, lines=[('so_value', 2000, 60), ('win_rate', 40, 40)])
        lines = {li['key']: li['target'] for li in self.build('user', self.ani.id)['target']['lines']}
        self.assertEqual((lines['so_value'], lines['win_rate']), ('1000', '0.4'))

    def test_08_team_and_company_add_up_without_score(self):
        self.target(lines=[('so_value', 2000, 60), ('win_rate', 40, 40)])
        self.target(self.budi, lines=[('so_value', 3000, 100)])
        company = self.build()['target']
        self.assertEqual(([(li['key'], li['target']) for li in company['lines']], company['score']), ([('so_value', '5000')], None))
        self.target(scope_type='team', team_id=self.north.id, lines=[('so_value', 2500, 100)])
        self.assertEqual(self.build()['target']['lines'][0]['target'], '5500', 'target tim menggantikan jumlah anggotanya')
        self.target(scope_type='org', lines=[('so_value', 9000, 100)])
        self.assertEqual(self.build()['target']['lines'][0]['target'], '9000')

    def test_09_copy_previous_period(self):
        self.target(month='5', lines=[('so_value', 2000, 60), ('win_rate', 40, 40)])
        self.target(self.budi, month='5')
        self.target(self.budi, lines=[('so_value', 1, 100)])
        wizard = self.env['clickerp.sales.target.copy'].create({'from_year': 2026, 'from_month': '5', 'to_year': 2026, 'to_month': '6', 'increase_pct': 10})
        made = self.env['clickerp.sales.target'].search(wizard.action_copy()['domain'])
        self.assertEqual((made.user_id, {li.metric_key: li.target_value for li in made.line_ids}), (self.ani, {'so_value': 2200, 'win_rate': 40}))
        with self.assertRaises(UserError):
            wizard.action_copy()

    def test_10_leader_manages_the_team_only(self):
        self.leader.group_ids += self.env.ref(GROUP + 'targets')
        Target = self.env['clickerp.sales.target'].with_user(self.leader)
        mine = Target.create({'year': 2026, 'month': '6', 'user_id': self.ani.id})
        mine.line_ids[0].target_value = 10
        for vals in ({'user_id': self.budi.id}, {'user_id': self.leader.id}, {'scope_type': 'org'}, {'scope_type': 'team', 'team_id': self.south.id}):
            with self.assertRaises(AccessError), self.cr.savepoint():
                Target.create({'year': 2026, 'month': '6', **vals})
        with self.assertRaises(AccessError), self.cr.savepoint():
            mine.user_id = self.budi
        self.assertFalse(self.env['clickerp.sales.target'].with_user(self.budi).search([('id', '=', mine.id)]))
        self.assertTrue(self.env['clickerp.sales.target'].with_user(self.ani).search([('id', '=', mine.id)]))
        with self.assertRaises(AccessError):
            mine.with_user(self.ani).write({'prorate_factor': 0.5})

    def test_11_profit_targets_stay_hidden(self):
        target = self.target(lines=[('so_value', 2000, 60), ('gm_pct', 40, 40)])
        seen = self.env['clickerp.sales.target.line'].with_user(self.boss).search([('target_id', '=', target.id)])
        self.assertEqual(seen.mapped('metric_key'), ['so_value'])
        self.boss.group_ids += self.env.ref(GROUP + 'targets')
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['clickerp.sales.target'].with_user(self.boss).create({'year': 2026, 'month': '7', 'user_id': self.ani.id, 'line_ids': [Command.create({'metric_key': 'gm_pct', 'target_value': 1, 'weight_pct': 100})]})

    def test_12_changes_are_logged(self):
        target = self.target()
        target.write({'line_ids': [Command.update(target.line_ids.id, {'target_value': 2500})]})
        self.assertIn('2.500', target.message_ids[:1].body)
        self.assertTrue(self.env['clickerp.sales.report.log'].search([('action', '=', 'target'), ('detail', 'ilike', self.ani.name)]))

    def test_13_fill_from_last_period(self):
        self.sell(date(2026, 5, 10), lines=[(self.tool, 3, 1000)])
        target = self.target(lines=[('so_value', 0, 50), ('win_rate', 0, 50)])
        target.action_fill_from_actual()
        self.assertEqual({li.metric_key: li.target_value for li in target.line_ids}, {'so_value': 3000, 'win_rate': 100})

    def test_14_policy_versions(self):
        version = self.policy.version
        self.policy.score_cap = 150
        self.assertEqual(self.policy.version, version + 1)
        with self.assertRaises(ValidationError):
            self.policy.number_format = 'LAP/{bulan}/{seq}/{year}'
        with self.assertRaises(ValidationError):
            self.policy.number_format = 'LAP/{year}'
        self.assertEqual(JUNE.label, 'Juni 2026')
