from datetime import date

from freezegun import freeze_time

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import BinaryBytes


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestTaxIdIntegration(TransactionCase):
    """Integrasi A10 (Pajak Indonesia) dengan Peran, Persetujuan, dan Insight."""

    def test_01_roles(self):
        accountant = self.env.ref('clickerp_roles.role_accountant')
        admin = self.env.ref('clickerp_roles.role_admin') if self.env.ref('clickerp_roles.role_admin', raise_if_not_found=False) else None
        self.assertIn(self.env.ref('clickerp_l10n_id_tax.group_tax_user'), accountant.all_implied_ids)
        self.assertNotIn(self.env.ref('clickerp_l10n_id_tax.group_tax_manager'), accountant.all_implied_ids)
        if admin:
            self.assertIn(self.env.ref('clickerp_l10n_id_tax.group_tax_manager'), admin.all_implied_ids)

    def test_02_approval_gate_blocks_closing(self):
        p = self.env['clickerp.tax.vat.period'].create({'year': 2045, 'month': '1'})
        self.assertFalse(p._approval_required())  # nonaktif bawaan
        self.env.ref('clickerp_roles.gate_vat_period').active = True
        self.assertTrue(p._approval_required())
        with self.assertRaises(UserError):
            p.action_close()
        self.assertEqual(p.state, 'draft')

    def test_03_insight_rules_registered(self):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        codes = {r['code'] for r in RULES}
        self.assertTrue({'tax_vat_period_overdue', 'tax_withholding_draft_old'} <= codes)

    def test_04_insight_overdue_period(self):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        self.env['clickerp.tax.vat.period'].create({'year': 2020, 'month': '1'})
        fn = next(r['fn'] for r in RULES if r['code'] == 'tax_vat_period_overdue')
        result = fn(self.env)
        self.assertTrue(result)

    # ---------- diingatkan sebelum batas lapor ----------
    def _card(self, code, day):
        from odoo.addons.clickerp_insights.models.insight_rules import RULES
        with freeze_time(f'{day} 05:00:00'):
            return next(r['fn'] for r in RULES if r['code'] == code)(self.env)

    def test_05_vat_reminder_before_deadline(self):
        self.env['clickerp.tax.vat.period'].search([('state', '=', 'draft')]).unlink()
        period = self.env['clickerp.tax.vat.period'].create({'year': 2044, 'month': '3'})
        self.assertEqual(period.due_report, date(2044, 4, 30))
        card = lambda day: self._card('tax_vat_period_overdue', day)
        self.assertIsNone(card('2044-04-19'), 'H-11 belum muncul')
        early = card('2044-04-20')
        self.assertEqual((early['severity'], early['count']), ('warning', 1))
        self.assertIn('dalam 10 hari', early['title'])
        self.assertIn(period.name, early['title'])
        self.assertEqual(card('2044-04-26')['severity'], 'warning')
        self.assertEqual(card('2044-04-27')['severity'], 'critical', 'H-3 mendesak')
        self.assertIn('hari ini', card('2044-04-30')['title'])
        late = card('2044-05-01')
        self.assertEqual(late['severity'], 'critical')
        self.assertIn('terlambat 1 hari', late['title'])
        self.assertEqual(self.env['clickerp.tax.vat.period'].search(late['domain']), period)
        period.state = 'closed'
        self.assertIsNone(card('2044-05-01'), 'masa yang ditutup tidak diingatkan')

    def test_06_reminder_days_are_settings(self):
        self.env['clickerp.tax.vat.period'].search([('state', '=', 'draft')]).unlink()
        self.env['clickerp.tax.vat.period'].create({'year': 2044, 'month': '3'})
        config = self.env['clickerp.tax.config']._get()
        config.write({'remind_days': 20, 'urgent_days': 7})
        self.assertEqual(self._card('tax_vat_period_overdue', '2044-04-10')['severity'], 'warning')
        self.assertEqual(self._card('tax_vat_period_overdue', '2044-04-23')['severity'], 'critical')
        with self.assertRaises(UserError):
            config.write({'remind_days': 2, 'urgent_days': 5})

    def test_07_withholding_reminder(self):
        """Batas lapor bukti potong bulan Maret adalah 20 April."""
        Slip = self.env['clickerp.tax.withholding']
        Slip.search([('state', '=', 'draft')]).unlink()
        kind = self.env['clickerp.tax.object'].search([], limit=1)
        partner = self.env['res.partner'].create({'name': 'Penerima Potongan'})
        slip = Slip.create({'partner_id': partner.id, 'tax_object_id': kind.id, 'date': '2044-03-31'})
        card = lambda day: self._card('tax_withholding_draft_old', day)
        self.assertIsNone(card('2044-04-09'))
        self.assertEqual(card('2044-04-10')['severity'], 'warning')
        self.assertIn('dalam 10 hari', card('2044-04-10')['title'])
        self.assertEqual(card('2044-04-17')['severity'], 'critical')
        self.assertIn('terlambat 1 hari', card('2044-04-21')['title'])
        slip.date = '2044-04-01'
        self.assertIsNone(card('2044-04-30'), 'masa April baru jatuh tempo 20 Mei')
        self.assertEqual(card('2044-05-10')['count'], 1)

    # ---------- bukti potong yang ditunggu dari pelanggan ----------
    def _withheld(self, day, **vals):
        customer = vals.pop('partner', None) or self.env['res.partner'].create({'name': 'Pelanggan Pemotong'})
        return self.env['clickerp.tax.withheld'].create({
            'partner_id': customer.id, 'tax_object_id': self.env['clickerp.tax.object'].search([], limit=1).id, 'date': day, 'amount': 20000, **vals})

    def test_08_awaited_slip_card(self):
        self.env['clickerp.tax.withheld'].search([]).write({'cancelled': True})
        card = lambda day: self._card('tax_withheld_waiting_old', day)
        slip = self._withheld('2044-03-01')
        self.assertIsNone(card('2044-03-31'), 'tepat 30 hari')
        found = card('2044-04-01')
        self.assertEqual((found['count'], found['amount']), (1, 20000))
        self.assertIn('Pelanggan Pemotong, sudah ditunggu 31 hari', found['body'])
        self.assertEqual(self.env['clickerp.tax.withheld'].search(found['domain']), slip)
        config = self.env['clickerp.tax.config']._get()
        config.withheld_remind_days = 60
        self.assertIsNone(card('2044-04-01'), 'jaraknya mengikuti pengaturan')
        config.withheld_remind_days = 0
        self.assertIsNone(card('2045-04-01'), 'dimatikan')
        config.withheld_remind_days = 30
        slip.file = BinaryBytes(b'%PDF-1.4')
        self.assertIsNone(card('2044-04-01'), 'sudah diterima')
        self._withheld('2044-03-01', cancelled=True)
        self.assertIsNone(card('2044-04-01'), 'dibatalkan')
