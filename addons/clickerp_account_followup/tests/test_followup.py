from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_followup')
class TestFollowup(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env['res.users'])
        cls.Line = cls.env['clickerp.followup.line']
        cls.Line.search([]).unlink()
        cls.l7 = cls.Line.create({'name': 'Pengingat Pertama', 'delay': 7})
        cls.l30 = cls.Line.create({'name': 'Pengingat Kedua', 'delay': 30, 'create_activity': True, 'activity_summary': 'Telepon pelanggan'})
        cls.l60 = cls.Line.create({'name': 'Pengingat Terakhir', 'delay': 60, 'send_email': True})
        cls.finance = cls.env['res.users'].create({'name': 'Staf Penagihan', 'login': 'tagih_fu', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})

    def _partner(self, name, email='pelanggan@contoh.test'):
        return self.env['res.partner'].create({'name': name, 'email': email})

    def _inv(self, partner, days_overdue, amount=1000000):
        due = self.today - timedelta(days=days_overdue)
        m = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': due - timedelta(days=30), 'invoice_date_due': due, 'date': due - timedelta(days=30),
                                             'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _emails(self, partner):
        return self.env['mail.mail'].sudo().search([('recipient_ids', 'in', partner.ids)])

    # ------------------------------------------------------------------ tingkat bertahap
    def test_level_selected_by_days_and_email_sent_once(self):
        p = self._partner('Pelanggan FU 1')
        inv = self._inv(p, 10)
        self.assertEqual(p.followup_status, 'in_need_of_action')
        self.assertEqual(p.clickerp_followup_process(), 1)
        self.assertEqual(p.followup_line_id, self.l7)
        self.assertEqual(p.followup_next_action_date, inv.invoice_date_due + timedelta(days=30))
        mails = self._emails(p)
        self.assertEqual(len(mails), 1)
        self.assertIn(inv.name, mails.body_html)                         # tabel faktur ikut di badan email
        self.assertIn('Pengingat pembayaran', mails.subject)
        self.assertEqual(p.followup_status, 'with_overdue_invoices')     # tanggal berikutnya di masa depan
        self.assertEqual(p.clickerp_followup_process(), 0)               # tidak terkirim ganda
        self.assertEqual(len(self._emails(p)), 1)
        self.assertEqual(p.clickerp_followup_process(force=True), 1)     # dipaksa: terkirim lagi
        self.assertEqual(len(self._emails(p)), 2)

    def test_higher_level_creates_activity(self):
        p = self._partner('Pelanggan FU 2')
        self._inv(p, 45)
        p.followup_responsible_id = self.finance
        p.clickerp_followup_process()
        self.assertEqual(p.followup_line_id, self.l30)
        act = p.activity_ids.filtered(lambda a: a.summary == 'Telepon pelanggan')
        self.assertEqual((len(act), act.user_id), (1, self.finance))
        self.assertEqual(p.followup_next_action_date, self.today - timedelta(days=45) + timedelta(days=60))

    def test_before_first_level_only_schedules_next_date(self):
        p = self._partner('Pelanggan FU 3')
        inv = self._inv(p, 3)
        p.clickerp_followup_process()
        self.assertFalse(p.followup_line_id)
        self.assertEqual(p.followup_next_action_date, inv.invoice_date_due + timedelta(days=7))
        self.assertFalse(self._emails(p))

    def test_payment_resets_followup(self):
        p = self._partner('Pelanggan FU 4')
        inv = self._inv(p, 10)
        p.clickerp_followup_process()
        self.assertTrue(p.followup_line_id)
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create(
            {'payment_date': self.today, 'amount': inv.amount_total}).action_create_payments()
        p.clickerp_followup_process()
        self.assertEqual((p.followup_line_id.id, p.followup_next_action_date, p.followup_status), (False, False, 'no_action_needed'))

    def test_partner_without_email_is_logged_not_failed(self):
        p = self._partner('Tanpa Email', email=False)
        self._inv(p, 10)
        p.clickerp_followup_process()
        self.assertFalse(self._emails(p))
        self.assertIn('tidak punya alamat email', ' '.join(p.message_ids.mapped('body')))

    # ------------------------------------------------------------------ status, filter, cron
    def test_status_search_filters(self):
        need = self._partner('FU Perlu')
        wait = self._partner('FU Tunggu')
        clean = self._partner('FU Bersih')
        self._inv(need, 10)
        self._inv(wait, 10)
        wait.followup_next_action_date = self.today + timedelta(days=5)
        P = self.env['res.partner']
        ids = (need | wait | clean).ids
        self.assertEqual(P.search([('id', 'in', ids), ('followup_status', '=', 'in_need_of_action')]), need)
        self.assertEqual(P.search([('id', 'in', ids), ('followup_status', '=', 'with_overdue_invoices')]), wait)
        self.assertEqual(P.search([('id', 'in', ids), ('followup_status', '=', 'no_action_needed')]), clean)
        self.assertEqual(P.search([('id', 'in', ids), ('followup_status', '!=', 'no_action_needed')]), need | wait)
        self.assertEqual(set(P.search([('id', 'in', ids), ('followup_status', 'in', ('in_need_of_action', 'with_overdue_invoices'))]).ids), {need.id, wait.id})

    def test_cron_processes_only_automatic_partners_when_enabled(self):
        auto, manual = self._partner('FU Otomatis'), self._partner('FU Manual')
        manual.followup_reminder_type = 'manual'
        for p in (auto, manual):
            self._inv(p, 10)
        company = self.env.company
        company.clickerp_followup_enabled = False
        self.env['res.partner']._cron_followup()
        self.assertFalse(auto.followup_line_id)                       # fitur mati di perusahaan ini
        company.clickerp_followup_enabled = True
        self.env['res.partner']._cron_followup()
        self.assertEqual(auto.followup_line_id, self.l7)
        self.assertFalse(manual.followup_line_id)

    # ------------------------------------------------------------------ kirim manual & laporan
    def test_send_wizard_prefills_and_sends(self):
        p = self._partner('FU Kirim')
        inv = self._inv(p, 12)
        wiz = self.env['clickerp.followup.send'].with_context(default_partner_id=p.id).create({})
        self.assertIn('Pengingat pembayaran', wiz.subject)
        self.assertIn(inv.name, wiz.body)
        wiz.action_send()
        self.assertIn(inv.name, ' '.join(p.message_ids.mapped('body')))
        no_mail = self._partner('FU Tanpa Email', email=False)
        self._inv(no_mail, 12)
        with self.assertRaises(UserError):
            self.env['clickerp.followup.send'].with_context(default_partner_id=no_mail.id).create({}).action_send()

    def test_report_lists_overdue_partners(self):
        p = self._partner('FU Laporan')
        inv = self._inv(p, 20)
        p.clickerp_followup_process()
        rep = self.env['account.report'].clickerp_by_key('tindak_lanjut')
        data = rep.clickerp_get_report({'date_to': self.today.isoformat()})
        row = next(l for l in data['lines'] if l['name'] == 'FU Laporan')
        self.assertEqual((row['columns'][0]['text'], row['columns'][1]['raw'], row['columns'][2]['raw']), ('Pengingat Pertama', 20.0, 1000000.0))
        kids = rep.clickerp_unfold({'date_to': self.today.isoformat()}, row['unfold_token'])
        self.assertIn(inv.name, kids[0]['name'])

    # ------------------------------------------------------------------ aturan & akses
    def test_unique_delay_and_acl(self):
        with self.assertRaises(Exception):
            with self.cr.savepoint():
                self.Line.create({'name': 'Duplikat', 'delay': 7})
        with self.assertRaises(AccessError):
            self.Line.with_user(self.finance).create({'name': 'x', 'delay': 99})

    def test_overdue_invoices_action(self):
        p = self._partner('FU Aksi')
        inv = self._inv(p, 9)
        self.assertEqual(p.action_clickerp_overdue_invoices()['domain'], [('id', 'in', inv.ids)])

    # ------------------------------------------------------------------ tabel faktur di pesan
    def test_table_is_markup_with_indonesian_format_and_escaped_data(self):
        """Tabel tampil sebagai tabel (bukan kode HTML), angka/tanggal berformat Indonesia, dan isi data tetap di-escape."""
        p = self._partner('Pelanggan FU Tabel')
        inv = self._inv(p, 10, amount=2775000)
        inv.name = 'INV/<b>x</b>/1'
        table = p._clickerp_followup_table(inv)
        self.assertIn('2.775.000', table)
        self.assertNotIn('2,775,000', table)
        self.assertNotIn(str(inv.invoice_date_due), table)     # bukan 2026-11-02
        self.assertIn(str(inv.invoice_date_due.year), table)
        self.assertIn('&lt;b&gt;x&lt;/b&gt;', table)
        self.assertNotIn('<b>x</b>', table)
        body = self.env['clickerp.followup.send'].with_context(default_partner_id=p.id).default_get(['partner_id', 'subject', 'body'])['body']
        self.assertIn('<table', body)
        self.assertNotIn('&lt;table', body)
        p.clickerp_followup_process()
        self.assertNotIn('&lt;table', self._emails(p).body_html)
