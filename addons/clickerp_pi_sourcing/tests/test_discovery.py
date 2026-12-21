from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestDiscovery(SourcingCommon):

    def _request(self, name='Detektor gas H2S portabel', origin_id=1, **extra):
        payload = {'name': name, 'summary': f'Diminta: {name}', 'qty': 3, 'deadline': False, 'priority': '0',
                   'origin_model': 'pi.inquiry.line', 'origin_id': origin_id, 'task_id': False, **extra}
        event = self.env['clickerp.domain.event']._emit('pi.discovery.requested', None, payload, key=f'test.requested:{name}:{origin_id}')
        event._process()
        return self.env['pi.discovery.origin'].search([('res_model', '=', 'pi.inquiry.line'), ('res_id', '=', origin_id)]).discovery_id

    def test_event_creates_and_merges_requests(self):
        first = self._request(origin_id=101)
        second = self._request(name='detektor  GAS h2s portabel', origin_id=102, deadline='2027-01-20', priority='1')
        self.assertEqual(first, second, 'permintaan serupa digabung')
        self.assertEqual((first.origin_count, first.priority), (2, '1'))
        self.assertEqual(first.requirement_summary.splitlines()[0], 'Detektor gas H2S portabel')
        self.assertEqual(str(first.due_date), '2027-01-17', 'tenggat = deadline inquiry − 3 hari')
        other = self._request(name='Anemometer ultrasonik', origin_id=103)
        self.assertNotEqual(first, other)
        # idempoten: memproses ulang peristiwa yang sama tidak menggandakan
        self.env['clickerp.domain.event'].search([('code', '=', 'pi.discovery.requested')])._process()
        self.assertEqual(self.env['pi.discovery.origin'].search_count([('res_model', '=', 'pi.inquiry.line'), ('res_id', 'in', (101, 102, 103))]), 3)
        self.assertEqual(self.env['pi.discovery.request'].search_count([('requirement_summary', 'ilike', 'Anemometer ultrasonik')]), 1)

    def test_full_discovery_flow_with_comparison(self):
        request = self._request(origin_id=201)
        request = request.with_user(self.buyer)
        request.action_start_search()
        self.assertEqual((request.state, request.owner_id), ('searching', self.buyer))
        with self.assertRaisesRegex(UserError, 'minimal satu kandidat'):
            request.action_candidates_found()
        cheap = self.env['product.template'].with_context(default_pi_state='candidate').create({'name': 'H2S Murah', 'pi_brand': 'A', 'pi_model': '1'})
        dear = self.env['product.template'].with_context(default_pi_state='candidate').create({'name': 'H2S Premium', 'pi_brand': 'B', 'pi_model': '2'})
        options = []
        for product, price, lead, warranty in ((cheap, 640.0, 30, 12), (dear, 780.0, 10, 24)):
            quotation = self.make_quotation(product=product, price=price, verify=True, supplier_reference=f'D-{product.id}',
                                            lines=[{'product_tmpl_id': product.id, 'unit_price': price, 'lead_time_days': lead, 'warranty_months': warranty}])
            analysis = self.make_analysis(quotation=quotation)
            options.append(self.env['pi.discovery.option'].with_user(self.buyer).create({
                'discovery_id': request.id, 'product_tmpl_id': product.id, 'quotation_line_id': quotation.line_ids.id, 'cost_analysis_id': analysis.id}))
        request.action_candidates_found()
        a, b = options
        self.assertTrue(a.best_price and not b.best_price)
        self.assertTrue(b.best_lead and b.best_warranty and not a.best_lead)
        request.action_start_verification()
        self.assertEqual(request.state, 'verifying')
        pending = self.env['pi.verification'].search([('kind', '=', 'technical'), ('result', '=', 'pending'), ('product_tmpl_id', 'in', (cheap + dear).ids)])
        self.assertEqual(len(pending), 2)
        b.action_select()
        request.resolution = 'alternative'
        with self.assertRaisesRegex(UserError, 'belum lulus verifikasi teknis'):
            request.action_resolve()
        pending.filtered(lambda v: v.product_tmpl_id == dear).with_user(self.tech).action_pass()
        pending.filtered(lambda v: v.product_tmpl_id == cheap).with_user(self.tech).action_fail()
        self.process_events()
        self.assertEqual((a.decision, b.decision), ('rejected', 'selected'))
        self.assertIn('Verifikasi teknis gagal', a.reject_reason)
        request.action_resolve()
        self.assertEqual((request.state, request.selected_product_id), ('resolved', dear))
        event = self.env['clickerp.domain.event'].search([('code', '=', 'pi.discovery.resolved'), ('res_id', '=', request.id)])
        self.assertEqual(len(event), 1)
        with self.assertRaisesRegex(UserError, 'sudah ditutup'):
            b.with_user(self.buyer).spec_note = 'ubah setelah selesai'

    def test_only_one_selected_and_reject_reason(self):
        request = self._request(origin_id=301).with_user(self.buyer)
        p1 = self.make_product('Kandidat 1')
        p2 = self.make_product('Kandidat 2')
        o1 = self.env['pi.discovery.option'].with_user(self.buyer).create({'discovery_id': request.id, 'product_tmpl_id': p1.id})
        o2 = self.env['pi.discovery.option'].with_user(self.buyer).create({'discovery_id': request.id, 'product_tmpl_id': p2.id})
        o1.action_select()
        o2.action_select()
        self.assertEqual((o1.decision, o2.decision), ('shortlisted', 'selected'))
        with self.assertRaises(Exception):
            o1.decision = 'rejected'

    def test_cannot_fulfill_needs_note_and_closes_task(self):
        task = self.env['project.task'].create({'name': 'Discovery uji', 'project_id': self.env.ref('clickerp_pi_core.pi_project_revalidation').id})
        request = self._request(origin_id=401, task_id=task.id).with_user(self.buyer)
        with self.assertRaisesRegex(UserError, 'Catatan Hasil'):
            request.action_cannot_fulfill()
        request.resolution_note = 'Tidak ada pabrikan yang memenuhi IP68'
        request.action_cannot_fulfill()
        self.assertEqual((request.state, request.resolution), ('cannot_fulfill', 'none'))
        self.assertEqual(task.state, '1_done')

    def test_sales_sees_status_but_not_prices(self):
        request = self._request(origin_id=501)
        self.assertEqual(request.with_user(self.sales).state, 'new')
        with self.assertRaises(AccessError):
            self.env['pi.discovery.option'].with_user(self.sales).search([])
        with self.assertRaises(AccessError):
            request.with_user(self.sales).action_start_search()
