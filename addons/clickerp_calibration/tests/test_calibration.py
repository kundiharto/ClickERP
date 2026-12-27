from datetime import timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.clickerp_insights.models.insight_rules import RULES

NOW = '2035-03-05 03:00:00'      # 5 Maret 10.00 WIB


@tagged('post_install', '-at_install', 'clickerp_calibration')
class TestCalibration(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.tz = 'Asia/Jakarta'
        cls.env['maintenance.equipment'].search([]).active = False
        cls.manager = new_test_user(cls.env, 'mutu_manajer', 'base.group_user,clickerp_quality.group_quality_manager')
        cls.officer = new_test_user(cls.env, 'mutu_petugas', 'base.group_user,clickerp_quality.group_quality_user')
        cls.technician = new_test_user(cls.env, 'teknisi_standar', 'base.group_user')
        cls.category = cls.env['maintenance.equipment.category'].create({'name': 'Acuan Uji', 'needs_calibration': True, 'technician_user_id': False})
        cls.tool = cls.env['maintenance.equipment'].create({'name': 'Manometer Acuan', 'serial_no': 'STD-UJI-1', 'category_id': cls.category.id, 'technician_user_id': cls.technician.id})
        cls.rule_fn = staticmethod(next(r['fn'] for r in RULES if r['code'] == 'calibration_due'))

    def plan(self, days, tool=None, **vals):
        return self.env['maintenance.request'].create({'name': 'Kalibrasi', 'equipment_id': (tool or self.tool).id, 'maintenance_type': 'preventive',
                                                       'schedule_date': fields.Datetime.now() + timedelta(days=days), **vals})

    def card(self, user=None):
        return self.rule_fn(self.env(user=user or self.manager))

    def test_reminder_days(self):
        with freeze_time(NOW):
            request = self.plan(31)
            for days, state, severity in ((31, 'ok', None), (30, 'soon', 'warning'), (8, 'soon', 'warning'), (7, 'urgent', 'critical'), (0, 'urgent', 'critical'), (-1, 'late', 'critical')):
                request.schedule_date = fields.Datetime.now() + timedelta(days=days)
                card = self.card()
                self.assertEqual((self.tool.calibration_state, card and card['severity']), (state, severity), days)
            self.assertEqual(self.env['maintenance.equipment'].search(card['domain']), self.tool)

    def test_day_follows_company_clock(self):
        with freeze_time(NOW):
            self.plan(0, schedule_date='2035-03-05 18:00:00')      # 6 Maret 01.00 WIB
            self.assertEqual(self.tool.calibration_due, fields.Date.to_date('2035-03-06'))

    def test_limits_are_settings(self):
        self.plan(40)
        self.assertIsNone(self.card())
        self.category.with_user(self.manager).calibration_warn_days = 45
        self.assertEqual(self.card()['severity'], 'warning')
        self.category.with_user(self.manager).needs_calibration = False
        self.assertIsNone(self.card(), 'kategori yang dimatikan tidak diingatkan')

    def test_change_is_logged_and_limited(self):
        category = self.category.with_user(self.manager)
        with self.assertRaises(AccessError):
            category.name = 'Nama lain'
        with self.assertRaises(AccessError):
            self.category.with_user(self.officer).calibration_warn_days = 10
        with self.assertRaises(ValidationError):
            category.calibration_urgent_days = 90
        self.category.flush_recordset()
        self.env.cr.precommit.run()
        before = len(self.category.message_ids)
        category.calibration_warn_days = 45
        self.env.cr.precommit.run()
        self.assertGreater(len(self.category.message_ids), before)

    def test_only_entitled_people(self):
        self.plan(-1)
        self.assertTrue(self.card())
        self.assertTrue(self.card(self.technician), 'teknisi alatnya')
        self.assertIsNone(self.card(self.officer))

    def test_unscheduled_and_scrapped(self):
        self.assertEqual((self.tool.calibration_state, self.card()['severity']), ('none', 'info'))
        self.tool.scrap_date = fields.Date.today()
        self.assertIsNone(self.card())

    def test_finished_calibration_moves_the_date(self):
        with freeze_time(NOW):
            request = self.plan(-1, recurring_maintenance=True, repeat_interval=12, repeat_unit='month')
            request.state = 'done'
            self.assertEqual((self.tool.calibration_state, self.tool.calibration_last), ('ok', fields.Date.to_date('2035-03-05')))
            self.assertEqual(self.tool.calibration_due, fields.Date.to_date('2036-03-04'))
            self.assertIsNone(self.card())

    def test_repairs_are_not_calibration(self):
        self.plan(3, maintenance_type='corrective')
        self.assertEqual(self.tool.calibration_state, 'none')

    def test_card_is_not_doubled(self):
        self.plan(3)
        for _i in range(2):
            self.env['clickerp.insight'].sudo()._refresh_for(self.manager)
        self.assertEqual(self.env['clickerp.insight'].sudo().search_count([('code', '=', 'calibration_due'), ('user_id', '=', self.manager.id)]), 1)

    def test_my_work(self):
        near, far = self.plan(20), self.plan(200)
        items = self.env['clickerp.my.work'].with_user(self.technician).get_items()['items']
        ids = [i['res_id'] for i in items if i['model'] == 'maintenance.request']
        self.assertIn(near.id, ids)
        self.assertNotIn(far.id, ids)
        self.assertEqual(len(ids), len(set(ids)))
        near.state = 'done'
        items = self.env['clickerp.my.work'].with_user(self.technician).get_items()['items']
        self.assertNotIn(near.id, [i['res_id'] for i in items if i['model'] == 'maintenance.request'])

    def test_plan_button(self):
        action = self.tool.with_user(self.officer).action_plan_calibration()
        request = self.env['maintenance.request'].with_user(self.officer).with_context(action['context']).create({})
        self.assertEqual((request.equipment_id, request.maintenance_type, request.repeat_interval, request.repeat_unit), (self.tool, 'preventive', 12, 'month'))
        self.assertTrue(request.recurring_maintenance)
        self.assertEqual(request.user_ids, self.technician)
        with self.assertRaises(AccessError):
            self.plan(3, maintenance_type='corrective').with_user(self.officer).name = 'Bukan urusan mutu'
        self.assertEqual(self.tool.calibration_due, self.env.company._clickerp_local_day())

    def test_check_warns_and_remembers(self):
        point = self.env['clickerp.quality.point'].create({'title': 'Uji tekanan', 'standard_id': self.tool.id})
        product = self.env['product.product'].create({'name': 'Gauge Uji'})
        vals = self.env['clickerp.quality.mixin']._quality_check_vals(point, product)
        check = self.env['clickerp.quality.check'].create(vals).with_user(self.officer)
        self.assertEqual(check.standard_id, self.tool)
        request = self.plan(-1)
        self.assertIn('seharusnya dikalibrasi', check.standard_warning)
        check.do_pass()
        self.assertEqual(check.quality_state, 'pass', 'peringatan tidak menahan pekerjaan')
        request.schedule_date = fields.Datetime.now() + timedelta(days=100)
        self.assertIn('seharusnya dikalibrasi', check.standard_warning, 'riwayatnya tidak berubah setelah alat dikalibrasi')
        check.do_reset()
        self.assertFalse(check.standard_warning)

    def test_categories_found_by_name(self):
        named = self.env['maintenance.equipment.category'].create([{'name': 'Alat Standar Lab'}, {'name': 'Kendaraan Uji'}])
        self.env['maintenance.equipment.category']._enable_by_name()
        self.assertEqual(named.mapped('needs_calibration'), [True, False])
