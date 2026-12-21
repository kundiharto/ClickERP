from datetime import date, datetime, timedelta

from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import local_end_of_day_inclusive, pi_timezone
from odoo.addons.clickerp_pi_core.models.validity import parse_schedule, status_at

from .common import PiCommon

MS = timedelta(milliseconds=1)


@tagged('post_install', '-at_install', 'clickerp_pi_core')
class TestValidity(PiCommon):

    def test_boundaries_inclusive_from_exclusive_until(self):
        start, end = datetime(2027, 1, 1), datetime(2027, 3, 1)
        self.assertEqual(status_at(start, end, start - MS), 'scheduled')
        self.assertEqual(status_at(start, end, start, reminder_days=0), 'valid')
        self.assertEqual(status_at(start, end, end - MS), 'expiring')
        self.assertEqual(status_at(start, end, end), 'expired')

    def test_end_of_day_inclusive_uses_company_timezone(self):
        self.company.tz = 'UTC'  # bawaan Odoo dianggap belum diisi
        tz = pi_timezone(self.env, self.company)
        self.assertEqual(tz.zone, 'Asia/Jakarta')
        self.assertEqual(local_end_of_day_inclusive(date(2027, 1, 31), tz), datetime(2027, 1, 31, 17, 0, 0))

    def test_timezone_of_company_wins_over_fallback(self):
        self.company.tz = 'Asia/Jayapura'
        self.assertEqual(local_end_of_day_inclusive(date(2027, 1, 31), pi_timezone(self.env, self.company)),
                         datetime(2027, 1, 31, 15, 0, 0))
        self.company.tz = 'UTC'
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi.timezone', 'Asia/Makassar')
        self.assertEqual(pi_timezone(self.env, self.company).zone, 'Asia/Makassar')

    def test_end_date_input_and_exact_mode(self):
        self.company.tz = 'UTC'
        product = self.make_product()
        version = self.make_version(product, extras=False)
        validity = self.env['pi.validity'].with_user(self.buyer).create({
            'kind': 'lead_time', 'target_model': 'pi.offer.version', 'target_id': version.id,
            'start_date': date(2027, 1, 1), 'end_date': date(2027, 1, 31)})
        self.assertEqual(validity.valid_until, datetime(2027, 1, 31, 17))
        self.assertEqual(validity.valid_from, datetime(2026, 12, 31, 17))
        self.assertEqual(validity.end_date, date(2027, 1, 31))
        self.assertEqual(validity._status_at(datetime(2027, 1, 31, 16, 59, 59, 999000)), 'expiring')
        self.assertEqual(validity._status_at(datetime(2027, 1, 31, 17)), 'expired')
        validity.write({'end_mode': 'exact', 'valid_until': datetime(2027, 1, 31, 5)})
        self.assertEqual(validity._status_at(datetime(2027, 1, 31, 4, 59, 59)), 'expiring')
        self.assertEqual(validity._status_at(datetime(2027, 1, 31, 5)), 'expired')

    def test_schedule_parser(self):
        self.assertEqual(parse_schedule('1,30, 7,14'), [30, 14, 7, 1])
        self.assertEqual(parse_schedule('abc'), [30, 14, 7, 1])

    def test_one_current_per_target_and_kind_and_renewal(self):
        product = self.make_product()
        version = self.make_version(product)
        old = version.validity_ids.filtered(lambda v: v.kind == 'lead_time')
        new = old.sudo()._renew(valid_from=self.now, valid_until=self.now + timedelta(days=90))
        self.assertEqual(old.status, 'renewed')
        self.assertFalse(old.is_current)
        self.assertEqual(old.superseded_by_id, new)

    def test_cron_reminders_once_each_and_status_cache(self):
        product = self.make_product()
        version = self.make_version(product, days=200)
        validity = self.shift(version, 'lead_time', -10, 6.5)
        Event = self.env['clickerp.domain.event']
        domain = [('code', '=', 'pi.validity.expiring'), ('res_id', '=', validity.id), ('res_model', '=', 'pi.validity')]
        self.env['pi.validity']._cron_tick()
        self.env['pi.validity']._cron_tick()
        self.assertEqual(Event.search_count(domain), 1, 'satu pengingat untuk ambang terdekat, tidak diulang')
        self.assertEqual(validity.reminded, '7,14,30')
        self.assertEqual(validity.status, 'expiring')
        tasks = self.env['project.task'].sudo().search([('pi_origin_model', '=', 'pi.validity'), ('pi_origin_id', '=', validity.id)])
        self.assertEqual(len(tasks), 1)
        self.env['pi.validity']._cron_tick(at=self.now + timedelta(days=6))
        self.assertEqual(Event.search_count(domain), 2, 'ambang H-1')
        self.env['pi.validity']._cron_tick(at=self.now + timedelta(days=7))
        self.assertEqual(validity.status, 'expired')
        self.assertEqual(Event.search_count([('code', '=', 'pi.validity.expired'), ('res_id', '=', validity.id)]), 1)

    def test_enforcement_does_not_depend_on_cron(self):
        product = self.make_product()
        self.verify(product)
        version = self.make_version(product, approve=True)
        self.assertEqual(self.evaluate(product)['status'], 'eligible')
        self.shift(version, 'selling_price', -10, -1)
        self.assertIn('R05', self.codes(self.evaluate(product)))
        self.assertEqual(version.state, 'active', 'cron belum jalan, status cache masih aktif')
        self.assertEqual(self.evaluate(product)['status'], 'blocked')
        self.env['pi.validity']._cron_tick()
        self.assertEqual(version.state, 'expired')
