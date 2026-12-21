from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.clickerp_ai.models import ai_tools
from odoo.addons.clickerp_pi_core.models.util import internal

from .common import PiCommon


@tagged('post_install', '-at_install', 'clickerp_pi_core')
class TestEventsAndSecurity(PiCommon):

    def test_create_regular_product_needs_right(self):
        self.buyer.write({'group_ids': [(4, self.env.ref('product.group_product_manager').id)]})
        Product = self.env['product.template']
        vals = {'name': 'Produk Jalur Biasa', 'type': 'consu', 'list_price': 10}
        with self.assertRaises(AccessError) as ctx:
            Product.with_user(self.buyer).create(vals)
        self.assertIn('pi_admin_product', str(ctx.exception))
        self.assertIn('Kandidat Produk', str(ctx.exception))
        # jalur kandidat tidak dibatasi
        candidate = Product.with_user(self.buyer).with_context(default_pi_state='candidate').create(vals)
        self.assertEqual(candidate.pi_state, 'candidate')
        # izin dapat diberikan ke pengguna mana pun
        self.buyer.write({'group_ids': [(4, self.env.ref('clickerp_pi_core.group_pi_create_product').id)]})
        product = Product.with_user(self.buyer).create({**vals, 'name': 'Produk Berizin'})
        self.assertEqual(product.pi_state, 'active')
        # Admin Produk memilikinya otomatis
        self.assertTrue(self.admin_product.has_group('clickerp_pi_core.group_pi_create_product'))

    def test_legacy_deadline_default_is_90_days(self):
        self.env['ir.config_parameter'].sudo().search([('key', '=', 'clickerp_pi.legacy_deadline_days')]).unlink()
        product = self.make_product('Produk Lama 90')
        self.env['pi.commercial.service']._backfill_legacy()
        version = self.env['pi.offer.version'].search([('offer_id.product_tmpl_id', '=', product.id), ('legacy', '=', True)], limit=1)
        self.assertTrue(version)
        self.assertEqual((version.legacy_deadline.date() - self.env.cr.now().date()).days, 90)

    def test_emit_is_idempotent_and_handlers_run_once(self):
        product = self.make_product()
        Event = self.env['clickerp.domain.event']
        version = self.make_version(product, approve=True)
        first = Event._emit('pi.offer.version.activated', version, {}, key=f'pi.offer.version.activated:{version.id}')
        again = Event._emit('pi.offer.version.activated', version, {}, key=f'pi.offer.version.activated:{version.id}')
        self.assertEqual(first, again)
        first._process()
        first._process()
        self.assertEqual(first.state, 'done')

    def test_failing_handler_retries_then_dead_then_retry(self):
        event = self.env['clickerp.domain.event']._emit('pi.test.boom', key='pi.test.boom:1')

        def boom(self, event, payload):
            raise ValueError('rusak')
        boom._pi_event = 'pi.test.boom'
        Service = self.env.registry['pi.commercial.service']
        with patch.object(Service, '_handle_boom', boom, create=True), mute_logger('odoo.addons.clickerp_pi_core.models.events'):
            event._process()
            self.assertEqual((event.state, event.attempts), ('failed', 1))
            self.assertTrue(event.next_attempt_at)
            for _i in range(4):
                event._process()
            self.assertEqual(event.state, 'dead')
            self.assertIn('rusak', event.last_error)
        with patch.object(Service, '_handle_boom', lambda self, event, payload: None, create=True):
            Service._handle_boom._pi_event = 'pi.test.boom'
            event.with_user(self.governance).action_retry()
        self.assertEqual(event.state, 'done')

    def test_system_records_cannot_be_forged_or_changed(self):
        for model, vals in (('pi.decision', {'decision_type': 'validity', 'summary': 'x'}),
                            ('pi.eligibility.log', {}),
                            ('clickerp.domain.event', {'code': 'x', 'idempotency_key': 'y'})):
            with self.assertRaises(AccessError):
                self.env[model].sudo().create(vals)
        product = self.make_product()
        decision = self.env['pi.decision']._log('validity', product, 'ok', 'x')
        with self.assertRaises(AccessError):
            decision.sudo().write({'summary': 'y'})
        with self.assertRaises(AccessError):
            decision.sudo().unlink()

    def test_decision_evidence_hidden_from_sales(self):
        version = self.make_version(self.make_product(), approve=True)
        self.assertNotIn('evidence_json', self.env['pi.decision'].with_user(self.sales).fields_get())
        self.assertTrue(version)

    def test_ai_cannot_write_protected_data(self):
        version = self.make_version(self.make_product(), approve=True)
        product = version.product_tmpl_id
        for model, values, ids in (
                ('pi.offer.version', {'selling_price': 1}, version.ids),
                ('pi.validity', {'end_date': '2030-01-01'}, version.validity_ids.ids[:1]),
                ('pi.eligibility.policy', {'severity': 'ignore'}, []),
                ('product.template', {'pi_blocked': False}, product.ids),
                ('clickerp.approval.request', {'state': 'approved'}, version.approval_request_id.ids),
                ('clickerp.approval.approver', {'status': 'approved'}, version.approval_request_id.approver_ids.ids[:1])):
            self.assertTrue(ai_tools.write_denied(model, values), model)
            with self.assertRaises(ai_tools.ToolError, msg=model):
                ai_tools.tool_propose_update(self.env, {'model': model, 'ids': ids or [1], 'values': values, 'reason': 'x'},
                                             {'conversation': None})
        self.assertFalse(ai_tools.write_denied('product.template', {'list_price': 1}))
        for model, methods in ai_tools.METHOD_WHITELIST.items():
            self.assertFalse(model.startswith('pi.'), model)
            if model == 'clickerp.approval.request':
                self.assertEqual(methods & {'action_approve', 'action_refuse', 'action_force_approve'}, set())

    def test_ai_action_execution_is_also_guarded(self):
        version = self.make_version(self.make_product(), extras=False)
        conversation = self.env['clickerp.ai.conversation'].create({'user_id': self.env.uid})
        action = self.env['clickerp.ai.action'].create({
            'conversation_id': conversation.id, 'user_id': self.env.uid, 'kind': 'write', 'model': 'pi.offer.version',
            'res_ids': version.ids, 'values': {'selling_price': 1}, 'summary': 'x'})
        action.action_approve()
        self.assertEqual(action.state, 'failed')
        self.assertEqual(version.selling_price, 1000)

    def test_module_dependencies_form_a_dag_and_core_has_no_pi_dependency(self):
        modules = self.env['ir.module.module'].search([('name', '=like', 'clickerp_pi_%')])
        core = modules.filtered(lambda m: m.name == 'clickerp_pi_core')
        self.assertFalse([d.name for d in core.dependencies_id if d.name.startswith('clickerp_pi_')])
        graph = {m.name: [d.name for d in m.dependencies_id] for m in self.env['ir.module.module'].search([])}
        visiting, done = set(), set()

        def visit(name):
            self.assertNotIn(name, visiting, f'siklus dependensi pada {name}')
            if name in done:
                return
            visiting.add(name)
            for dep in graph.get(name, []):
                visit(dep)
            visiting.discard(name)
            done.add(name)
        for module in modules:
            visit(module.name)
