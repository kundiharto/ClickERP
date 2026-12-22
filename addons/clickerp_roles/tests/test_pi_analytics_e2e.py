"""Ujung ke ujung Fase 7: permintaan berulang → saran → Discovery → saran hilang; paket peran melihat bidang yang tepat."""
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models import ai_tools
from odoo.addons.clickerp_pi_analytics.tests.common import AnalyticsCommon


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestPiAnalyticsE2E(AnalyticsCommon):

    def _mentions(self, text):
        recs = self.service(self.boss).get_dashboard('demand')['recommendations']
        return [r for r in recs if text in r['text']]

    def test_repeated_request_is_suggested_until_someone_searches(self):
        lines = self.env['pi.inquiry.line']
        for _i in range(3):
            lines |= self.ask('Spektrometer Uji Lintas Modul', status='unmatched')
        self.assertEqual(len(self._mentions('Spektrometer')), 1)
        lines[0].with_user(self.sales).action_request_discovery()
        self.env['clickerp.domain.event']._cron_process()
        origin = self.env['pi.discovery.origin'].search([('res_model', '=', 'pi.inquiry.line'), ('res_id', '=', lines[0].id)])
        self.assertTrue(origin.discovery_id, 'Purchasing menerima permintaan Discovery')
        self.assertFalse(self._mentions('Spektrometer'))

    def test_no_pi_tool_or_agent_scenario_can_change_offers(self):
        """Tidak ada alat pi_* yang menulis, dan model penentu validitas tertutup bagi usulan AI."""
        self.assertFalse([n for n in ai_tools.TOOLS if n.startswith('pi_') and n in ai_tools.WRITE_TOOLS])
        for model in ('pi.offer.version', 'pi.validity', 'pi.supplier.quotation', 'pi.cost.analysis', 'pi.content.version', 'pi.metric'):
            self.assertIn(model, ai_tools.WRITE_DENIED_MODELS, model)
