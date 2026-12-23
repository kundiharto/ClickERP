"""Pengayaan lead ke layanan luar: tidak ada data keluar sampai Administrator menyalakannya di Pengaturan."""
from unittest.mock import patch

from lxml import etree

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

PARAMETER = 'clickerp_roles.lead_enrichment_enabled'
CORE_PARAMETER = 'crm.iap.lead.enrich.setting'


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestLeadEnrichment(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keadaan instalasi yang sudah ada: bawaan inti menyala dan belum ada pilihan Administrator.
        cls.params = cls.env['ir.config_parameter'].sudo()
        cls.params.search([('key', '=', PARAMETER)]).unlink()
        cls.params.set_str(CORE_PARAMETER, 'auto')
        cls.cron = cls.env.ref('crm_iap_enrich.ir_cron_lead_enrichment')
        cls.cron.active = True
        cls.env['crm.lead'].search([('iap_enrich_done', '=', False)]).iap_enrich_done = True

    def setUp(self):
        super().setUp()
        self.contact = self.startPatcher(patch.object(type(self.env['iap.enrich.api']), '_contact_iap', return_value={}))

    def _lead(self):
        return self.env['crm.lead'].create({'name': 'Lead Rahasia', 'partner_name': 'PT Rahasia', 'email_from': 'budi@rahasia.example'})

    def _run_cron(self):
        self.env.flush_all()
        with self.enter_registry_test_mode():
            self.cron.method_direct_trigger()

    def _switch(self, value):
        settings = self.env['res.config.settings'].create({})
        settings.clickerp_lead_enrichment = value
        settings.execute()

    def test_01_existing_install_sends_nothing(self):
        self._lead()
        self._run_cron()
        self.contact.assert_not_called()

    def test_02_empty_core_parameter_sends_nothing(self):
        self.params.search([('key', '=', CORE_PARAMETER)]).unlink()
        self._lead()
        self._run_cron()
        self.contact.assert_not_called()

    def test_03_switched_on_sends_only_the_domain(self):
        self._switch(True)
        self.assertTrue(self.cron.active)
        lead = self._lead()
        self._run_cron()
        self.contact.assert_called_once()
        self.assertEqual(self.contact.call_args.kwargs['params'], {'domains': {lead.id: 'rahasia.example'}})

    def test_04_switched_off_again_sends_nothing(self):
        self._switch(True)
        self._switch(False)
        self.assertFalse(self.cron.active)
        self._lead()
        self.cron.active = True
        self._run_cron()
        self.contact.assert_not_called()

    def test_05_saving_other_settings_does_not_switch_on(self):
        settings = self.env['res.config.settings'].create({})
        self.assertFalse(settings.clickerp_lead_enrichment)
        settings.execute()
        self.assertFalse(self.cron.active)
        self.assertEqual(self.params.get_str(CORE_PARAMETER), 'manual')
        self._lead()
        self._run_cron()
        self.contact.assert_not_called()

    def test_06_saving_other_settings_does_not_switch_off(self):
        self._switch(True)
        self.env['res.config.settings'].create({}).execute()
        self.assertTrue(self.env['res.config.settings'].create({}).clickerp_lead_enrichment)
        self.assertTrue(self.cron.active)

    def test_07_button_still_works_on_request(self):
        self._lead().iap_enrich()
        self.contact.assert_called_once()

    def test_08_settings_explain_what_is_sent(self):
        view = self.env.ref('base.res_config_settings_view_form')
        arch = etree.fromstring(self.env['res.config.settings'].get_views([(view.id, 'form')])['views']['form']['arch'])
        [setting] = arch.xpath('//setting[.//field[@name="clickerp_lead_enrichment"]]')
        self.assertIn('domain email', setting.get('help'))
        self.assertIn('di luar ClickERP', setting.get('help'))
        # Saklar inti mencopot modul crm_iap_enrich beserta semua modul yang bergantung padanya.
        for name in ('module_crm_iap_enrich', 'lead_enrich_auto'):
            self.assertEqual({node.get('invisible') for node in setting.xpath(f'.//field[@name="{name}"]')}, {'1'}, name)
