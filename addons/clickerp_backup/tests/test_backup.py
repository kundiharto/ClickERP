from datetime import datetime, timedelta

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

NIGHT = datetime(2026, 12, 28, 18, 5)       # 29 Desember 01.05 WIB


@tagged('post_install', '-at_install', 'clickerp_backup')
class TestBackup(TransactionCase):
    """Aplikasi yang meminta dan mengawasi; layanan di luar yang mengerjakan. Di sini layanannya ditirukan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(cls.env, 'admin_cadangan_uji', groups='base.group_system')
        cls.staff = new_test_user(cls.env, 'staf_cadangan_uji', groups='base.group_user')
        cls.policy = cls.env['clickerp.backup.policy']._current()
        cls.Run = cls.env['clickerp.backup.run']
        cls.Run.search([]).unlink()
        cls.policy.write({'enabled': True, 'hour': 1.0, 'tz': 'Asia/Jakarta', 'warn_days': 2, 'test_monthly': False})

    def at(self, moment):
        freezer = freeze_time(moment)
        freezer.start()
        self.addCleanup(freezer.stop)
        self.policy.service_seen = moment

    def cron(self):
        self.policy._cron_backup()
        return self.Run.search([], order='id')

    def finish(self, run, state='done', **values):
        now = datetime.now()
        run.write({'state': state, 'started': now, 'finished': now, 'name': 'clickerp-20261229-0105', 'free_bytes': 50e9, **values})

    # ------------------------------------------------------------------ jadwal
    def test_one_request_each_night(self):
        self.at(NIGHT - timedelta(minutes=10))
        self.finish(self.Run.create({'kind': 'backup', 'policy_id': self.policy.id}))     # malam sebelumnya sudah beres
        self.assertEqual(len(self.cron()), 1, 'belum jam satu')
        self.at(NIGHT)
        run = self.cron()[-1]
        self.assertEqual((run.kind, run.state, run.keep_daily, run.keep_weekly, run.keep_monthly), ('backup', 'requested', 7, 4, 6))
        self.assertEqual(len(self.cron()), 2, 'yang masih berjalan tidak diminta lagi')
        self.finish(run)
        self.assertEqual(len(self.cron()), 2)
        self.at(NIGHT + timedelta(days=1))
        self.assertEqual(len(self.cron()), 3)

    def test_a_night_with_the_server_off_is_caught_up(self):
        self.at(NIGHT)
        self.finish(self.cron())
        self.at(NIGHT + timedelta(days=1, hours=8))
        self.assertEqual(self.cron()[-1].state, 'requested')

    def test_failure_is_retried_after_an_hour(self):
        self.at(NIGHT)
        self.finish(self.cron(), 'failed', error='Ruang disk tinggal 1 MB')
        self.at(NIGHT + timedelta(minutes=30))
        self.assertEqual(len(self.cron()), 1)
        self.at(NIGHT + timedelta(minutes=70))
        self.assertEqual(len(self.cron()), 2)

    def test_switched_off(self):
        self.at(NIGHT)
        self.policy.enabled = False
        self.assertFalse(self.cron())
        self.assertEqual(self.policy.health, 'off')

    def test_an_unanswered_request_becomes_a_failure(self):
        self.at(NIGHT)
        run = self.cron()
        self.at(NIGHT + timedelta(minutes=40))
        self.policy.service_seen = NIGHT - timedelta(days=1)
        self.cron()
        self.assertEqual(run.state, 'failed')
        self.assertIn('layanan', run.error.lower())
        self.assertEqual(len(self.Run.search([('state', '=', 'requested')])), 0, 'tidak menumpuk permintaan selama layanannya mati')

    def test_trial_restore_follows_the_nightly_backup_once_a_month(self):
        self.at(NIGHT)
        self.policy.test_monthly = True
        self.finish(self.cron())
        trial = self.cron()[-1]
        self.assertEqual((trial.kind, trial.state), ('restore_test', 'requested'))
        self.finish(trial)
        self.at(NIGHT + timedelta(days=1))
        self.finish(self.cron()[-1])
        self.assertEqual(self.cron()[-1].kind, 'backup')
        self.at(NIGHT + timedelta(days=31))
        self.finish(self.cron()[-1])
        self.assertEqual(self.cron()[-1].kind, 'restore_test')

    def test_trial_restore_waits_for_the_night(self):
        self.at(NIGHT + timedelta(hours=9))
        self.policy.test_monthly = True
        self.finish(self.cron())
        self.assertEqual(self.cron().mapped('kind'), ['backup'], 'memulihkan 1,8 GB di jam kerja memperlambat semua orang')

    # ------------------------------------------------------------------ keadaan
    def test_health(self):
        self.at(NIGHT)
        self.assertEqual(self.policy.health, 'never')
        run = self.cron()
        self.finish(run)
        self.assertEqual(self.policy.health, 'ok')
        self.assertEqual(self.policy.last_backup, run.finished)
        self.at(NIGHT + timedelta(days=2, hours=1))
        self.assertEqual(self.policy.health, 'late')
        self.policy.service_seen = NIGHT
        self.assertEqual(self.policy.health, 'service')
        self.assertTrue(self.policy.health_note)

    def test_attention_without_losing_the_backup(self):
        self.at(NIGHT)
        self.finish(self.cron(), damaged_count=2)
        self.assertEqual(self.policy.health, 'warning')
        self.assertIn('2 lampiran', self.policy.health_note)
        run = self.Run.create({'kind': 'backup', 'policy_id': self.policy.id})
        self.finish(run, second_place='absent')
        self.assertEqual(self.policy.health, 'warning')
        run = self.Run.create({'kind': 'backup', 'policy_id': self.policy.id})
        self.finish(run, second_place='ok')
        self.assertEqual(self.policy.health, 'ok')
        self.finish(self.Run.create({'kind': 'restore_test', 'policy_id': self.policy.id}), 'failed', error='Jumlah isinya berbeda')
        self.assertEqual(self.policy.health, 'warning')
        self.assertIn('Jumlah isinya berbeda', self.policy.health_note)

    def test_the_second_place_and_its_lock(self):
        self.at(NIGHT)
        self.cron()
        for place, health, said in (('sealed', 'ok', ''), ('mixed', 'warning', 'belum bersandi'), ('badkey', 'warning', 'kunci')):
            run = self.Run.create({'kind': 'backup', 'policy_id': self.policy.id})
            self.finish(run, second_place=place)
            self.assertEqual(self.policy.health, health, place)
            self.assertIn(said, self.policy.health_note.lower())

    def test_only_administrators_are_told(self):
        self.at(NIGHT)
        found = self._card(self.admin)
        self.assertEqual(found['severity'], 'critical')
        self.assertFalse(self._card(self.staff))
        self.finish(self.cron())
        self.assertFalse(self._card(self.admin))

    def _card(self, user):
        from odoo.addons.clickerp_backup.models.insight import backup_attention
        env = self.env(user=user)
        return backup_attention(env) if env['clickerp.backup.policy'].has_access('read') else None

    # ------------------------------------------------------------------ tombol dan izin
    def test_now_button(self):
        self.at(NIGHT)
        policy = self.policy.with_user(self.admin)
        policy.action_backup_now()
        self.assertEqual(self.Run.search([]).mapped('state'), ['requested'])
        with self.assertRaises(UserError):
            policy.action_backup_now()
        self.finish(self.Run.search([]))
        policy.action_test_restore()
        self.assertEqual(self.Run.search([], order='id')[-1].kind, 'restore_test')

    def test_button_explains_when_the_service_is_off(self):
        self.at(NIGHT)
        self.policy.service_seen = False
        with self.assertRaisesRegex(UserError, 'docker-compose'):
            self.policy.with_user(self.admin).action_backup_now()

    def test_nothing_to_restore_yet(self):
        self.at(NIGHT)
        with self.assertRaises(UserError):
            self.policy.with_user(self.admin).action_test_restore()

    def test_history_is_not_editable(self):
        self.at(NIGHT)
        run = self.cron()
        self.finish(run, 'failed')
        with self.assertRaises(AccessError):
            run.with_user(self.admin).write({'state': 'done'})
        with self.assertRaises(AccessError):
            run.with_user(self.admin).unlink()
        with self.assertRaises(AccessError):
            run.with_user(self.staff).read(['state'])
        with self.assertRaises(AccessError):
            self.policy.with_user(self.staff).read(['enabled'])

    def test_settings_are_checked(self):
        for values in ({'keep_daily': 0}, {'keep_weekly': -1}, {'hour': 24}, {'warn_days': 0}):
            with self.subTest(values=values), self.assertRaises(ValidationError), self.cr.savepoint():
                self.policy.write(values)

    def test_one_policy_only(self):
        self.assertEqual(self.env['clickerp.backup.policy']._current(), self.policy)
        with self.assertRaises(UserError):
            self.env['clickerp.backup.policy'].create({})
