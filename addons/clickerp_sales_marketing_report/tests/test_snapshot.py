from datetime import date
from unittest.mock import patch

import psycopg2

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from ..lib.numbers import D
from ..lib.periods import Period, local_date
from .common import COST, GROUP, JUNE, SalesReportCommon

PARAMS = {'kind': 'month', 'year': 2026, 'number': 6}


@tagged('post_install', '-at_install', 'clickerp_sales_report')
class TestSnapshot(SalesReportCommon):

    def lock(self, revise=False, reason=None, period=JUNE):
        report = self.env['clickerp.sales.report']._prepare(period, revise=revise)
        report.write({'company_code': 'ABC', **({'reason': reason} if reason else {})})
        report.action_lock()
        return report

    def shown(self, user=None, **params):
        page = self.env['clickerp.sales.report.page'].with_user(user or self.env.user).with_context(allowed_company_ids=self.company.ids).get_page('team', {**PARAMS, **params})
        return page, {c['label']: c['display'] for s in page['sections'] if s['type'] == 'cards' for c in s['items']}

    def test_01_locked_numbers_never_change(self):
        order = self.full(lines=[(self.tool, 2, 1000)])
        report = self.lock()
        self.assertEqual((report.status, report.number, report.policy_version), ('closed_locked', 'SM.001/A1/ABC/VI/2026', self.policy.version))
        self.assertEqual(sorted(report.snapshot_ids.mapped('scope_type')), ['org', 'team', 'user'])
        before = self.shown()[1]
        order.sudo().order_line.price_unit = 9
        order.sudo()._action_cancel()
        self.sell(lines=[(self.tool, 5, 1000)])
        self.policy.score_cap = 200
        page, after = self.shown()
        self.assertEqual(before, after)
        self.assertEqual((page['locked']['number'], page['can_lock'], page['can_revise']), ('SM.001/A1/ABC/VI/2026', False, True))
        self.assertEqual(D(self.metrics()['so_value']['value']), 5000, 'hitungan langsung tetap mengikuti dokumen')

    def test_02_database_refuses_changes(self):
        self.full()
        report = self.lock()
        snapshot = report.snapshot_ids[0]
        for query in ("UPDATE clickerp_sales_snapshot SET number = 'x' WHERE id = %s", 'DELETE FROM clickerp_sales_snapshot WHERE id = %s'):
            with mute_logger('odoo.sql_db'), self.assertRaises(psycopg2.errors.CheckViolation), self.cr.savepoint(flush=False):
                self.cr.execute(query, [snapshot.id])
        for query in ('UPDATE clickerp_sales_report SET locked_at = NULL WHERE id = %s', "UPDATE clickerp_sales_report SET status = 'open_rolling' WHERE id = %s", 'DELETE FROM clickerp_sales_report WHERE id = %s'):
            with mute_logger('odoo.sql_db'), self.assertRaises(psycopg2.errors.CheckViolation), self.cr.savepoint(flush=False):
                self.cr.execute(query, [report.id])
        with self.assertRaises(AccessError):
            report.reason = 'diam-diam'
        with self.assertRaises(AccessError):
            snapshot.sudo().write({'number': 'x'})
        with self.assertRaises((AccessError, UserError)):
            report.unlink()
        report.message_post(body='Catatan tetap bisa ditulis')

    def test_03_revision_keeps_the_original(self):
        self.full()
        first = self.lock()
        self.full(user=self.budi)
        with self.assertRaisesRegex(UserError, 'sudah dikunci'):
            self.env['clickerp.sales.report']._prepare(JUNE)
        with self.assertRaisesRegex(UserError, 'alasan'):
            self.lock(revise=True)
        second = self.lock(revise=True, reason='Faktur susulan')
        self.assertEqual((second.revision, second.number, second.is_latest, first.is_latest), (1, 'SM.001/A1/ABC/VI/2026-R1', True, False))
        self.assertEqual(self.shown()[1]['SO Dikonfirmasi'], 'Rp 2.000')
        page, old = self.shown(report_id=first.id)
        self.assertEqual((old['SO Dikonfirmasi'], page['can_revise']), ('Rp 1.000', False))
        self.assertIn('Versi lama', str(page))

    def test_04_numbers_are_unique_and_continue(self):
        self.full()
        self.full(user=self.budi)
        june = self.lock()
        self.full(date(2026, 5, 5))
        may = self.lock(period=Period('month', 2026, 5))
        numbers = (june | may).snapshot_ids.filtered('number').mapped('number')
        self.assertEqual(len(numbers), len(set(numbers)))
        self.assertEqual(may.number, 'SM.004/A1/ABC/V/2026', 'Juni memakai 001 untuk perusahaan dan 002–003 untuk dua tim')

    def test_05_all_or_nothing(self):
        self.full()
        report = self.env['clickerp.sales.report']._prepare(JUNE)
        report.company_code = 'ABC'
        builder = type(self.env['clickerp.sales.report.builder'])
        original = builder._build

        def fail_on_user(model, company, period, scope_type, key=False, facts=None):
            if scope_type == 'user':
                raise UserError('gagal di tengah')
            return original(model, company, period, scope_type, key, facts)
        with patch.object(builder, '_build', fail_on_user), self.assertRaises(UserError), self.cr.savepoint():
            report.action_lock()
        self.env.invalidate_all()
        self.assertEqual((report.status, len(report.snapshot_ids)), ('open_rolling', 0))

    def test_06_conditions(self):
        with self.assertRaisesRegex(UserError, 'belum berakhir'):
            self.env['clickerp.sales.report']._prepare(Period.containing(local_date(fields.Datetime.now())))
        report = self.env['clickerp.sales.report']._prepare(JUNE)
        self.policy.sudo().company_code = False
        report.company_code = False
        with self.assertRaisesRegex(UserError, 'kode perusahaan'):
            report.action_lock()
        for user in (self.ani, self.leader, self.boss):
            with self.assertRaises(AccessError):
                self.env['clickerp.sales.report.page'].with_user(user).with_context(allowed_company_ids=self.company.ids).lock_period(PARAMS)
        with self.assertRaises(AccessError):
            self.env['clickerp.sales.report'].create({'kind': 'month', 'year': 2026, 'part': 1})

    def test_07_profit_in_locked_reports(self):
        self.bill(self.sell())
        report = self.lock()
        org = report.snapshot_ids.filtered(lambda s: s.scope_type == 'org').sudo()
        self.assertNotIn('gross_profit', org.payload['metrics'])
        self.assertEqual(org.cost_payload['metrics']['gross_profit']['value'], '400')
        self.assertEqual(self.shown(self.boss)[1]['Laba Kotor'], 'Perlu hak lihat biaya')
        with self.assertRaises(AccessError):
            org.with_user(self.boss).read(['cost_payload'])
        with self.assertRaises(AccessError):
            org.with_user(self.env.user).read(['payload'])
        self.boss.group_ids += self.env.ref(COST)
        self.assertEqual(self.shown(self.boss)[1]['Laba Kotor'], 'Rp 400')

    def test_08_targets_of_locked_periods(self):
        self.leader.group_ids += self.env.ref(GROUP + 'targets')
        target = self.env['clickerp.sales.target'].with_user(self.leader).create({'year': 2026, 'month': '6', 'user_id': self.ani.id})
        self.full()
        self.lock()
        with self.assertRaisesRegex(UserError, 'sudah dikunci'):
            target.prorate_factor = 0.5
        self.assertTrue(self.env['clickerp.sales.report.log'].search([('action', '=', 'lock')]))

    def test_09_late_arrivals_are_marked(self):
        self.full()
        self.lock()
        page = self.env['clickerp.sales.report.page'].get_page('user', {**PARAMS, 'scope': f'user:{self.budi.id}'})
        self.assertIn('Tidak tercatat di laporan terkunci', str(page))
