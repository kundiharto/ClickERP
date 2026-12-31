from datetime import datetime, time, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SalesCase


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestLoad(SalesCase):

    def lead(self, user=None, **vals):
        return self.env['crm.lead'].create({'name': 'Urusan', 'type': 'opportunity', 'user_id': (user or self.ani).id, 'company_id': self.company.id, 'partner_id': self.customer.id, **vals})

    def test_one_matter_is_counted_once(self):
        """Peluang yang naik tahap tidak menambah hitungan."""
        lead = self.lead()
        self.assertEqual(self.profile(self.ani).points, 1)
        self.quote(self.ani, lead=lead)
        self.quote(self.ani, lead=lead, sent=False)
        profile = self.profile(self.ani)
        self.assertEqual((profile.points, profile.count_quoted, profile.count_new), (3, 1, 0))
        self.quote(self.ani)
        self.assertEqual(self.profile(self.ani).points, 6, 'penawaran tanpa peluang adalah urusan sendiri')

    def test_stale_offers_do_not_free_anybody(self):
        order = self.quote(self.ani)
        order.validity_date = self.today - timedelta(days=1)
        profile = self.profile(self.ani)
        self.assertEqual((profile.count_stale, profile.count_quoted, profile.points), (1, 0, 1), 'baru lewat masa berlaku: masih menjadi beban')
        order.validity_date = self.today - timedelta(days=60)
        profile = self.profile(self.ani)
        self.assertEqual((profile.points, profile.count_dead), (0, 1), 'sudah mati: tampil sebagai yang perlu ditutup')
        self.assertIn(order, self.env['sale.order'].search(profile.action_open_dead()['domain']))

    def test_finished_matters_are_no_load(self):
        lead = self.lead()
        self.quote(self.ani, lead=lead)
        self.env['pi.inquiry'].create({'origin': 'customer', 'partner_id': self.customer.id, 'owner_id': self.ani.id, 'company_id': self.company.id, 'lead_id': lead.id, 'line_ids': [Command.create({'name': 'Alat', 'qty': 1})]})
        self.assertEqual(self.profile(self.ani).points, 3)
        self.env.flush_all()
        self.env.cr.execute("UPDATE crm_lead SET won_status = 'won' WHERE id = %s", [lead.id])
        self.assertEqual(self.profile(self.ani).points, 0)

    def test_drafts_are_not_offers(self):
        self.env['sale.order'].create({'partner_id': self.customer.id, 'user_id': self.ani.id, 'company_id': self.company.id})
        self.assertEqual(self.profile(self.ani).points, 0, 'draf kosong')
        self.quote(self.ani, sent=False)
        self.assertEqual((self.profile(self.ani).points, self.profile(self.ani).count_qualified), (2, 1))

    def test_negotiation_and_big_ones(self):
        order = self.quote(self.ani)
        self.assertEqual(self.profile(self.ani).count_quoted, 1)
        order.action_quote_revise()
        order.action_quotation_sent()
        profile = self.profile(self.ani)
        self.assertEqual(profile.count_negotiation, 1)
        self.policy.complex_amount = 1000
        self.quote(self.ani, price=5000)
        self.assertEqual(self.profile(self.ani).count_complex, 1)

    def test_a_project_and_its_leads_are_one(self):
        project = self.env['clickerp.market.project'].create({'name': 'Proyek beban', 'city': 'Solo', 'need': 'timbangan', 'user_id': self.ani.id, 'company_id': self.company.id})
        project.sudo().write({'verify_state': 'verified', 'stage': 'qualified'})
        self.lead(market_project_id=project.id)
        self.lead(self.budi, market_project_id=project.id)
        ani, budi = self.profile(self.ani), self.profile(self.budi)
        self.assertEqual((ani.points, ani.count_complex, budi.points), (8, 1, 1))

    def test_bands_and_factor(self):
        self.policy.write({'base_mode': 'fixed', 'base_points': 10})
        for _n in range(8):
            self.lead()
        profile = self.profile(self.ani)
        self.assertEqual((profile.used, profile.band, round(profile.factor)), (80, 'elevated', 60))
        for _n in range(3):
            self.lead()
        profile = self.profile(self.ani)
        self.assertEqual((profile.band, profile.factor), ('over', 0))

    def test_capacity_learns_from_the_team(self):
        for user, count in ((self.ani, 7), (self.budi, 14), (self.citra, 21)):
            for _n in range(count):
                self.lead(user)
        self.Capacity._learn_base(self.company)
        self.assertEqual(self.policy.auto_points, 20, 'beban tengah 14 menjadi 70%')
        self.assertEqual(round(self.profile(self.budi).used), 70)
        for user in (self.ani, self.budi, self.citra):
            for _n in range(30):
                self.lead(user)
        self.Capacity._learn_base(self.company)
        self.assertEqual(self.policy.auto_points, 21, 'lonjakan seluruh tim tidak langsung dianggap biasa')
        self.assertEqual(self.profile(self.budi).band, 'over')

    def test_only_managers_and_not_for_themselves(self):
        self.team.crm_team_member_ids = [Command.create({'user_id': self.boss.id})]
        self.Capacity._ensure(self.company)
        with self.assertRaises(AccessError):
            self.profile(self.ani).with_user(self.ani).base_points = 1
        with self.assertRaises(AccessError):
            self.profile(self.boss).with_user(self.boss).base_points = 1
        self.profile(self.ani).with_user(self.boss).base_points = 5
        self.assertEqual(self.profile(self.ani).full_points, 5)

    # ------------------------------------------------------------------ ketersediaan
    def employee(self, user):
        return self.env['hr.employee'].create({'name': user.name, 'user_id': user.id, 'company_id': self.company.id})

    def test_paused_leaving_and_on_leave(self):
        profile = self.profile(self.ani)
        self.assertEqual(profile.presence, 'ready')
        self.assertIn('belum terhubung', profile.presence_note)
        profile.write({'paused_until': self.today, 'pause_reason': 'Pelatihan'})
        self.assertEqual((profile.presence, profile.factor), ('paused', 0))
        profile.paused_until = False
        employee = self.employee(self.ani)
        now = fields.Datetime.now()
        leave = self.env['resource.calendar.leaves'].create({'name': 'Cuti', 'resource_id': employee.resource_id.id, 'date_from': now - timedelta(days=1), 'date_to': now + timedelta(days=1), 'company_id': self.company.id})
        self.assertEqual(self.profile(self.ani).presence, 'leave')
        leave.write({'date_from': now + timedelta(days=1), 'date_to': now + timedelta(days=30)})
        self.assertLess(self.profile(self.ani).hours_share, 50)
        leave.unlink()
        self.env['hr.employee.departure'].create({'employee_id': employee.id, 'departure_reason_id': self.env['hr.departure.reason'].create({'name': 'Mengundurkan diri'}).id, 'dismissal_date': self.today, 'departure_date': self.today + timedelta(days=5)})
        self.assertEqual(self.profile(self.ani).presence, 'leaving')
        self.env.flush_all()
        self.env.cr.execute('UPDATE hr_employee_departure SET departure_date = %s WHERE employee_id = %s', [self.today - timedelta(days=200), employee.id])
        self.assertEqual(self.profile(self.ani).presence, 'ready', 'pernah keluar, lalu kembali')
        self.patch(type(self.env['clickerp.work.hours']), '_seconds', lambda *_args: 0)
        self.assertEqual(self.profile(self.ani).presence, 'off', 'seminggu penuh libur')

    def test_absence_only_for_those_who_clock_in(self):
        employee = self.employee(self.ani)
        now = datetime.combine(self.today, time(5))     # pukul 12.00 WIB, supaya hasilnya sama walau ujinya berjalan lewat tengah malam
        self.assertFalse(self.profile(self.ani)._missing_today(employee, self.today), 'tidak pernah absen')
        self.env['hr.attendance'].create({'employee_id': employee.id, 'check_in': now - timedelta(days=3, hours=8), 'check_out': now - timedelta(days=3)})
        hours, begin = self.env['clickerp.work.hours'], now - timedelta(hours=3)
        self.patch(type(hours), '_windows', lambda *_args: [(begin, now)])
        self.patch(type(hours), '_now', lambda _self: now)
        profile = self.profile(self.ani)
        self.assertFalse(profile._missing_today(employee, self.today), 'belum seorang pun absen')
        self.env['hr.attendance'].create({'employee_id': self.employee(self.budi).id, 'check_in': now - timedelta(minutes=1)})
        self.assertTrue(profile._missing_today(employee, self.today))
        self.env['resource.calendar.leaves'].create({'name': 'Setengah hari', 'resource_id': employee.resource_id.id, 'date_from': begin, 'date_to': now - timedelta(minutes=30), 'company_id': self.company.id})
        self.assertFalse(self.profile(self.ani)._missing_today(employee, self.today), 'cuti setengah hari')
        self.policy.absent_rule = 'ignore'
        self.assertEqual(self.profile(self.ani).presence, 'ready')
        self.env['hr.attendance'].create({'employee_id': employee.id, 'check_in': now - timedelta(minutes=1)})
        self.assertFalse(self.profile(self.ani)._missing_today(employee, self.today))

    def test_the_list_follows_the_team(self):
        self.team.crm_team_member_ids.filtered(lambda m: m.user_id == self.budi).active = False
        rows = self.Capacity._ensure(self.company)
        self.assertEqual(set(rows.user_id), {self.ani, self.citra})
        self.assertFalse(rows.message_follower_ids, 'pembuka menu tidak menjadi pengikut catatan rekannya')
