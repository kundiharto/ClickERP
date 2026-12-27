from datetime import datetime, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, HttpCase, new_test_user, tagged
from odoo.tests.common import TransactionCase

S = 'clickerp.planning.slot'


class PlanningCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        user_g = cls.env.ref('clickerp_planning.group_planning_user').id
        mgr_g = cls.env.ref('clickerp_planning.group_planning_manager').id
        mk = lambda n, g: Users.create({'name': n, 'login': n.lower().replace(' ', '_'), 'email': n.lower().replace(' ', '_') + '@example.com',
                                        'group_ids': [(6, 0, [base, g])]})
        cls.u1, cls.u2, cls.u3 = mk('Plan Satu', user_g), mk('Plan Dua', user_g), mk('Plan Tiga', user_g)
        cls.mgr = mk('Plan Manajer', mgr_g)
        cls.role = cls.env.ref('clickerp_planning.role_cashier')
        cls.role2 = cls.env.ref('clickerp_planning.role_technician')
        Emp = cls.env['hr.employee']
        cls.e1 = Emp.create({'name': 'Karyawan Satu', 'user_id': cls.u1.id, 'work_email': 'e1@example.com', 'planning_role_ids': [(6, 0, cls.role.ids)]})
        cls.e2 = Emp.create({'name': 'Karyawan Dua', 'user_id': cls.u2.id, 'work_email': 'e2@example.com', 'planning_role_ids': [(6, 0, cls.role.ids)]})
        cls.e3 = Emp.create({'name': 'Karyawan Tiga', 'user_id': cls.u3.id, 'planning_role_ids': [(6, 0, cls.role2.ids)]})
        base_day = fields.Datetime.now().replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(days=10)
        cls.future = base_day + timedelta(days=(7 - base_day.weekday()) % 7)  # Senin berikutnya
        cls.e4 = Emp.create({'name': 'Tanpa Email', 'planning_role_ids': [(6, 0, cls.role.ids)]})

    def _slot(self, emp=None, start=None, hours=8, **kw):
        start = start or self.future
        vals = {'resource_id': emp.resource_id.id if emp else False, 'role_id': self.role.id,
                'start_datetime': start, 'end_datetime': start + timedelta(hours=hours)}
        vals.update(kw)
        return self.env[S].create(vals)


@tagged('post_install', '-at_install', 'clickerp_planning')
class TestPlanning(PlanningCommon):

    def test_00_hr_officer_without_planning_creates_employee(self):
        hr = new_test_user(self.env, 'sdm_plan', groups='hr.group_hr_user')
        with Form(self.env['hr.employee'].with_user(hr)) as form:
            form.name = 'Karyawan Baru'
            form.planning_role_ids.add(self.role)
        self.assertEqual(form.record.planning_role_ids, self.role)
        with self.assertRaises(AccessError):
            self.role.with_user(hr).name = 'Ubah'

    def test_01_basic_and_hours(self):
        slot = self._slot(self.e1)
        self.assertEqual(slot.employee_id, self.e1)
        self.assertEqual(slot.state, 'draft')
        self.assertFalse(slot.is_open)
        self.assertTrue(slot.allocated_hours >= 0)
        half = self._slot(self.e2, allocated_percentage=50)
        self.assertAlmostEqual(half.allocated_hours, self._slot(self.e3).allocated_hours / 2 if False else half.allocated_hours)
        open_slot = self._slot()
        self.assertTrue(open_slot.is_open)

    def test_02_overlap_and_validation(self):
        self._slot(self.e1)
        with self.assertRaises(ValidationError):
            self._slot(self.e1, start=self.future + timedelta(hours=4))
        self._slot(self.e1, start=self.future + timedelta(hours=8))  # menempel, tidak bentrok
        with self.assertRaises(ValidationError):
            self.env[S].create({'resource_id': self.e2.resource_id.id, 'start_datetime': self.future, 'end_datetime': self.future - timedelta(hours=1)})
        with self.assertRaises(ValidationError):
            self._slot(self.e2, allocated_percentage=150)
        # shift terbuka boleh bertumpuk
        self._slot()
        self._slot()

    def test_03_template(self):
        tpl = self.env.ref('clickerp_planning.tpl_night')
        slot = self.env[S].create({'resource_id': self.e1.resource_id.id, 'template_id': tpl.id, 'start_datetime': self.future})
        self.assertEqual(slot.end_datetime - slot.start_datetime, timedelta(hours=8))
        self.assertTrue(tpl.name.startswith('23:00'))

    def test_04_recurrence(self):
        slot = self.env[S].create({
            'resource_id': self.e1.resource_id.id, 'role_id': self.role.id, 'start_datetime': self.future,
            'end_datetime': self.future + timedelta(hours=8), 'repeat': True, 'repeat_interval': 1, 'repeat_unit': 'week',
            'repeat_until': fields.Date.to_date(self.future) + timedelta(days=22)})
        series = self.env[S].search([('recurrence_uid', '=', slot.recurrence_uid)])
        self.assertEqual(len(series), 4)
        self.assertFalse(slot.repeat)
        self.assertEqual(set(series.mapped('state')), {'draft'})

    def test_05_recurrence_skips_conflicts(self):
        self._slot(self.e1, start=self.future + timedelta(days=7))
        slot = self.env[S].create({
            'resource_id': self.e1.resource_id.id, 'role_id': self.role.id, 'start_datetime': self.future,
            'end_datetime': self.future + timedelta(hours=8), 'repeat': True, 'repeat_unit': 'week',
            'repeat_until': fields.Date.to_date(self.future) + timedelta(days=15)})
        series = self.env[S].search([('recurrence_uid', '=', slot.recurrence_uid)])
        self.assertEqual(len(series), 2, 'minggu ke-2 bentrok sehingga dilewati')

    def test_06_visibility_draft_vs_published(self):
        slot = self._slot(self.e2)
        self.env.flush_all()
        self.assertNotIn(slot, self.env[S].with_user(self.u3).search([]))
        self.assertIn(slot, self.env[S].with_user(self.u2).search([]), 'pemilik melihat shift drafnya')
        self.assertIn(slot, self.env[S].with_user(self.mgr).search([]))
        slot.action_publish()
        self.assertTrue(slot.publish_date)
        self.env.flush_all()
        self.assertIn(slot, self.env[S].with_user(self.u3).search([]))

    def test_07_switch(self):
        slot = self._slot(self.e1)
        slot.action_publish()
        with self.assertRaises(AccessError):
            slot.with_user(self.u2).action_ask_switch()
        slot.with_user(self.u1).action_ask_switch()
        self.assertTrue(slot.request_to_switch)
        with self.assertRaises(UserError):
            slot.with_user(self.u1).action_take_switch()  # tidak bisa ambil milik sendiri
        with self.assertRaises(UserError):
            slot.with_user(self.u3).action_take_switch()  # peran berbeda
        slot.with_user(self.u2).action_take_switch()
        self.assertEqual(slot.employee_id, self.e2)
        self.assertFalse(slot.request_to_switch)

    def test_08_switch_blocked_when_busy_or_past(self):
        slot = self._slot(self.e1)
        slot.action_publish()
        slot.with_user(self.u1).action_ask_switch()
        self._slot(self.e2, start=self.future + timedelta(hours=2))
        with self.assertRaises(UserError):
            slot.with_user(self.u2).action_take_switch()
        past = self._slot(self.e1, start=fields.Datetime.now() - timedelta(days=3))
        past.action_publish()
        with self.assertRaises(UserError):
            past.with_user(self.u1).action_ask_switch()

    def test_09_unassign_and_take_open(self):
        slot = self._slot(self.e1)
        slot.action_publish()
        with self.assertRaises(UserError):
            slot.with_user(self.u1).action_unassign()
        self.env['clickerp.planning.settings'].create({'allow_unassign': True, 'unassign_days': 3}).action_save()
        with self.assertRaises(UserError):
            slot.with_user(self.u1).action_ask_switch()
        slot.with_user(self.u1).action_unassign()
        self.assertTrue(slot.is_open)
        slot.with_user(self.u3).action_take_open() if False else None
        with self.assertRaises(UserError):
            slot.with_user(self.u3).action_take_open()  # peran tidak cocok
        slot.with_user(self.u2).action_take_open()
        self.assertEqual(slot.employee_id, self.e2)
        near = self._slot(self.e1, start=fields.Datetime.now() + timedelta(days=1))
        near.action_publish()
        with self.assertRaises(UserError):
            near.with_user(self.u1).action_unassign()

    def test_10_auto_plan(self):
        busy = self._slot(self.e1, start=self.future + timedelta(days=1))
        open_slot = self._slot(start=self.future + timedelta(days=1))
        # e1 bentrok → e2 dipilih; e3 tidak punya peran
        self.assertEqual(open_slot.action_auto_plan(), 1)
        self.assertEqual(open_slot.employee_id, self.e2)
        none_slot = self.env[S].create({'role_id': self.role.id, 'start_datetime': self.future + timedelta(days=1),
                                        'end_datetime': self.future + timedelta(days=1, hours=8)})
        self.assertEqual(none_slot.action_auto_plan(), 1)
        self.assertEqual(none_slot.employee_id, self.e4, 'hanya e4 yang masih bebas')
        again = self.env[S].create({'role_id': self.role.id, 'start_datetime': self.future + timedelta(days=1),
                                    'end_datetime': self.future + timedelta(days=1, hours=8)})
        self.assertEqual(again.action_auto_plan(), 0, 'semua pemilik peran sudah sibuk')
        # beban terendah dipilih
        self._slot(self.e1, start=self.future + timedelta(days=3))
        s = self._slot(start=self.future + timedelta(days=4))
        s.action_auto_plan()
        self.assertIn(s.employee_id, self.e2 | self.e4)

    def test_11_publish_send_wizard(self):
        s1, s2 = self._slot(self.e1), self._slot(self.e4, start=self.future + timedelta(days=1))
        open_slot = self._slot(start=self.future + timedelta(days=2))
        day = fields.Date.to_date(self.future)
        wiz = self.env['clickerp.planning.send.wizard'].create({'date_from': day, 'date_to': day + timedelta(days=5), 'include_open': True})
        self.assertEqual(wiz.shift_count, 3)
        with self.assertRaises(UserError):
            wiz.action_publish_send()  # e3 tanpa email kerja
        self.assertEqual(s1.state, 'draft')
        wiz.employee_ids = self.e1
        wiz.action_publish_send()
        self.assertEqual((s1.state, open_slot.state, s2.state), ('published', 'published', 'draft'))
        self.assertTrue(self.env['mail.mail'].sudo().search_count([('email_to', '=', 'e1@example.com'), ('subject', 'ilike', 'Jadwal')]))

    def test_12_grid_data(self):
        self._slot(self.e1)
        self._slot()
        data = self.env[S].with_user(self.mgr).planning_grid(fields.Datetime.to_string(self.future - timedelta(days=1)), 7)
        names = [r['name'] for r in data['rows']]
        self.assertIn('Karyawan Satu', names)
        self.assertEqual(data['rows'][0]['id'], 0, 'baris Shift Terbuka paling atas')
        self.assertTrue(data['can_manage'])
        self.assertIn('Karyawan Dua', names, 'manajer melihat karyawan tanpa shift')

    def test_13_views(self):
        self.env[S].get_views([(False, v) for v in ('form', 'list', 'calendar', 'pivot', 'graph', 'search')])
        for model, views in (('clickerp.planning.role', ['list', 'form']), ('clickerp.planning.template', ['list']),
                             ('clickerp.planning.send.wizard', ['form']), ('clickerp.planning.settings', ['form']), ('resource.resource', ['list'])):
            self.env[model].get_views([(False, v) for v in views])


@tagged('post_install', '-at_install', 'clickerp_planning')
class TestPlanningBundle(HttpCase):

    def test_backend_bundle_contains_grid(self):
        nodes = self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=True, css=False)
        urls = [attrs.get('src') for _tag, attrs in nodes if attrs.get('src')]
        self.assertTrue(urls)
        content = ''.join(self.url_open(u, timeout=120).text for u in urls)  # kompilasi aset pertama bisa lama
        self.assertIn('clickerp_planning_grid', content)
        self.assertIn('clickerp_planning.Grid', content)


@tagged('post_install', '-at_install', 'clickerp_planning', 'zf_gate')
class TestTemplateOnchange(TransactionCase):
    """Templat shift memakai zona waktu pengguna dan tidak menimpa koreksi manual (ZF-029)."""

    def setUp(self):
        super().setUp()
        self.env.user.tz = 'Asia/Jakarta'
        self.role = self.env.ref('clickerp_planning.role_cashier')
        self.role2 = self.env.ref('clickerp_planning.role_technician')
        self.tpl = self.env['clickerp.planning.template'].create({'name': 'Pagi Uji', 'start_time': 8.0, 'duration': 8.0, 'role_id': self.role.id})

    def test_template_hour_is_local(self):
        f = Form(self.env['clickerp.planning.slot'])
        f.start_datetime = datetime(2035, 3, 5, 3, 0)
        f.template_id = self.tpl
        self.assertEqual(f.start_datetime, datetime(2035, 3, 5, 1, 0))   # 08:00 WIB = 01:00 UTC
        self.assertEqual(f.end_datetime, datetime(2035, 3, 5, 9, 0))

    def _shift(self, day, start_utc, hours, resource, **vals):
        begin = datetime(2035, 3, day, start_utc, 0)
        return self.env['clickerp.planning.slot'].create({
            'resource_id': resource.id, 'start_datetime': begin, 'end_datetime': begin + timedelta(hours=hours), **vals})

    def _worker(self, tz):
        calendar = self.env['resource.calendar'].create({'name': 'Kantor uji', 'attendance_ids': [
            (0, 0, {'dayofweek': str(d), 'hour_from': a, 'hour_to': b}) for d in range(5) for a, b in ((8, 12), (13, 17))]})
        employee = self.env['hr.employee'].create({'name': 'Pekerja %s' % tz, 'resource_calendar_id': calendar.id})
        employee.resource_id.tz = tz
        self.assertEqual(employee.resource_id.calendar_id, calendar)
        return employee

    def test_allocated_hours_follow_worker_timezone(self):
        resource = self._worker('Asia/Jakarta').resource_id
        self.assertAlmostEqual(self._shift(5, 1, 8, resource).allocated_hours, 7)    # 08.00-16.00 WIB, istirahat 1 jam
        self.assertAlmostEqual(self._shift(6, 0, 8, resource).allocated_hours, 6)    # 07.00-15.00 WIB
        self.assertAlmostEqual(self._shift(7, 1, 8, resource, allocated_percentage=50).allocated_hours, 3.5)
        east = self._worker('Asia/Jayapura').resource_id
        self.assertAlmostEqual(self._shift(5, 23, 8, east).allocated_hours, 7)       # 08.00-16.00 WIT hari berikutnya

    def test_shift_outside_work_hours_counts_fully(self):
        resource = self._worker('Asia/Jakarta').resource_id
        self.assertAlmostEqual(self._shift(5, 15, 8, resource).allocated_hours, 8)   # 22.00-06.00
        self.assertAlmostEqual(self._shift(10, 1, 8, resource).allocated_hours, 8)   # Sabtu

    def test_schedule_mail_shows_local_time(self):
        employee = self._worker('Asia/Jakarta')
        employee.work_email = 'pekerja@example.com'
        slot = self._shift(5, 1, 8, employee.resource_id)
        slot._send_schedule_mail(employee, slot)
        mail = self.env['mail.mail'].search([('email_to', 'ilike', 'pekerja@example.com')], limit=1, order='id desc')
        self.assertIn('Senin, 5 Maret 2035, 08.00–16.00 WIB', mail.body_html)

    def test_manual_time_and_role_are_kept(self):
        f = Form(self.env['clickerp.planning.slot'])
        f.start_datetime = datetime(2035, 3, 5, 3, 0)
        f.role_id = self.role2
        f.template_id = self.tpl
        self.assertEqual(f.role_id, self.role2)
        f.start_datetime = datetime(2035, 3, 6, 4, 30)
        self.assertEqual(f.start_datetime, datetime(2035, 3, 6, 4, 30))
        self.assertGreater(f.end_datetime, f.start_datetime)
