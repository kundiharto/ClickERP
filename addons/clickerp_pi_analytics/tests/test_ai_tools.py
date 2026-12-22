import json
from unittest.mock import patch

from odoo.addons.clickerp_ai.models import ai_tools
from odoo.tests import tagged

from .common import AnalyticsCommon

NAMES = ('pi_search_products', 'pi_compare_specs', 'pi_supplier_summary', 'pi_content_ideas', 'pi_metrics', 'pi_demand_forecast')


@tagged('post_install', '-at_install', 'clickerp_pi_analytics')
class TestAiTools(AnalyticsCommon):

    def call(self, name, args, user=None):
        return json.loads(ai_tools.TOOLS[name][0](self.env(user=user or self.boss), args, {}))

    def test_tools_are_registered_as_read_only(self):
        for name in NAMES:
            self.assertIn(name, ai_tools.TOOLS)
            self.assertNotIn(name, ai_tools.WRITE_TOOLS)
        self.assertIn('pi.metric', ai_tools.WRITE_DENIED_MODELS)

    def test_no_tool_writes_anything(self):
        """Semua alat dijalankan sambil `create`/`write`/`unlink` dibuat menggagalkan tes: validitas dan persetujuan tak tersentuh."""
        product, other = self.make_product('Alat AI'), self.make_product('Alat AI Dua', pi_model='426')
        version = self.make_version(product, submit=True)
        self.quote(product, 50.0)
        self.env.flush_all()

        def forbidden(*_a, **_k):
            raise AssertionError('alat AI tidak boleh menulis')
        models = [type(self.env[m]) for m in ('pi.offer.version', 'pi.validity', 'clickerp.approval.request', 'pi.content', 'pi.metric', 'product.template')]
        patchers = [patch.object(m, f, forbidden) for m in models for f in ('create', 'write', 'unlink')]
        for p in patchers:
            p.start()
            self.addCleanup(p.stop)
        self.call('pi_search_products', {'text': 'Testo 425'})
        self.call('pi_compare_specs', {'product_ids': [product.id, other.id]})
        self.call('pi_supplier_summary', {'product_id': product.id}, self.buyer)
        self.call('pi_content_ideas', {'product_id': product.id})
        self.call('pi_metrics', {'area': 'commercial'})
        self.call('pi_demand_forecast', {})
        self.assertEqual((version.state, version.approval_request_id.state), ('in_review', 'pending'))

    def test_supplier_summary_needs_cost_right(self):
        product = self.make_product('Biaya AI')
        self.quote(product, 4321.0)
        with self.assertRaises(ai_tools.ToolError):
            self.call('pi_supplier_summary', {'product_id': product.id}, self.sales)
        self.assertIn('4321', json.dumps(self.call('pi_supplier_summary', {'product_id': product.id}, self.buyer)))
        for name, args in (('pi_metrics', {'area': 'demand'}), ('pi_demand_forecast', {}), ('pi_search_products', {'text': 'x'})):
            with self.assertRaises(ai_tools.ToolError):
                self.call(name, args, self.outsider)

    def test_metrics_tool_reports_unavailable_as_such(self):
        rows = self.call('pi_metrics', {'area': 'presence'})['metrik']
        traffic = next(r for r in rows if r['metrik'] == 'Kunjungan halaman produk')
        self.assertEqual((traffic['nilai'], traffic['status']), ('Tidak tersedia', 'unavailable'))

    def test_bad_arguments_are_explained(self):
        for name, args in (('pi_search_products', {}), ('pi_compare_specs', {'product_ids': ['x']}), ('pi_compare_specs', {'product_ids': [1, 2, 3, 4, 5, 6]}),
                           ('pi_metrics', {'area': 'rahasia'}), ('pi_supplier_summary', {}), ('pi_content_ideas', {})):
            with self.assertRaises(ai_tools.ToolError):
                self.call(name, args)
