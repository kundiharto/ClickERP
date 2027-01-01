from datetime import datetime

from psycopg2 import errors

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import PerformanceCase, at

AFTER = datetime(2027, 3, 2, 8)


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestGovernance(PerformanceCase):

    def locked(self):
        for day in (1, 2, 3, 4, 5):
            self.finished(day)
        period = self.period()
        with self.clock(AFTER):
            self.env['clickerp.work.scorecard']._aggregate(period)
            period.with_user(self.director)._lock()
        return period

    def test_01_policy_version_is_immutable(self):
        policy = self.env['clickerp.sla.policy'].search([('process_id', '=', self.process.id), ('department_id', '=', False)], limit=1)
        old = policy.current_version_id
        before = self.finished(1)
        with self.assertRaises(UserError):
            old.with_user(self.director).write({'resolution_seconds': 60})
        new = old._origin.browse(policy.with_user(self.director).action_new_version()['res_id']).with_user(self.director)
        new.resolution_hours = 1
        with self.clock(at(3, 0)):
            new.action_activate()
        self.assertEqual((old.state, old.resolution_seconds, new.state), ('retired', 16 * 3600, 'active'))
        after = self.finished(4, hours=2)
        self.assertEqual((before.policy_version_id, before.target_seconds), (old, 16 * 3600))
        self.assertEqual((after.policy_version_id, after.target_seconds, after.breached), (new, 3600, True))

    def test_02_profile_needs_approval_and_full_weights(self):
        hr, _employee = self.make_user('SDM Uji', groups=('targets',))
        profile = self.env['clickerp.kpi.profile'].with_user(hr).create({'name': 'Profil Baru Uji'})
        version = self.env['clickerp.kpi.profile.version'].with_user(hr).create({'profile_id': profile.id})
        with self.assertRaises((errors.CheckViolation, ValidationError)), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            version.speed_weight = 90
            version.flush_recordset()
        version.invalidate_recordset()
        version.action_submit()
        with self.assertRaises(AccessError):
            version.action_approve()
        version.with_user(self.director).action_approve()
        self.assertEqual(version.state, 'active')
        with self.assertRaises(UserError):
            version.write({'min_sample': 1})

    def test_03_target_is_not_retroactive(self):
        Target = self.env['clickerp.kpi.target']
        proposal = Target.with_user(self.boss).create({'metric': 'speed', 'value': 95, 'employee_id': self.staff_employee.id, 'date_from': '2020-01-01', 'company_id': self.company.id})
        with self.assertRaises(AccessError):
            proposal.action_approve()
        proposal.with_user(self.director).action_approve()
        self.assertGreaterEqual(proposal.date_from, Target._fields['date_from'].default(proposal))
        self.assertEqual(Target._value_for('speed', self.staff_employee, proposal.date_from.replace(year=2021), 80), 80)
        self.assertEqual(Target._value_for('speed', self.staff_employee, proposal.date_from, 80), 95)

    def test_04_adjustment_keeps_raw(self):
        instance = self.finished(1, hours=4)
        Adjustment = self.env['clickerp.work.adjustment']
        with self.assertRaises((errors.CheckViolation, errors.NotNullViolation, ValidationError)), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            Adjustment.with_user(self.staff).create({'instance_id': instance.id, 'kind': 'time', 'excluded_hours': 1, 'reason': '  '})
        request = Adjustment.with_user(self.staff).create({'instance_id': instance.id, 'kind': 'time', 'excluded_hours': 1, 'reason': 'Sistem mati'})
        for user in (self.staff, self.boss):
            with self.assertRaises(AccessError):
                request.with_user(user).action_approve()
        with self.clock(at(2, 8)):
            request.with_user(self.director).action_approve()
        self.assertEqual((instance.active_seconds, instance.adjusted_seconds), (4 * 3600, 3600), 'Angka mentah tetap')
        self.assertEqual((request.before['adjusted_seconds'], request.after['adjusted_seconds'], request.decided_by_id), (0, 3600, self.director))
        self.assertIn('Dikeluarkan 1 jam', request.after_text)
        self.assertNotRegex(request.before_text + request.after_text, r'_|True|False', 'Pengguna membaca kalimat, bukan nama kolom')
        self.assertTrue(instance.event_ids.filtered(lambda e: e.kind == 'adjust'))
        with self.assertRaises(UserError):
            request.sudo().unlink()

    def test_04a_decider_gives_fewer_hours(self):
        instance = self.finished(1, hours=4)
        request = self.env['clickerp.work.adjustment'].with_user(self.staff).create({'instance_id': instance.id, 'kind': 'time', 'excluded_hours': 2, 'reason': 'Sistem mati'})
        mine = request.with_user(self.director)
        for user, vals in ((self.staff, {'excluded_hours': 1}), (self.director, {'excluded_hours': 3}), (self.director, {'excluded_hours': 1, 'reason': 'x'}), (self.director, {'kind': 'exclude'})):
            with self.assertRaises(UserError), self.env.cr.savepoint():
                request.with_user(user).write(vals)
        mine.excluded_hours = 1
        self.assertTrue(mine.adjust_changed)
        with self.clock(at(2, 8)):
            mine.action_approve()
        self.assertEqual(instance.adjusted_seconds, 3600)
        change = self.env['clickerp.approval.change'].search([('res_model', '=', request._name), ('res_id', '=', request.id)])
        self.assertEqual((change.asked, change.approved, change.move), ('02.00', '01.00', 'down'))
        told = self.env['mail.notification'].sudo().search([('res_partner_id', '=', self.staff.partner_id.id), ('mail_message_id.res_id', '=', request.id), ('mail_message_id.model', '=', request._name)])
        self.assertEqual(len(told), 1, 'satu kabar, bukan dua')
        self.assertIn('01.00', told.mail_message_id.body)

    def test_04b_both_sides_are_told(self):
        instance = self.finished(1, hours=4)
        kind = self.env.ref('clickerp_performance.activity_adjustment')
        ask = lambda: self.env['clickerp.work.adjustment'].with_user(self.staff).create({'instance_id': instance.id, 'kind': 'note', 'reason': 'Menunggu suku cadang'})
        request = ask()
        waiting = request.sudo().activity_ids.filtered(lambda a: a.activity_type_id == kind)
        self.assertIn(self.director, waiting.user_id)
        self.assertEqual(len(waiting), len(waiting.user_id), 'Satu aktivitas per pemutus')
        self.assertFalse(waiting.user_id & (self.staff | self.boss))
        self.assertIn('Menunggu suku cadang', waiting[0].note)
        request.with_user(self.director).action_reject()
        self.assertFalse(request.sudo().activity_ids)
        told = self.env['mail.notification'].sudo().search([('res_partner_id', '=', self.staff.partner_id.id), ('mail_message_id.res_id', '=', request.id),
                                                            ('mail_message_id.model', '=', request._name)])
        self.assertEqual(len(told), 1)
        self.assertIn('ditolak', told.mail_message_id.body)
        self.boss.sudo().group_ids += self.env.ref('clickerp_performance.group_kpi_adjustments')
        self.assertEqual(ask().sudo().activity_ids.user_id, self.boss, 'Atasannya yang memutuskan bila ia berhak')

    def test_05_nobody_decides_their_own(self):
        instance = self.finished(1, owner=self.director)
        request = self.env['clickerp.work.adjustment'].with_user(self.staff).sudo().create({'instance_id': instance.id, 'kind': 'exclude', 'reason': 'Uji'}).with_user(self.director)
        with self.assertRaises(AccessError):
            request.action_approve()

    def test_06_lock_needs_right_confirmation_and_readiness(self):
        self.finished()
        period = self.period()
        with self.assertRaises(AccessError):
            period.with_user(self.boss)._lock()
        with self.clock(at(10, 8)), self.assertRaises(UserError):
            period.with_user(self.director)._lock()     # belum berakhir
        with self.clock(AFTER), self.assertRaises(UserError):
            self.env['clickerp.kpi.period.lock'].with_user(self.director).create({'period_id': period.id}).action_lock()

    def test_07_locked_is_immutable(self):
        period = self.locked()
        card = self.card(period)
        self.assertEqual((period.state, card.status), ('locked', 'closed_locked'))
        self.assertTrue(card.raw['instances'] and card.raw['policy_versions'] and card.classification_policy_version)
        with self.assertRaises(UserError), self.clock(AFTER):
            period.with_user(self.director).action_recompute()
        with self.assertRaises(AccessError):
            card.with_user(self.director).write({'speed': 1})
        for query in ('UPDATE clickerp_kpi_snapshot SET speed = 1 WHERE id = %s', 'DELETE FROM clickerp_kpi_snapshot WHERE id = %s'):
            with self.assertRaises(errors.CheckViolation), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                self.env.cr.execute(query, [card.id])

    def test_08_correction_creates_revision(self):
        period = self.locked()
        card = self.card(period)
        speed = card.speed
        with self.assertRaises(UserError):
            self.env['clickerp.work.adjustment'].with_user(self.staff).create({'instance_id': self.Instance.browse(card.raw['instances'][0]).id, 'kind': 'exclude', 'reason': 'Uji'})
        request = self.env['clickerp.work.adjustment'].with_user(self.boss).create({'snapshot_id': card.id, 'kind': 'snapshot', 'component': 'speed', 'new_value': 60, 'reason': 'Data ganda'})
        with self.clock(AFTER):
            request.with_user(self.director).action_approve()
        new = self.card(period)
        self.assertEqual((new.revision, new.speed, new.source_snapshot_id, new.status), (1, 60, card, 'closed_locked'))
        self.assertEqual(card.speed, speed)
        self.assertEqual(new.raw['components'], card.raw['components'], 'Angka mentah ikut tersimpan')
        self.assertAlmostEqual(new.composite, card.composite - (speed - 60) * .4, 3)

    def test_09_review_never_changes_scores(self):
        self.env.ref('clickerp_performance.group_kpi_team').invalidate_recordset()
        period = self.locked()
        card = self.card(period)
        before = card.read(['speed', 'throughput', 'quality', 'composite', 'raw'])
        appraisal = self.env['hr.appraisal'].create({'employee_id': self.staff_employee.id, 'manager_ids': [(6, 0, self.boss_employee.ids)], 'company_id': self.company.id})
        appraisal.action_confirm()
        appraisal.with_user(self.boss).action_attach_kpi()
        self.assertEqual(appraisal.kpi_snapshot_id, card)
        Ack = self.env['clickerp.performance.acknowledgement']
        with self.assertRaises(AccessError):
            Ack.with_user(self.boss).create({'appraisal_id': appraisal.id, 'response': 'agree'})
        with self.assertRaises(UserError):
            Ack.with_user(self.staff).create({'appraisal_id': appraisal.id, 'response': 'disagree'})
        ack = Ack.with_user(self.staff).create({'appraisal_id': appraisal.id, 'response': 'disagree', 'comment': 'Ada data yang kurang'})
        with self.assertRaises(UserError):
            ack.write({'response': 'agree'})
        Note = self.env['clickerp.coaching.note']
        note = Note.with_user(self.boss).create({'name': 'Topik', 'employee_id': self.staff_employee.id, 'snapshot_id': card.id, 'company_id': self.company.id})
        self.assertFalse(Note.with_user(self.staff).search([('id', '=', note.id)]), 'Belum dibagikan')
        note.shared = True
        self.assertTrue(Note.with_user(self.staff).search([('id', '=', note.id)]))
        self.assertEqual(card.read(['speed', 'throughput', 'quality', 'composite', 'raw']), before)
        goal = self.env['hr.appraisal.goal'].with_user(self.boss).create({'name': 'Lebih cepat', 'employee_id': self.staff_employee.id, 'is_improvement': True, 'kpi_metric': 'speed', 'kpi_target': 90, 'coaching_note_id': note.id})
        self.assertIn('100', goal.kpi_latest)

    def test_10_overlapping_period(self):
        self.period()
        with self.assertRaises(UserError):
            self.env['clickerp.kpi.period'].create({'name': 'Tumpang', 'date_from': '2027-02-15', 'date_to': '2027-03-15', 'company_id': self.company.id})
