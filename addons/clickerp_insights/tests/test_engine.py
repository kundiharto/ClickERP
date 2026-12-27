import json
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time
from psycopg2.errors import UniqueViolation

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tools import SQL, mute_logger

from odoo.addons.clickerp_insights.lib import conditions as cond
from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_insights.lib.registry import Channel

from .common import MODEL, InsightCase

TAGS = ('post_install', '-at_install', 'clickerp_insights')


@tagged(*TAGS)
class TestConditions(InsightCase):
    types = {'n': 'number', 's': 'selection', 'b': 'boolean', 'd': 'date', 't': 'text', 'm': 'number'}

    def _eval(self, values, *items, **group):
        return cond.evaluate({'match': 'all', 'groups': [{'match': 'all', 'items': list(items), **group}]}, self.types, values, fields.Date.today())[0]

    def test_operators(self):
        today = fields.Date.today()
        for values, item, expected in (
                ({'n': 5}, {'fact': 'n', 'op': '>=', 'value': 5}, True), ({'n': 5}, {'fact': 'n', 'op': 'between', 'value': [1, 4]}, False), ({'n': 0}, {'fact': 'n', 'op': '=', 'value': 0}, True),
                ({'s': 'a'}, {'fact': 's', 'op': 'in', 'value': ['a', 'b']}, True), ({'s': 'a'}, {'fact': 's', 'op': 'not_in', 'value': ['a']}, False), ({'b': False}, {'fact': 'b', 'op': 'no'}, True),
                ({'d': '2000-01-01'}, {'fact': 'd', 'op': 'overdue'}, True), ({'d': fields.Date.to_string(today + timedelta(days=3))}, {'fact': 'd', 'op': 'within', 'value': 3}, True), ({'d': '@+4'}, {'fact': 'd', 'op': 'within', 'value': 3}, False),
                ({'d': '@-1'}, {'fact': 'd', 'op': 'within', 'value': 3}, False), ({'d': '@-5'}, {'fact': 'd', 'op': 'older', 'value': 4}, True), ({'t': 'Surabaya'}, {'fact': 't', 'op': 'contains', 'value': 'raba'}, True),
                ({'n': 5, 'm': 3}, {'fact': 'n', 'op': '>', 'other': 'm'}, True), ({'n': None}, {'fact': 'n', 'op': 'not_set'}, True)):
            with self.subTest(values=values, item=item):
                self.assertIs(self._eval(values, item), expected)

    def test_unknown_never_matches_even_when_negated(self):
        item = {'fact': 'n', 'op': '>', 'value': 3}
        self.assertFalse(self._eval({'n': None}, item))
        self.assertFalse(self._eval({'n': None}, item, negate=True), 'data kosong bukan bukti bahwa syaratnya tidak terpenuhi')
        self.assertFalse(self._eval({'n': 5}, {'fact': 'n', 'op': '>', 'other': 'm'}))

    def test_only_registered_facts_and_operators(self):
        rule = self._rule(activate=False)
        for conditions in (self._when(('password', '=', 'x')), self._when(('score', 'sql', 1)), self._when(('score', '>=', '1 OR 1=1')), {'groups': [], 'code': 'import os'}, {'match': 'all', 'groups': [{'items': [{'fact': 'score', 'op': '>', 'value': 1, 'eval': 'x'}]}]},
                           'env.cr.execute()', self._when(('stage', 'in', ['tidak-ada'])), self._when(('town', '>=', 1)), self._when(('score', '>', True))):
            with self.subTest(conditions=conditions):
                rule.conditions = conditions
                with self.assertRaises(UserError):
                    rule.action_activate()
        self.assertEqual(rule.state, 'draft')

    def test_text_with_code_stays_text(self):
        rule = self._rule(title='{name} __import__("os").system("ls") %(x)s ${score}')
        self._doc()
        self.Engine._evaluate(rule)
        self.assertIn('__import__("os").system("ls") %(x)s $5', self._rows()[:1].title)


@tagged(*TAGS)
class TestRules(InsightCase):

    def test_tests_are_mandatory_and_must_pass(self):
        rule = self._rule(activate=False, tests=[])
        with self.assertRaisesRegex(UserError, 'kasus uji'):
            rule.action_activate()
        rule.test_ids = [(0, 0, {'name': 'salah', 'given': {'score': 1}, 'expected': True}), (0, 0, {'name': 'tidak', 'given': {'score': 1}, 'expected': False})]
        with self.assertRaisesRegex(UserError, 'salah'):
            rule.action_activate()

    def test_make_tests_covers_both_sides(self):
        rule = self._rule(activate=False, tests=[], conditions=self._when(('score', 'between', [5, 8]), ('stage', 'in', ['baru']), ('due', 'within', 3)))
        rule.action_make_tests()
        self.assertEqual(sorted(rule.test_ids.mapped('expected')), [False, True])
        self.assertTrue(all(rule.test_ids.mapped('passed')))
        rule.action_activate()
        self.assertEqual(rule.state, 'active')

    def test_new_rule_starts_with_suggestions(self):
        """Nama, dokumen, dan satu syarat cukup: kalimat, penerima, dan kasus uji diusulkan."""
        form = Form(self.env['clickerp.insight.rule'].with_user(self.admin_all))
        form.name, form.subject = 'Nilai berkas {terlalu} tinggi', MODEL
        self.assertEqual(form.title, '{name}: nilai berkas terlalu tinggi')
        form.title = 'Tulisan saya'
        form.name = 'Nama lain'
        self.assertEqual(form.title, 'Tulisan saya')
        rule = form.save()
        self.assertEqual(rule.audience_ids.mapped('kind'), ['owner'])
        rule.conditions = self._when(('score', '>=', 5))
        rule.action_make_tests()
        rule.action_activate()
        self.assertEqual(rule.state, 'active')

    def test_versions(self):
        rule = self._rule()
        first = rule.current_version_id
        self.assertEqual(first.number, 1)
        self.assertEqual(len(first.tests), 2)
        rule.conditions = self._when(('score', '>=', 8))
        self.assertTrue(rule.has_changes)
        self.assertEqual(rule.current_version_id.definition['conditions']['groups'][0]['items'][0]['value'], 5, 'yang berjalan tetap versi lama sampai diaktifkan')
        rule.action_activate()
        self.assertEqual((rule.current_version_id.number, first.state, rule.has_changes), (2, 'superseded', False))
        rule.action_activate()
        self.assertEqual(rule.current_version_id.number, 2, 'tanpa perubahan tidak ada versi baru')
        with self.assertRaises(UserError):
            first.with_user(self.admin_all).sudo().write({'definition': {}})
        first.with_user(self.admin_all).action_restore()
        self.assertEqual(rule.conditions['groups'][0]['items'][0]['value'], 5)
        self.assertTrue(rule.has_changes)
        with self.assertRaises(UserError):
            rule.unlink()

    def test_missing_domain_keeps_its_identity(self):
        """Bidang yang dibuat modul lain lebih dulu tetap dikenali saat data/domains.xml dimuat."""
        Domain = self.env['clickerp.insight.domain'].sudo()
        lost, other = Domain._by_code('service'), Domain._by_code('system')
        code = lost.code
        self.env.flush_all()
        for table in ('clickerp_insight_rule', 'clickerp_insight'):     # kosongkan dulu, di database mana pun tesnya berjalan
            self.env.cr.execute(SQL('UPDATE %s SET domain_id = %s WHERE domain_id = %s', SQL.identifier(table), other.id, lost.id))
        self.env.invalidate_all()
        lost.unlink()
        self.assertFalse(Domain.search([('code', '=', code)]))
        made = Domain._by_code(code)
        self.assertEqual(self.env.ref(f'clickerp_insights.domain_{code}'), made)
        self.assertEqual(Domain._by_code(code), made)

    def _only_admin(self):
        """Nama yang disebut dibatasi tiga, jadi pengelola lain di database dikesampingkan."""
        patcher = patch.object(type(self.env['clickerp.insight.domain']), '_administrators', lambda s: self.admin_all.sudo())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_administrators_are_found(self):
        found = self.env['clickerp.insight.domain']._administrators()
        self.assertIn(self.admin_all, found)
        self.assertNotIn(self.admin_rule, found)

    def test_any_one_administrator_is_enough(self):
        Domain = type(self.env['clickerp.insight.domain'])
        people = self.sari | self.budi | self.admin_all
        for found, said in ((people[:1], 'Minta Sari Uji menunjuk'), (people[:2], 'Minta Sari Uji atau Budi Uji menunjuk'), (people, 'Minta Sari Uji, Budi Uji, atau Dewi Admin menunjuk'),
                            (people | self.admin_rule, 'Minta Sari Uji, Budi Uji, atau administrator lain menunjuk'), (people[:0], 'Minta Administrator Insights menunjuk')):
            with self.subTest(said=said), patch.object(Domain, '_administrators', lambda s, found=found: found.sudo()):
                self.assertIn(said, self.env['clickerp.insight.domain'].with_user(self.admin_rule)._by_code('finance').with_user(self.admin_rule)._manage_notice())

    def test_told_before_filling_the_form(self):
        """Pengelola yang belum memegang bidang tahu apa yang kurang, dan harus meminta kepada siapa, sebelum mengisi apa pun."""
        domain = self.env['clickerp.insight.domain']._by_code('service')
        domains = self.env['clickerp.insight.domain'].sudo().search([])
        domains.write({'owner_ids': [(5,)], 'manager_group_ids': [(5,)]})
        self._only_admin()
        with Form(self.env['clickerp.insight.rule'].with_user(self.admin_rule)) as form:
            self.assertIn('Pemilik Proses', form.access_notice)
            self.assertIn(self.admin_all.name, form.access_notice)
            form.subject = MODEL
            self.assertIn(domain.name, form.access_notice)
            self.assertIn('belum punya', form.access_notice)
            domain.owner_ids = self.budi
            form.subject = False
            form.subject = MODEL
            self.assertIn(self.budi.name, form.access_notice)
            domain.owner_ids = self.admin_rule
            form.subject = False
            self.assertFalse(form.access_notice, 'ia sudah memegang satu bidang')
            form.subject = MODEL
            self.assertFalse(form.access_notice)
            form.name = 'Aturan uji'

    def test_administrator_sees_no_notice(self):
        self.assertFalse(Form(self.env['clickerp.insight.rule'].with_user(self.admin_all)).access_notice)

    def test_refusal_names_who_can_help(self):
        domain = self.env['clickerp.insight.domain']._by_code('service')
        domain.sudo().write({'owner_ids': [(5,)], 'manager_group_ids': [(5,)]})
        self._only_admin()
        with self.assertRaises(AccessError) as refused:
            self._rule(user=self.admin_rule, activate=False)
        self.assertIn(self.admin_all.name, str(refused.exception))
        self.assertIn(domain.name, str(refused.exception))
        self.assertIn('Bidang dan Pemilik Proses', str(refused.exception))

    def test_only_managers_of_the_domain(self):
        domain = self.env['clickerp.insight.domain']._by_code('service')
        domain.sudo().write({'owner_ids': [(5,)], 'manager_group_ids': [(5,)]})
        for user in (self.sari, self.admin_rule):
            with self.subTest(user=user.name), self.assertRaises(AccessError):
                self._rule(user=user, activate=False)
        domain.sudo().owner_ids = self.admin_rule
        rule = self._rule(user=self.admin_rule)
        self.assertEqual(rule.state, 'active')
        domain.sudo().owner_ids = self.sari
        self.assertTrue(self.sari.has_group('clickerp_insights.group_insight_rule'), 'pemilik proses otomatis mendapat menu Aturan')
        for act in (lambda r: r.write({'name': 'x'}), lambda r: r.action_pause(), lambda r: r.audience_ids.write({'guidance': 'x'}), lambda r: r.test_ids.write({'given': {}})):
            with self.assertRaises(AccessError):
                act(rule.with_user(self.admin_rule))
        with self.assertRaises(AccessError):
            rule.with_user(self.sari).write({'state': 'retired'})
        with self.assertRaises(AccessError):
            rule.with_user(self.sari).with_context(insight_system=True).write({'state': 'retired'})
        with self.assertRaises((AccessError, ValidationError)):
            rule.with_user(self.sari).write({'domain_id': self.env['clickerp.insight.domain']._by_code('finance').id})

    def test_simulation_respects_reader(self):
        rule = self._rule(activate=False, conditions=self._when(('secret', '>=', 1)), tests=[])
        self._doc()
        verdicts = self.Engine.with_user(self.admin_all)._simulate(rule.with_user(self.admin_all))
        self.assertTrue(verdicts)
        self.assertFalse(any(ok for _r, ok, _v in verdicts), 'data yang tidak boleh dibaca pengelola dianggap tidak diketahui')

    def test_workflow_must_be_allowlisted(self):
        rule = self._rule(activate=False, audience=[self._line(action='workflow', workflow='write')])
        with self.assertRaisesRegex(UserError, 'diizinkan'):
            rule.action_activate()

    def test_pause_closes_rows(self):
        rule = self._rule()
        doc = self._doc()
        self.Engine._evaluate(rule)
        rule.action_pause()
        self.assertFalse(self._rows(doc))
        self.assertEqual(self._rows(doc, live=False).state, 'expired')


@tagged(*TAGS)
class TestLifecycle(InsightCase):

    def test_traceable_and_idempotent(self):
        rule, doc = self._rule(), self._doc()
        self._doc('Nilai rendah', color=1)
        for _round in range(3):
            self.Engine._evaluate(rule)
        row = self._rows()
        self.assertEqual(len(row), 1)
        self.assertEqual((row.user_id, row.res_id, row.version_id, row.state), (self.sari, doc.id, rule.current_version_id, 'new'))
        self.assertEqual(row.title, 'Berkas A bernilai 5')
        proof = row.evidence[0]
        self.assertEqual((proof['fact'], proof['value'], proof['kind'], proof['proof'], proof['source']), ('score', 5, 'fact', True, {'model': MODEL, 'id': doc.id, 'name': 'Berkas A'}))
        self.assertEqual(len(row.log_ids.filtered(lambda l: l.kind == 'evidence')), 1)

    def test_prediction_is_labelled(self):
        rule = self._rule(conditions=self._when(('chance', '>=', 60)), tests=[(0, 0, {'given': {'chance': 70}, 'expected': True}), (0, 0, {'given': {'chance': 5}, 'expected': False})])
        doc = self._doc()
        self.Engine._evaluate(rule)
        proof = self._rows(doc).evidence[0]
        self.assertEqual((proof['kind'], proof['detail']), ('prediction', '14 dari 20 berkas serupa'))

    def test_resolved_then_history_and_cooldown(self):
        rule, doc = self._rule(cooldown_hours=10), self._doc()
        self.Engine._evaluate(rule)
        doc.color = 1
        self.Engine._evaluate(rule)
        old = self._rows(doc, live=False)
        self.assertEqual((old.state, old.active), ('resolved', False))
        self.assertTrue(old.evidence and old.close_reason)
        doc.color = 9
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc), 'masih dalam jeda')
        with self._later(hours=11):
            self.Engine._evaluate(rule)
        self.assertEqual(len(self._rows(doc)), 1)
        self.assertEqual(len(self._rows(doc, live=False)), 2, 'riwayat lama tetap ada')

    def test_ignore_suppresses_until_worse(self):
        rule, doc = self._rule(due_fact='due', dismiss_days=30), self._doc(zip=fields.Date.to_string(self.env.company._clickerp_local_day() + timedelta(days=20)))
        self.Engine._evaluate(rule)
        self._rows(doc).with_user(self.sari).ignore('Sudah tahu')
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc))
        self.assertEqual(self._rows(doc, live=False).close_reason, 'Sudah tahu')
        doc.zip = fields.Date.to_string(self.env.company._clickerp_local_day())
        self.Engine._evaluate(rule)
        self.assertEqual(self._rows(doc).priority, 'high', 'muncul lagi karena bertambah mendesak')

    def test_a_renewing_fact_makes_an_answered_recommendation_new_again(self):
        """Yang sudah diabaikan atau ditindak untuk satu tanggal tetap diam, tetapi tanggal baru adalah kabar baru."""
        registry.add_fact(MODEL, 'moved', 'Tanggal baru', 'date', compute=lambda rs: {r.id: r.zip or None for r in rs}, renews=True)
        rule, doc = self._rule(conditions=self._when(('moved', 'set')), tests=[(0, 0, {'name': 'ada', 'given': {'moved': '2035-03-05'}, 'expected': True}), (0, 0, {'name': 'kosong', 'given': {}, 'expected': False})]), self._doc(zip='2035-03-05')
        self.Engine._evaluate(rule)
        self._rows(doc).with_user(self.sari).ignore('Sudah dikabari lewat telepon')
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc), 'tanggalnya masih sama')
        doc.zip = '2035-03-20'
        self.Engine._evaluate(rule)
        row = self._rows(doc)
        self.assertEqual((len(row), row.state), (1, 'new'))
        row._move('actioned', 'Pesan dikirim', acted_at=fields.Datetime.now())
        self.Engine._evaluate(rule)
        self.assertEqual(row.state, 'actioned')
        doc.zip = '2035-04-01'
        self.Engine._evaluate(rule)
        self.assertEqual((self._rows(doc), row.state), (row, 'new'))

    def test_snooze_and_wake(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        row = self._rows(doc)
        row.with_user(self.sari).snooze(3)
        self.Engine._evaluate(rule)
        self.assertEqual(row.state, 'snoozed')
        with self.assertRaises(UserError):
            row.with_user(self.sari).snooze(5000)
        with self._later(days=4):
            self.Insight._wake_and_expire()
        self.assertEqual(row.state, 'new')

    def test_day_changes_with_the_company_clock(self):
        """Pukul 00.00–07.00 WIB tanggal UTC masih kemarin. Tenggat, masa tunda, dan isian tombol harus memakai tanggal setempat."""
        self.company.tz = 'Asia/Jakarta'
        rule = self._rule(conditions=self._when(('due', 'overdue')), due_fact='due', tests=[
            (0, 0, {'name': 'lewat', 'given': {'due': '@-1'}, 'expected': True}), (0, 0, {'name': 'hari ini', 'given': {'due': '@+0'}, 'expected': False})])
        late, today = self._doc('Tenggat 5 Maret', zip='2035-03-05'), self._doc('Tenggat 6 Maret', zip='2035-03-06')
        with freeze_time('2035-03-05 16:59:00'):       # 5 Maret 23.59 WIB
            self.Engine._evaluate(rule)
            self.assertFalse(self._rows())
        with freeze_time('2035-03-05 17:01:00'):       # 6 Maret 00.01 WIB
            self.Engine._evaluate(rule)
            row = self._rows()
            self.assertEqual((row.res_id, row.urgency), (late.id, 'now'))
            self.assertFalse(self._rows(today))
            self.assertEqual(self.env['clickerp.insight.action.run']._default_values(row, 'activity')['date'], '2035-03-06')
            row.with_user(self.sari).snooze(1)
            self.assertEqual(fields.Date.to_string(row.snooze_until), '2035-03-07')

    def test_rule_period_follows_the_company_clock(self):
        self.company.tz = 'Asia/Jakarta'
        rule, doc = self._rule(date_from='2035-03-06'), self._doc()
        with freeze_time('2035-03-05 17:01:00'):
            self.Engine._evaluate(rule)
            self.assertTrue(self._rows(doc), 'aturan yang mulai 6 Maret sudah berlaku pukul 00.01 WIB')

    def test_expiration(self):
        rule, doc = self._rule(expire_days=2), self._doc()
        self.Engine._evaluate(rule)
        with self._later(days=3):
            self.Insight._wake_and_expire()
            self.assertEqual(self._rows(doc, live=False).state, 'expired')
            self.Engine._evaluate(rule)
            self.assertFalse(self._rows(doc), 'yang kedaluwarsa tidak langsung muncul lagi')

    def test_limit_and_suppression_between_rules(self):
        self._doc('Satu')
        self._doc('Dua', color=8)
        self._doc('Tiga', color=7)
        first = self._rule(max_per_user=2)
        self.Engine._evaluate(first)
        self.assertEqual(sorted(self._rows().mapped('res_name')), ['Dua', 'Tiga'], 'yang nilainya terbesar didahulukan')
        self.Engine._evaluate(first, self.env[MODEL].search([('name', '=', 'Satu')]))
        self.assertEqual(len(self._rows()), 2, 'batas berlaku juga untuk pemeriksaan satu dokumen')
        second = self._rule(name='Aturan kedua', suppress_ids=[(6, 0, first.ids)])
        self.Engine._evaluate(second)
        self.assertEqual(self._rows().filtered(lambda r: r.rule_id == second).res_name, 'Satu')

    def test_effective_dates_and_company(self):
        rule, doc = self._rule(date_from=self.env.company._clickerp_local_day() + timedelta(days=2)), self._doc()
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc))
        other = self.env['res.company'].create({'name': 'PT Lain Uji'})
        doc.company_id = other
        rule.write({'date_from': False})
        rule.action_activate()
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc), 'penerima tidak punya akses ke perusahaan dokumen itu')

    def test_one_live_row_enforced_by_database(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        row = self._rows(doc)
        with mute_logger('odoo.sql_db'), self.assertRaises(UniqueViolation), self.env.cr.savepoint():
            self.Insight.create({'user_id': row.user_id.id, 'code': row.code, 'title': 'ganda', 'severity': 'info', 'dedup_key': row.dedup_key})

    def test_history_is_append_only(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        log = self._rows(doc).log_ids[:1]
        with self.assertRaises(UserError):
            log.sudo().write({'text': 'x'})
        with self.assertRaises(AccessError):
            self.env['clickerp.insight.log'].sudo().create({'insight_id': log.insight_id.id, 'kind': 'status', 'text': 'palsu'})
        with self.assertRaises(AccessError):
            self._rows(doc).with_user(self.sari).write({'state': 'resolved'})

    def test_deleted_document(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        doc.unlink()
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows())

    def test_scheduler_isolates_failure_and_retries(self):
        bad, good, doc = self._rule(name='Rusak'), self._rule(name='Baik'), self._doc()
        original = type(self.Engine)._evaluate

        def evaluate(engine, rule, records=None):
            if rule == bad:
                engine.env.cr.execute('SELECT 1/0')
            return original(engine, rule, records)
        with patch.object(type(self.Engine), '_evaluate', evaluate), mute_logger('odoo.sql_db', 'odoo.addons.clickerp_insights.models.engine'):
            self.Engine._cron_run()
        self.assertEqual(self._rows(doc).rule_id, good)
        self.assertFalse(bad.last_run_at)
        self.assertIn('dicoba lagi', bad.last_result)
        self.Engine._cron_run()
        self.assertEqual(self._rows(doc).rule_id, good | bad, 'aturan yang gagal dicoba lagi pada giliran berikutnya')
        checked = good.last_run_at
        self.Engine._cron_run()
        self.assertEqual(good.last_run_at, checked, 'belum waktunya diperiksa lagi')

    def test_event_evaluates_only_matching_rules(self):
        doc, other = self._doc(), self._doc('Berkas B')
        self._rule(name='Semua peristiwa')
        self._rule(name='Terjadwal saja', trigger='schedule')
        self._rule(name='Peristiwa lain', event_codes=['uji.berubah'])
        self.Engine._evaluate_document(MODEL, doc.id, 'lainnya')
        self.assertEqual(self._rows().mapped('rule_id.name'), ['Semua peristiwa'])
        self.assertFalse(self._rows(other))


@tagged(*TAGS)
class TestAudience(InsightCase):

    def test_same_condition_different_advice(self):
        rule = self._rule(audience=[self._line(guidance='Kerjakan {name}'), self._line('approver', 'open', (), guidance='Putuskan {name}'), self._line('owner_manager', 'open', (), guidance='Bantu {name}')])
        doc = self._doc(parent_id=self.boss.id)
        with patch.object(type(self.Engine), '_managers', lambda s, user: self.admin_rule if user == self.sari else user.browse()):
            self.Engine._evaluate(rule)
        self.assertEqual({r.user_id.name: r.guidance for r in self._rows(doc)}, {'Sari Uji': f'Kerjakan {doc.display_name}', 'Budi Uji': f'Putuskan {doc.display_name}', 'Rina Pengelola': f'Bantu {doc.display_name}'})

    def test_no_delivery_without_rights_to_every_fact(self):
        rule = self._rule(body='Rahasia: {secret}', audience=[self._line()])
        doc = self._doc()
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc), 'penerima tidak boleh membaca sumber salah satu datanya')

    def test_new_owner_takes_over(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        doc.user_id = self.budi
        self.Engine._evaluate(rule)
        self.assertEqual(self._rows(doc).user_id, self.budi)
        self.assertEqual(self._rows(doc, self.sari, live=False).state, 'expired')

    def test_stand_in_and_inactive_user(self):
        rule, doc = self._rule(), self._doc()
        with patch.object(type(self.Engine), '_stand_ins', lambda s, user: self.budi if user == self.sari else user.browse()):
            self.Engine._evaluate(rule)
        self.assertIn('Pengganti Sari Uji', self._rows(doc, self.budi).audience)
        self.sari.active = False
        self.Engine._evaluate(rule)
        self.assertFalse(self._rows(doc))

    def test_other_peoples_rows(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        row, Workspace = self._rows(doc), self.env['clickerp.insight.workspace']
        for act in (lambda: Workspace.with_user(self.budi).get_detail(row.id), lambda: Workspace.with_user(self.budi).get_page('inbox', {'scope': 'organization'}), lambda: Workspace.with_user(self.budi).get_page('inbox', {'scope': 'team'}),
                    lambda: self.env['clickerp.insight.action.run'].with_user(self.budi).execute(row.id, 'open'), lambda: self.env['clickerp.insight.context'].with_user(self.budi).explain(row.id),
                    lambda: row.with_user(self.budi).ignore(), lambda: row.with_user(self.budi).snooze(), lambda: Workspace.with_user(self.budi).get_detail(0)):
            with self.assertRaises(AccessError):
                act()
        self.assertFalse(self.env['clickerp.insight'].with_user(self.budi).search([('id', '=', row.id)]))
        self.budi.group_ids = [(4, self.env.ref('clickerp_insights.group_insight_org').id)]
        page = Workspace.with_user(self.budi).get_page('inbox', {'scope': 'organization', 'domain': 'service'})
        self.assertIn(row.id, [i['id'] for i in page['items']])
        self.assertFalse(Workspace.with_user(self.budi).get_detail(row.id)['actions'], 'melihat bukan berarti boleh bertindak')
        with self.assertRaises(AccessError):
            self.env['clickerp.insight.action.run'].with_user(self.budi).execute(row.id, 'open')
        self.assertEqual(row.state, 'new', 'dilihat orang lain tidak mengubah status')
        doc.company_id = self.env['res.company'].create({'name': 'PT Lain Uji'})
        self.assertFalse(Workspace.with_user(self.budi).get_page('inbox', {'scope': 'organization', 'domain': 'service'})['items'], 'hak organisasi tidak menembus hak baca dokumennya')

    def test_pages_have_only_real_numbers(self):
        Workspace = self.env['clickerp.insight.workspace'].with_user(self.sari)
        empty = Workspace.get_page('analytics', {'domain': 'service'})
        self.assertEqual([c['value'] for c in empty['cards']], [0, None, None, None])
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        page = Workspace.get_page('inbox', {'domain': 'service', 'search': 'Berkas A'})
        self.assertEqual((page['total'], page['items'][0]['title']), (1, 'Berkas A bernilai 5'))
        board = Workspace.get_page('priority', {'domain': 'service'})
        self.assertEqual(sum(c['total'] for c in board['columns']), 1)
        self._rows(doc).with_user(self.sari).ignore('Bukan masalah')
        self.assertEqual(Workspace.get_page('history', {'domain': 'service'})['items'][0]['reason'], 'Bukan masalah')
        stats = Workspace.get_page('analytics', {'domain': 'service'})
        self.assertEqual((stats['cards'][0]['value'], stats['rules'][0]['ignored_pct'], stats['reasons']), (1, 100, [{'label': 'Bukan masalah', 'count': 1}]))


@tagged(*TAGS)
class TestActions(InsightCase):

    def setUp(self):
        super().setUp()
        self.rule = self._rule(audience=[self._line(others=('assign', 'escalate', 'message', 'request_approval'))])
        self.doc = self._doc()
        self.Engine._evaluate(self.rule)
        self.row = self._rows(self.doc)
        self.Run = self.env['clickerp.insight.action.run'].with_user(self.sari)

    def _work(self, method):
        """Aturan yang sama, tetapi tindakan utamanya tombol dokumen."""
        self.rule.audience_ids.write({'action_id': self._action('workflow').id, 'workflow': method})
        self.rule.action_activate()
        self.Engine._evaluate(self.rule)
        self.env.flush_all()

    def test_activity_once(self):
        values = {'summary': 'Telepon', 'date': fields.Date.to_string(self.env.company._clickerp_local_day())}
        first = self.Run.execute(self.row.id, 'activity', values, 'klik-1')
        again = self.Run.execute(self.row.id, 'activity', values, 'klik-1')
        self.assertEqual((first['state'], again.get('repeat')), ('done', True))
        self.assertEqual(self.doc.activity_ids.mapped('summary'), ['Telepon'])
        self.assertEqual(self.row.state, 'actioned')
        run = self.row.run_ids
        self.assertEqual((len(run), run.user_id, run.values['summary']), (1, self.sari, 'Telepon'))
        with self.assertRaises(AccessError):
            run.sudo().write({'result': 'x'})

    def test_inputs_are_typed(self):
        for values in ({}, {'summary': 'x', 'date': 'kapan-kapan'}, {'summary': ['x'], 'date': '2026-01-01'}, {'summary': 'x', 'date': '2026-01-01', 'user_id': 'admin'}, {'summary': 'x', 'date': '2026-01-01', 'res_model': 'res.users'}):
            with self.subTest(values=values), self.assertRaises(UserError):
                self.Run.execute(self.row.id, 'activity', values)
        with self.assertRaises(UserError):
            self.Run.execute(self.row.id, 'workflow')
        self.assertFalse(self.row.run_ids)

    def test_condition_is_rechecked(self):
        self.doc.color = 0
        result = self.Run.execute(self.row.id, 'activity', {'summary': 'x', 'date': '2026-01-01'})
        self.assertEqual((result['ok'], result['state']), (False, 'blocked'))
        self.assertIn('berubah', result['message'])
        self.assertEqual((self.row.run_ids.state, self.row.state), ('blocked', 'resolved'))
        self.assertFalse(self.doc.activity_ids)

    def test_rights_are_rechecked(self):
        for _attempt in range(2):       # pengguna internal biasa hanya boleh membaca kontak
            result = self.Run.execute(self.row.id, 'assign', {'user_id': self.budi.id})
            self.assertEqual((result['ok'], result['state']), (False, 'blocked'))
            self.assertIn('berhak', result['message'])
        self.assertEqual(self.row.run_ids.mapped('state'), ['blocked'], 'alasan yang sama dicatat sekali')
        self.assertNotEqual(self.row.state, 'actioned')
        self.sari.group_ids = [(4, self.env.ref('base.group_partner_manager').id)]
        self.assertTrue(self.Run.execute(self.row.id, 'assign', {'user_id': self.budi.id})['ok'])
        self.assertEqual(self.doc.user_id, self.budi)
        self.assertFalse(self._rows(self.doc, self.sari), 'rekomendasinya berpindah ke penanggung jawab baru')

    def test_unavailable_actions_explain_why(self):
        actions = {a['code']: a for a in self.env['clickerp.insight.workspace'].with_user(self.sari).get_detail(self.row.id)['actions']}
        self.assertTrue(actions['activity']['best'])
        self.assertTrue(actions['assign']['blocked'] and actions['message']['blocked'] and actions['request_approval']['blocked'])
        self.assertEqual(self.row.state, 'seen')

    def test_failure_rolls_back_but_is_recorded(self):
        def broken(env, record, values):
            record.sudo().city = 'Setengah jadi'
            raise UserError('Gagal di tengah')
        with patch.object(registry.ACTIONS['activity'], 'run', staticmethod(broken)):
            result = self.Run.execute(self.row.id, 'activity', {'summary': 'x', 'date': '2026-01-01'})
        self.assertEqual((result['ok'], result['message']), (False, 'Gagal di tengah'))
        self.assertFalse(self.doc.city)
        self.assertEqual(self.row.run_ids.state, 'failed')
        self.assertNotEqual(self.row.state, 'actioned')
        self.assertTrue(self.Run.execute(self.row.id, 'activity', {'summary': 'x', 'date': '2026-01-01'})['ok'], 'yang gagal boleh diulang')

    def test_workflow_button(self):
        self.sari.group_ids = [(4, self.env.ref('base.group_partner_manager').id)]
        self._work('action_archive')
        self.doc.city = 'Terkunci'
        self.assertIn('terkunci', self.Run.execute(self.row.id, 'workflow')['message'])
        self.assertTrue(self.doc.active)
        self.doc.city = 'Bogor'
        self.assertTrue(self.Run.execute(self.row.id, 'workflow')['ok'])
        self.assertFalse(self.doc.active)
        self.assertTrue(self._action('workflow')._blocked(self.env(user=self.sari.id), self.doc.with_user(self.sari), 'write'))

    def test_sensitive_needs_gateway(self):
        self.sari.group_ids = [(4, self.env.ref('base.group_partner_manager').id)]
        self._work('unlink')
        Base = self.env.registry['clickerp.insight.action.run']
        with patch.object(Base, '_submit_for_approval', lambda s: (_ for _ in ()).throw(UserError('gerbang persetujuannya belum terpasang'))), self.assertRaises(UserError), self.env.cr.savepoint():
            self.Run.execute(self.row.id, 'workflow')
        self.assertTrue(self.doc.exists(), 'tanpa gerbang, tindakan sensitif ditolak')
        with patch.object(Base, '_submit_for_approval', lambda s: False):
            result = self.Run.execute(self.row.id, 'workflow')
        run = self.row.run_ids
        self.assertEqual((result['state'], run.state, bool(self.doc.exists())), ('waiting', 'waiting', True))
        with patch.object(Base, '_submit_for_approval', lambda s: False):
            self.assertTrue(self.Run.execute(self.row.id, 'workflow')['repeat'])
        # Hak pemohon dicabut sebelum disetujui: tindakannya tidak boleh memakai hak penyetuju.
        self.sari.group_ids = [(3, self.env.ref('base.group_partner_manager').id)]
        run.sudo()._decided(True, self.admin_all)
        self.assertEqual(run.state, 'failed')
        self.assertTrue(self.doc.exists())

    def test_decision_paths(self):
        self.sari.group_ids = [(4, self.env.ref('base.group_partner_manager').id)]
        Base = self.env.registry['clickerp.insight.action.run']
        self._action('activity').needs_approval = True
        values = {'summary': 'x', 'date': '2026-01-01'}
        with patch.object(Base, '_submit_for_approval', lambda s: False):
            self.Run.execute(self.row.id, 'activity', values)
            run = self.row.run_ids
            run._decided(False, self.admin_all)
            self.assertEqual((run.state, self.row.state, run.approved_by), ('refused', 'new', self.admin_all))
            self.Run.execute(self.row.id, 'activity', values)
        run = self.row.run_ids.filtered(lambda r: r.state == 'waiting')
        run._decided(True, self.admin_all)
        run._decided(True, self.admin_all)
        self.assertEqual((run.state, len(self.doc.activity_ids)), ('done', 1), 'keputusan ganda hanya berjalan sekali')
        self.assertEqual(self.doc.activity_ids.create_uid, self.sari)

    def test_approved_but_condition_gone(self):
        Base = self.env.registry['clickerp.insight.action.run']
        self._action('activity').needs_approval = True
        with patch.object(Base, '_submit_for_approval', lambda s: False):
            self.Run.execute(self.row.id, 'activity', {'summary': 'x', 'date': '2026-01-01'})
        self.doc.color = 0
        self.row.run_ids._decided(True, self.admin_all)
        self.assertEqual(self.row.run_ids.state, 'failed')
        self.assertFalse(self.doc.activity_ids)


@tagged(*TAGS)
class TestExecution(InsightCase):
    """Status eksekusi terpisah dari status rekomendasi: membuka draf belum berarti berhasil."""

    def setUp(self):
        super().setUp()
        self.rule = self._rule(audience=[self._line(action='message', others=('activity', 'workflow'), workflow='action_archive')])
        self.doc = self._doc()
        self.Engine._evaluate(self.rule)
        self.row = self._rows(self.doc)
        self.Run = self.env['clickerp.insight.action.run'].with_user(self.sari)
        self.opened, self.broken = [], ''
        test = self

        def channels(run, record):
            def compose(rec):
                test.opened.append(rec.id)
                return {'type': 'ir.actions.act_window', 'res_model': 'mail.compose.message', 'view_mode': 'form', 'target': 'new', 'context': {'asal': 'uji'}}
            return [Channel('chat', 'Chat', compose, blocked=test.broken), Channel('surat', 'surat', compose)]
        self.startPatcher(patch.object(self.env.registry['clickerp.insight.action.run'], '_message_channels', channels))

    def _detail(self):
        return self.env['clickerp.insight.workspace'].with_user(self.sari).get_detail(self.row.id)

    def test_opening_a_draft_is_not_success(self):
        result = self.Run.execute(self.row.id, 'message', {'channel': 'chat'}, 'klik-1')
        run = self.row.run_ids
        self.assertEqual((result['state'], run.state, run.name, run.channel, run.level, run.version), ('confirm', 'confirm', 'Pesan Chat', 'chat', '2', '2'))
        self.assertEqual(result['open']['context'], {'asal': 'uji', 'insight_run_id': run.id})
        self.assertEqual(self.row.state, 'seen', 'membuka draf tidak menindaklanjuti apa pun')
        self.assertFalse(self.row.acted_at or run.finished_at)
        self.assertTrue(run.checked_at)
        again = self.Run.execute(self.row.id, 'message', {'channel': 'chat'}, 'klik-2')
        self.assertEqual((again['repeat'], again['run'], len(self.row.run_ids), len(self.opened)), (True, run.id, 1, 2), 'draf yang sama dilanjutkan')
        first = self._detail()['actions'][0]
        self.assertEqual((first['name'], first['best'], first['inputs']), ('Lanjutkan pesan Chat', True, []))
        self.assertEqual(self._detail()['progress'], {'state': 'confirm', 'text': 'Pesan Chat: menunggu konfirmasi'})

    def test_result_follows_the_sender(self):
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        run = self.row.run_ids
        run._progress('queued', 'Antre')
        self.assertEqual((run.state, self.row.state), ('queued', 'seen'), 'antre belum berarti terkirim')
        busy = self.Run.execute(self.row.id, 'message', {'channel': 'chat'}, 'klik-lain')
        self.assertEqual((busy['repeat'], busy['open'], len(self.opened)), (True, False, 1), 'tidak ada pesan kedua selama yang pertama berjalan')
        self.assertIn('sedang berjalan', next(a for a in self._detail()['actions'] if a['key'] == 'message:chat')['blocked'])
        self.assertTrue(run._progress('done', 'Terkirim'))
        self.assertFalse(run._progress('done', 'Terkirim'), 'kabar berulang diabaikan')
        self.assertFalse(run._progress('queued', 'Antre'), 'kabar terlambat diabaikan')
        self.assertEqual((run.state, self.row.state, bool(self.row.acted_at)), ('done', 'actioned', True))
        self.assertNotIn('message:chat', [a['key'] for a in self._detail()['actions']], 'yang baru berhasil tidak ditawarkan lagi')
        self.assertIn('message:surat', [a['key'] for a in self._detail()['actions']])

    def test_failure_never_resolves(self):
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        run = self.row.run_ids
        run._progress('queued', 'Antre')
        run._progress('failed', 'Nomor ini tidak punya WhatsApp.')
        self.assertEqual((run.state, self.row.state, bool(self.row.acted_at)), ('failed', 'new', False))
        self.assertEqual(self._detail()['runs'][0]['result'], 'Nomor ini tidak punya WhatsApp.')
        self.assertEqual(self.Run.execute(self.row.id, 'message', {'channel': 'chat'}, 'ulang')['state'], 'confirm', 'yang gagal boleh diulang')

    def _sent_then_resolved(self):
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        self.doc.color = 0
        self.row.run_ids._progress('done', 'Terkirim')
        self.assertEqual((self.row.state, self.row.active), ('resolved', False))
        return self.row.run_ids

    def test_success_that_turns_out_failed(self):
        """Pesan dilaporkan terkirim, rekomendasinya selesai karenanya, lalu ternyata gagal."""
        run = self._sent_then_resolved()
        self.doc.color = 5
        self.assertTrue(run._progress('failed', 'Ditolak'))
        self.assertEqual((run.state, self.row.state, self.row.active, self.row.close_reason, self.row.closed_at), ('failed', 'new', True, False, False), 'rekomendasinya dibuka lagi')

    def test_late_failure_without_the_problem(self):
        run = self._sent_then_resolved()
        run._progress('failed', 'Ditolak')
        self.assertEqual((run.state, self.row.state), ('failed', 'resolved'), 'kondisinya memang sudah tidak ada')

    def test_draft_expires_with_its_insight(self):
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        self.row.with_user(self.sari).ignore('Bukan masalah')
        self.assertEqual(self.row.run_ids.state, 'expired')
        self.assertFalse(self.row.run_ids._progress('done', 'Terkirim'))
        self.assertEqual(self.row.state, 'dismissed')

    def test_stale_screen_cannot_send(self):
        """Layar kirim dibiarkan terbuka sampai kondisinya berubah, atau dikirim dari dua layar."""
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        run = self.row.run_ids.with_user(self.sari)
        self.assertFalse(run._stale())
        run.sudo()._progress('queued', 'Antre')
        self.assertIn('layar lain', run._stale())
        self.Run.execute(self.row.id, 'message', {'channel': 'surat'})
        other = self.row.run_ids.filtered(lambda r: r.channel == 'surat').with_user(self.sari)
        self.doc.color = 0
        self.assertIn('berubah', other._stale())
        self.assertEqual((other.sudo().state, self.row.state), ('expired', 'resolved'))

    def test_claim_checks_the_owner(self):
        self.Run.execute(self.row.id, 'message', {'channel': 'chat'})
        run = self.row.run_ids
        self.assertEqual(self.Run._claim(run.id, MODEL, self.doc.id), run)
        for who, args in ((self.budi, (run.id, MODEL, self.doc.id)), (self.sari, (run.id, MODEL, self.boss.id)), (self.sari, (run.id, 'res.users', self.doc.id)), (self.sari, ('1', MODEL, self.doc.id)), (self.sari, (True, MODEL, self.doc.id)), (self.sari, (0, MODEL, self.doc.id))):
            with self.subTest(who=who.name, args=args):
                self.assertFalse(self.Run.with_user(who)._claim(*args))

    def test_channels(self):
        self.broken = 'Nomor pelanggan belum diisi.'
        actions = self._detail()['actions']
        self.assertEqual((actions[0]['key'], actions[0]['best']), ('message:surat', True))
        self.assertEqual({a['key']: a['blocked'] for a in actions[-2:]}['message:chat'], 'Nomor pelanggan belum diisi.')
        self.assertEqual(self.Run.execute(self.row.id, 'message', {'channel': 'chat'})['state'], 'blocked')
        self.assertEqual(self.Run.execute(self.row.id, 'message')['state'], 'confirm', 'tanpa pilihan, jalur pertama yang siap dipakai')
        self.assertEqual(self.opened, [self.doc.id])
        self.assertEqual(self.Run.execute(self.row.id, 'message', {'channel': 'merpati'})['state'], 'blocked')
        with self.assertRaises(UserError):
            self.Run.execute(self.row.id, 'message', {'channel': ['chat']})

    def test_question_before_running(self):
        self.sari.group_ids = [(4, self.env.ref('base.group_partner_manager').id)]
        registry.WORKFLOWS[MODEL, 'action_archive'].ask = lambda r: 'Arsipkan %s?' % r.name
        result = self.Run.execute(self.row.id, 'workflow')
        self.assertEqual((result['ok'], result['state'], result['message']), (False, 'ask', 'Arsipkan Berkas A?'))
        self.assertTrue(self.doc.active)
        self.assertFalse(self.row.run_ids, 'belum ada yang berjalan')
        self.Run.execute(self.row.id, 'workflow', confirmed='ya')
        self.assertTrue(self.doc.active, 'konfirmasinya harus tegas')
        self.assertTrue(self.Run.execute(self.row.id, 'workflow', confirmed=True)['ok'])
        self.assertFalse(self.doc.active)

    def test_approved_message_waits_for_its_sender(self):
        self._action('message').needs_approval = True
        with patch.object(self.env.registry['clickerp.insight.action.run'], '_submit_for_approval', lambda s: False):
            self.assertEqual(self.Run.execute(self.row.id, 'message', {'channel': 'chat'})['state'], 'waiting')
            self.assertNotEqual(self.row.state, 'actioned')
            run = self.row.run_ids
            run._decided(True, self.admin_all)
            self.assertEqual((run.state, self.opened), ('confirm', []), 'penyetuju tidak membuka atau mengirim apa pun')
            result = self.Run.execute(self.row.id, 'message', {'channel': 'chat'}, 'lanjut')
        self.assertEqual((result['state'], result['run'], len(self.opened)), ('confirm', run.id, 1))

    def test_automatic_level_is_refused(self):
        with patch.object(registry.ACTIONS['activity'], 'level', registry.AUTOMATIC), self.assertRaisesRegex(UserError, 'mesin otomasi'):
            self.Run.execute(self.row.id, 'activity', {'summary': 'x', 'date': '2026-01-01'})
        self.assertFalse(self.doc.activity_ids)

    def test_every_action_declares_its_nature(self):
        for act in self.env['clickerp.insight.action'].with_context(active_test=False).search([]):
            with self.subTest(act=act.code):
                self.assertTrue(act.level and act.confirm and act.automation and act.retry and act.module and act.version)

    def test_planned_activity_moves_down(self):
        self.broken = 'Belum siap'
        self.doc.activity_schedule('mail.mail_activity_data_todo', summary='Telepon', user_id=self.sari.id)
        actions = {a['key']: i for i, a in enumerate(self._detail()['actions'])}
        self.assertGreater(actions['activity:'], actions['open:'])

    def test_summary_lists_documents(self):
        summary = self.Insight.create({'user_id': self.sari.id, 'code': 'uji_ringkas', 'title': 'Ringkas', 'severity': 'info', 'res_model': MODEL, 'domain': [['id', 'in', [self.doc.id, self.boss.id]]]})
        out = self.env['clickerp.insight.workspace'].with_user(self.sari).get_detail(summary.id)
        self.assertEqual({r['name']: r['insight_id'] for r in out['records']}, {'Berkas A': self.row.id, 'Berkas Induk': False})
        self.assertFalse(out['actions'])

    def test_expected_result_keeps_old_versions_valid(self):
        self.assertNotIn('expected', self.rule.current_version_id.definition)
        self.assertFalse(self.rule.has_changes)
        self.rule.expected = '{name} beres'
        self.assertTrue(self.rule.has_changes)
        self.rule.action_activate()
        self.Engine._evaluate(self.rule)
        self.assertEqual(self._detail()['expected'], 'Berkas A beres')

    def test_feed_has_a_primary_action(self):
        item = next(i for i in self.env['clickerp.insight'].with_user(self.sari).get_feed()['items'] if i['id'] == self.row.id)
        self.assertEqual(item['primary'], {'code': 'message', 'name': 'Siapkan pesan', 'direct': True})


@tagged(*TAGS)
class TestContext(InsightCase):

    def _ai(self, answer=None, error=None, configured=True):
        Service = self.env.registry['clickerp.ai.service']

        def ask(service, *args, **kwargs):
            if error:
                raise error
            return answer
        return patch.multiple(Service, is_configured=lambda s: configured, ask_text=ask)

    def test_answers_and_root_cause(self):
        doc = self._doc(parent_id=self.boss.id)
        out = self.env['clickerp.insight.context'].with_user(self.sari).resolve(MODEL, doc.id)
        self.assertIn('tahap Baru', out['answers']['what'][0]['text'])
        self.assertIn('Berkas Induk', out['answers']['cause'][0]['text'])
        self.assertIn('Budi Uji', out['answers']['cause'][0]['text'])
        self.assertEqual(out['answers']['cause'][0]['kind'], 'inference')
        self.assertIn('Kurang: nomor telepon', [w['text'] for w in out['answers']['why']])
        self.assertEqual([s['text'] for s in out['answers']['next']], ['Lengkapi: nomor telepon', 'Lengkapi berkas'])
        self.assertEqual([p['text'] for p in out['answers']['who']], ['Sari Uji', 'Budi Uji'])
        self.assertTrue(all(row['kind'] in ('fact', 'inference', 'prediction') for rows in out['answers'].values() for row in rows))

    def test_hidden_neighbours_are_only_counted(self):
        other = self.env['res.company'].create({'name': 'PT Lain Uji'})
        doc = self._doc()
        secret = self._doc('Berkas Rahasia', ref='proses')
        self.env.cr.execute('UPDATE res_partner SET parent_id = %s WHERE id = %s', [secret.id, doc.id])
        self.env.cr.execute('UPDATE res_partner SET company_id = %s WHERE id = %s', [other.id, secret.id])
        self.env.invalidate_all()
        out = self.env['clickerp.insight.context'].with_user(self.sari).resolve(MODEL, doc.id)
        self.assertEqual(out['hidden'], 1)
        self.assertNotIn('Rahasia', json.dumps(out['answers']) + json.dumps(out['related']))
        self.assertIn('bagian lain', out['answers']['cause'][0]['text'])
        with self.assertRaises(AccessError):
            self.env['clickerp.insight.context'].with_user(self.sari).resolve(MODEL, secret.id)
        with self.assertRaises(UserError):
            self.env['clickerp.insight.context'].with_user(self.sari).resolve('ir.config_parameter', 1)

    def test_process_reading(self):
        Process, doc = self.env['clickerp.insight.process'], self._doc(phone='021')
        then = fields.Datetime.now() - timedelta(days=5)
        Process._note_move(doc, False, 'baru', then)
        state = Process._states(doc)[doc.id]
        self.assertEqual((state['stage_days'], state['stalled'], state['missing'], state['unusual']), (5, True, 0, False))
        doc.ref = 'selesai'
        Process._note_move(doc, 'baru', 'selesai', fields.Datetime.now())
        Process._note_move(doc, 'baru', 'selesai', fields.Datetime.now())
        moves = self.env['clickerp.insight.transition'].search([('res_model', '=', MODEL), ('res_id', '=', doc.id)])
        self.assertEqual(len(moves), 2, 'peristiwa ganda dicatat sekali')
        self.assertTrue(Process._states(doc)[doc.id]['irregular'])
        with self.assertRaises(AccessError):
            self.env['clickerp.insight.transition'].sudo().create({'process': 'uji', 'res_model': MODEL, 'res_id': doc.id, 'after': 'baru', 'at': then})

    def test_unusual_needs_enough_samples(self):
        Process, now = self.env['clickerp.insight.process'], fields.Datetime.now()
        doc = self._doc()
        Process._note_move(doc, False, 'baru', now - timedelta(days=9))
        for i in range(20):
            if i == 19:
                self.assertFalse(Process._states(doc)[doc.id]['unusual'], '19 contoh belum cukup')
            done = self._doc(f'Contoh {i}', ref='proses')
            Process._note_move(done, False, 'baru', now - timedelta(days=11))
            Process._note_move(done, 'baru', 'proses', now - timedelta(days=10))
        state = Process._states(doc)[doc.id]
        self.assertTrue(state['unusual'])
        self.assertIn('20 dokumen', state['unusual_note'])

    def test_ai_is_optional_and_checked(self):
        rule, doc = self._rule(), self._doc()
        self.Engine._evaluate(rule)
        row, Context = self._rows(doc), self.env['clickerp.insight.context'].with_user(self.sari)
        plain = Context.explain(row.id)
        self.assertIn('Berkas A bernilai 5', plain['text'])
        for config, source in (({'configured': False}, 'rules'), ({'error': RuntimeError('mati')}, 'rules'), ({'answer': 'Kerugiannya 250 juta.'}, 'rules'), ({'answer': ''}, 'rules'), ({'answer': 'Nilainya 5, periksa berkasnya.'}, 'ai')):
            with self.subTest(config=config), self._ai(**config):
                out = Context.explain(row.id, use_ai=True)
                self.assertEqual(out['source'], source)
                self.assertTrue(out['note'])
                if source == 'rules':
                    self.assertEqual(out['text'], plain['text'])
        self.assertEqual(row.state, 'new', 'penjelasan tidak mengubah keputusan')
