"""Laporan mingguan ke penerbit perangkat lunak inti: tidak ada data perusahaan yang keluar, lewat jalur mana pun."""
from unittest.mock import patch

import requests

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

CRON = 'mail.ir_cron_module_update_notification'


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestPublisherReport(TransactionCase):

    def setUp(self):
        super().setUp()
        # Lapisan jaringan terluar: permintaan apa pun tercatat, siapa pun pengirimnya.
        self.request = self.startPatcher(patch.object(requests.Session, 'request', side_effect=requests.ConnectionError('diblokir tes')))
        self.contract = self.env['publisher_warranty.contract']

    def test_01_cron_is_off(self):
        self.assertFalse(self.env.ref(CRON).active)

    def test_02_update_switches_off_an_active_cron(self):
        # Keadaan instalasi yang sudah ada: cron inti aktif, datanya noupdate.
        cron = self.env.ref(CRON)
        cron.active = True
        self.contract._clickerp_disable_cron()
        self.assertFalse(cron.active)

    def test_03_update_survives_a_deleted_cron(self):
        self.env.ref(CRON).unlink()
        self.contract._clickerp_disable_cron()

    def test_04_cron_switched_on_again_sends_nothing(self):
        cron = self.env.ref(CRON)
        cron.active = True
        self.env.flush_all()
        with self.enter_registry_test_mode():
            cron.method_direct_trigger()
        self.request.assert_not_called()

    def test_05_direct_call_sends_nothing_and_does_not_fail(self):
        self.assertTrue(self.contract.update_notification(cron_mode=False))
        self.request.assert_not_called()

    def test_06_sender_itself_sends_nothing(self):
        self.contract._get_sys_logs()
        self.request.assert_not_called()
