"""Hak akhir karyawan di antara modul lain: arus kas, pencocokan tagihan, dan Auditor."""
from datetime import date

from freezegun import freeze_time

from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm_severance.tests.common import SeveranceCase


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSeveranceBridges(SeveranceCase):

    def items(self):
        found = self.env['clickerp.cash.plan']._picture(self.company, 13)['items']
        self.assertNotIn('Hakuji', str(found), 'nama karyawan tidak ditampilkan')
        return sorted((i['date'], i['amount']) for i in found if 'hak akhir' in i['label'].lower() or i['key'].startswith('tax,withheld'))

    @freeze_time('2026-06-20 03:00:00')
    def test_cash_forecast_counts_it_once_without_a_name(self):
        right = self.leave()
        self.assertEqual(self.items(), [], 'belum disetujui berarti belum menjadi janji')
        self.approve(right)
        expected = [(date(2026, 6, 30), -86100000), (date(2026, 7, 15), -1900000)]
        self.assertEqual(self.items(), expected)
        right.sudo().bill_id.with_user(self.accountant).action_post()
        self.assertEqual(self.items(), expected)
        self.assertFalse([i for i in self.env['clickerp.cash.plan']._picture(self.company, 13)['items'] if i['kind'] == 'payable'])

    @freeze_time('2026-06-20 03:00:00')
    def test_payment_is_not_held_for_a_missing_order(self):
        self.company.write({'match_policy': 'hold', 'match_hold_no_order': True})
        bill = self.approve(self.leave()).sudo().bill_id
        bill.with_user(self.accountant).action_post()
        self.assertFalse(bill.match_state)
        self.assertFalse(bill.match_hold)

    def test_auditor_does_not_see_whose_it_is(self):
        bill = self.approve(self.leave()).sudo().bill_id
        auditor = new_test_user(self.env, 'auditor_hak', groups='clickerp_roles.role_auditor', email='auditor_hak@example.com')
        self.env.flush_all()
        self.assertFalse(self.env['account.move'].with_user(auditor).search([('id', '=', bill.id)]))
        self.assertTrue(bill.is_staff_entry)

    def test_hr_manager_role_can_do_it_alone(self):
        """Jabatan Manajer SDM cukup untuk menghitung dan mengajukan, tanpa hak tambahan."""
        role = new_test_user(self.env, 'manajer_sdm_hak', groups='clickerp_roles.role_hr_manager')
        right = self.leave()
        right.with_user(role).action_submit()
        self.assertEqual(right.state, 'waiting')
