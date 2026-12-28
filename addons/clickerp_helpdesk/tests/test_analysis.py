from ast import literal_eval

from lxml import etree

from odoo.tests import new_test_user, tagged

from . import test_sla_hours
from .test_helpdesk import T, Common


@tagged('post_install', '-at_install', 'clickerp_helpdesk')
class TestTicketAnalysis(Common):
    """Analisis Tiket: rata-rata jam, jumlah tiket, dan persentase SLA gagal dihitung sistem, bukan dibagi sendiri oleh manajer."""

    aged = test_sla_hours.TestSlaHours.aged     # lewat modulnya, supaya tes di sana tidak ikut dijalankan dua kali

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sla = cls.env['clickerp.helpdesk.sla'].create({'name': 'Selesai 8 jam', 'team_id': cls.team.id, 'stage_id': cls.stage_done.id, 'time_hours': 8})
        cls.boss = new_test_user(cls.env, 'manajer_layanan', groups='base.group_user,clickerp_helpdesk.group_helpdesk_manager')
        cls.broken, cls.setup = cls.env['clickerp.helpdesk.type'].create([{'name': 'Rusak Uji'}, {'name': 'Pemasangan Uji'}])

    def numbers(self, groupby=(), domain=()):
        measures = ['hours_to_close:avg', 'hours_to_first_response:avg', 'sla_failed_rate:avg', '__count']
        return self.env[T].with_user(self.boss)._read_group([('team_id', '=', self.team.id), *domain], list(groupby), measures)

    def test_average_matches_manual_count(self):
        a, b, waiting = self.aged(30), self.aged(10), self.aged(500)
        a.with_user(self.a1).message_post(body='Sedang kami periksa.', message_type='comment', subtype_xmlid='mail.mt_comment')
        (a | b).with_user(self.a1).action_close()
        self.assertFalse(waiting.close_date or waiting.first_response_date)
        [[close, response, _rate, count]] = self.numbers()
        self.assertEqual(count, 3, 'tiket yang masih terbuka tetap terhitung jumlahnya')
        self.assertAlmostEqual(close, (30 + 10) / 2, delta=0.1, msg='tiket yang belum ditutup tidak menarik rata-ratanya')
        self.assertAlmostEqual(response, 30, delta=0.1, msg='tiket yang belum direspons tidak menarik rata-ratanya')

    def test_nothing_closed_has_no_average(self):
        self.aged(30)
        [[close, response, _rate, _count]] = self.numbers()
        self.assertFalse(close or response)

    def test_failed_percentage_counts_only_tickets_with_a_target(self):
        late, _fine, _fine2 = self.aged(30), self.aged(5, deadline_passed=False), self.aged(5, deadline_passed=False)
        self.env[T]._cron_sla()
        free = self.aged(5)
        free.sla_ids.sudo().unlink()
        [[_close, _response, rate, count]] = self.numbers()
        self.assertEqual(count, 4)
        self.assertAlmostEqual(rate, 100 / 3, places=1, msg='tiket tanpa target SLA tidak ikut membagi')
        self.assertEqual((late.sla_failed_rate, _fine.sla_failed_rate, free.sla_failed_rate), (100, 0, 0))

    def test_grouped_by_type(self):
        self.aged(30, ticket_type_id=self.broken.id)
        self.aged(5, deadline_passed=False, ticket_type_id=self.setup.id)
        self.env[T]._cron_sla()
        self.assertEqual({kind: (rate, count) for kind, _c, _r, rate, count in self.numbers(['ticket_type_id'])}, {self.broken: (100, 1), self.setup: (0, 1)})

    def test_screen_shows_count_and_percentage_first(self):
        Ticket = self.env[T].with_user(self.boss)
        pivot = etree.fromstring(Ticket.get_view(self.env.ref('clickerp_helpdesk.view_ticket_pivot').id, 'pivot')['arch'])
        self.assertTrue(pivot.get('display_quantity'), 'jumlah tiket tampil tanpa membuka Pengukuran')
        self.assertEqual(pivot.xpath("//field[@type='measure']/@name"), ['sla_failed_rate', 'hours_to_close', 'hours_to_first_response'])
        info = Ticket.fields_get(['hours_to_close', 'hours_to_first_response', 'sla_failed_rate'], ['aggregator', 'string'])
        self.assertEqual({f['aggregator'] for f in info.values()}, {'avg'})
        search = etree.fromstring(Ticket.get_view(self.env.ref('clickerp_helpdesk.view_ticket_search').id, 'search')['arch'])
        self.assertEqual(search.xpath("//filter[@name='g_type']/@string"), ['Tipe Tiket'])

    def test_ready_made_filter(self):
        action = self.env.ref('clickerp_helpdesk.action_ticket_analysis')
        found = [f for f in self.env['ir.filters'].with_user(self.boss).get_filters(T, action.id) if f['name'] == 'Penyebab Terlambat']
        self.assertEqual(len(found), 1, 'terlihat oleh semua orang di menu Favorit')
        self.assertFalse(found[0]['is_default'], 'tidak memaksa layar awalnya')
        late = self.aged(30, ticket_type_id=self.broken.id)
        self.aged(5, deadline_passed=False, ticket_type_id=self.setup.id)
        self.env[T]._cron_sla()
        domain, context = literal_eval(found[0]['domain']), literal_eval(found[0]['context'])
        self.assertEqual(self.env[T].with_user(self.boss).search([('team_id', '=', self.team.id), *domain]), late)
        self.assertEqual(context['group_by'][0], 'ticket_type_id')
        self.assertTrue(self.env[T].with_user(self.boss).formatted_read_group(domain, context['group_by'], ['__count', *(f'{m}:avg' for m in context['pivot_measures'] if m != '__count')]))
