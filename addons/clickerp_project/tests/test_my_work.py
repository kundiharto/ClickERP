from datetime import timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_project')
class TestMyWork(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.me = new_test_user(cls.env, 'pekerja.uji', groups='base.group_user', tz='Asia/Jakarta')
        cls.other = new_test_user(cls.env, 'rekan.uji', groups='base.group_user', tz='Asia/Jakarta')
        cls.env['project.task'].search([('user_ids', 'in', (cls.me | cls.other).ids)]).unlink()   # tugas sambutan bawaan untuk akun baru
        cls.Work = cls.env['clickerp.my.work'].with_user(cls.me)
        cls.today = fields.Date.context_today(cls.Work)
        cls.project = cls.env.ref('clickerp_project.project_followup')

    def task(self, name='Tugas', days=None, users=None, **vals):
        deadline = fields.Datetime.to_datetime(self.today) + timedelta(days=days, hours=3) if days is not None else False
        return self.env['project.task'].create({'name': name, 'project_id': self.project.id, 'user_ids': [(6, 0, (users or self.me).ids)], 'date_deadline': deadline, **vals})

    def items(self, kind=None):
        return {i['title']: i for i in self.Work.get_items()['items'] if not kind or i['kind'] == kind}

    def test_buckets_and_order(self):
        for name, days in (('Nanti', 30), ('Besok', 1), ('Telat', -2), ('Kini', 0), ('Bebas', None)):
            self.task(name, days)
        self.task('Milik rekan', 0, users=self.other)
        self.task('Sudah selesai', 0, state='1_done')
        items = self.items('task')
        self.assertEqual([(n, i['bucket']) for n, i in items.items()], [('Telat', 'late'), ('Kini', 'today'), ('Besok', 'week'), ('Nanti', 'later'), ('Bebas', 'none')])
        self.assertEqual((items['Telat']['date_label'], items['Besok']['date_label']), ('Lewat 2 hari', 'Besok'))

    def test_deadline_uses_user_timezone(self):
        """Pukul 23.00 UTC sudah menjadi hari berikutnya di Jakarta."""
        self.task('Larut', 0).date_deadline = fields.Datetime.to_datetime(self.today) - timedelta(hours=1)
        self.assertEqual(self.items()['Larut']['bucket'], 'today')

    def test_done_and_undo(self):
        task = self.task(days=0)
        undo = self.Work.mark_done('task', task.id)['undo']
        self.assertTrue(task.is_closed)
        self.assertNotIn('Tugas', self.items())
        self.Work.reopen(task.id, undo)
        self.assertEqual(task.state, '01_in_progress')

    def test_blocked_task_cannot_be_closed(self):
        self.project.allow_task_dependencies = True
        first = self.task('Pertama')
        second = self.task('Kedua')
        second.depend_on_ids = first
        self.assertEqual(self.items()['Kedua']['chip'], 'Menunggu tugas lain')
        with self.assertRaises(UserError):
            self.Work.mark_done('task', second.id)

    def test_snooze(self):
        late, ahead = self.task('Lama', -5), self.task('Depan', 3)
        self.Work.snooze('task', late.id, 1)
        self.Work.snooze('task', ahead.id, 7)
        items = self.items()
        self.assertEqual(items['Lama']['date'], fields.Date.to_string(self.today + timedelta(days=1)))
        self.assertEqual(items['Depan']['date'], fields.Date.to_string(self.today + timedelta(days=10)))
        for days in (0, 31):
            with self.assertRaises(UserError):
                self.Work.snooze('task', late.id, days)

    def test_only_own_work(self):
        task = self.task(users=self.other)
        activity = self.me.partner_id.activity_schedule('mail.mail_activity_data_todo', summary='Milik rekan', user_id=self.other.id)
        for kind, res_id in (('task', task.id), ('activity', activity.id), ('approval', 1)):
            with self.assertRaises(UserError):
                self.Work.mark_done(kind, res_id)

    def test_activity(self):
        partner = self.env['res.partner'].create({'name': 'Toko Uji'})
        activity = partner.activity_schedule('mail.mail_activity_data_todo', summary='Hubungi toko', date_deadline=self.today, user_id=self.me.id)
        item = self.items('activity')['Hubungi toko']
        self.assertEqual((item['model'], item['res_id'], item['origin']), ('res.partner', partner.id, 'Toko Uji'))
        self.Work.snooze('activity', activity.id, 1)
        self.assertEqual(activity.date_deadline, self.today + timedelta(days=1))
        self.Work.mark_done('activity', activity.id)
        self.assertNotIn('Hubungi toko', self.items())

    def test_approval_listed_once(self):
        category = self.env['clickerp.approval.category'].create({'name': 'Izin Uji', 'approver_ids': [(0, 0, {'user_id': self.me.id, 'required': True})]})
        request = self.env['clickerp.approval.request'].create({'name': 'Minta izin', 'category_id': category.id, 'request_owner_id': self.env.uid})
        request.action_confirm()
        found = [i for i in self.Work.get_items()['items'] if i['res_id'] == request.id and i['model'] == request._name]
        self.assertEqual([i['kind'] for i in found], ['approval'])
        self.assertFalse(found[0]['can_done'])
        self.assertEqual(found[0]['bucket'], 'today', 'keputusan ditunggu hari ini')

    def test_approval_late_after_one_working_day(self):
        category = self.env['clickerp.approval.category'].create({'name': 'Izin Tenggat', 'approver_ids': [(0, 0, {'user_id': self.me.id, 'required': True})]})
        request = self.env['clickerp.approval.request'].create({'name': 'Minta izin tenggat', 'category_id': category.id, 'request_owner_id': self.env.uid})
        request.action_confirm()
        line = request.approver_ids
        self.assertTrue(line.asked_at)
        # Senin 7 Desember 2026 sampai Senin berikutnya; diminta pukul 10.00 WIB
        for asked, today, bucket in (('2026-12-07', '2026-12-08', 'today'), ('2026-12-07', '2026-12-09', 'late'), ('2026-12-11', '2026-12-14', 'today'),
                                     ('2026-12-11', '2026-12-15', 'late'), ('2026-12-12', '2026-12-14', 'today')):
            line.sudo().asked_at = f'{asked} 03:00:00'
            with freeze_time(f'{today} 04:00:00'):
                item = next(i for i in self.Work.get_items()['items'] if i['res_id'] == request.id and i['kind'] == 'approval')
            self.assertEqual(item['bucket'], bucket, f'diminta {asked}, dibuka {today}')

    def test_private_task(self):
        self.Work.add_private('  Beli tinta ')
        self.assertEqual(self.items()['Beli tinta']['sub'], 'Tugas pribadi')
        with self.assertRaises(UserError):
            self.Work.add_private(' ')

    def test_portal_is_refused(self):
        portal = new_test_user(self.env, 'portal.uji', groups='base.group_portal')
        with self.assertRaises(UserError):
            self.env['clickerp.my.work'].with_user(portal).get_items()
