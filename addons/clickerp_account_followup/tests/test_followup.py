from datetime import timedelta

from freezegun import freeze_time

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

    def _line(self, amount, company=None):
        account = self.env['account.account'].with_company(company or self.env.company).search([('account_type', '=', 'income'), ('company_ids', 'parent_of', (company or self.env.company).id)], limit=1)
        return [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'account_id': account.id, 'tax_ids': [(5,)]})]

    def _inv(self, partner, days_overdue, amount=1000000):
        due = self.today - timedelta(days=days_overdue)
        m = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': due - timedelta(days=30), 'invoice_date_due': due, 'date': due - timedelta(days=30),
                                             'invoice_line_ids': self._line(amount)})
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

    def _cron(self, partner):
        """Jalankan jadwal harian sekali. → jumlah surat pelanggan ini sejauh ini."""
        self.env.company.clickerp_followup_enabled = True
        self.env['res.partner']._cron_followup()
        return len(self._emails(partner))

    def test_last_level_is_sent_once(self):
        p = self._partner('FU Terakhir')
        self._inv(p, 70)
        self.assertEqual([self._cron(p) for _hari in range(3)], [1, 1, 1], 'surat terakhir tidak dikirim ulang tiap hari')
        self.assertEqual((p.followup_line_id, p.followup_next_action_date), (self.l60, False))
        self.assertEqual(p.followup_status, 'in_need_of_action', 'tetap di daftar: giliran orang yang menindak')
        p.followup_next_action_date = self.today
        self.assertEqual([self._cron(p), self._cron(p)], [2, 2], 'tanggal yang diisi sendiri tetap dituruti, sekali')

    def test_last_level_without_email_is_noted_once(self):
        p = self._partner('FU Terakhir Tanpa Email', email=False)
        self._inv(p, 70)
        self._cron(p)
        notes = len(p.message_ids)
        self._cron(p)
        self.assertEqual(len(p.message_ids), notes)

    def test_new_level_after_the_last_one(self):
        """Tingkat yang ditambahkan belakangan hanya menjadwalkan, tidak mengulang surat yang sudah terkirim."""
        p = self._partner('FU Tingkat Baru')
        inv = self._inv(p, 70)
        self._cron(p)
        l90 = self.Line.create({'name': 'Somasi', 'delay': 90})
        self.assertEqual(self._cron(p), 1)
        self.assertEqual(p.followup_next_action_date, inv.invoice_date_due + timedelta(days=90))
        l90.delay = 65
        p.followup_next_action_date = False
        self.assertEqual((self._cron(p), p.followup_line_id), (2, l90), 'tingkat yang lebih tinggi tetap berjalan')

    def test_cron_uses_the_company_day(self):
        """Jadwal harian berjalan sebagai pengguna sistem tanpa zona waktu. Pukul 01.10 WIB tanggalnya sudah berganti."""
        self.env.company.tz = 'Asia/Jakarta'
        self.env.user.tz = False
        p = self._partner('FU Dini Hari')
        inv = self._inv(p, 0)
        inv.invoice_date_due = '2027-03-01'
        with freeze_time('2027-03-07 18:10:00'):
            self.assertEqual(self._cron(p), 1, '8 Maret pukul 01.10 WIB: sudah 7 hari')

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

    # ------------------------------------------------------------------ dua perusahaan
    def _second_company(self):
        company = self.env['res.company'].create({'name': 'Perusahaan Kedua', 'currency_id': self.env.company.currency_id.id, 'country_id': self.env.company.country_id.id})
        self.env.user.company_ids |= company
        self.env['account.chart.template'].try_loading('generic_coa', company=company, install_demo=False)
        level = self.Line.create({'name': 'Pengingat Kedua Perusahaan', 'delay': 7, 'company_id': company.id})
        return company, level

    def test_each_company_reminds_its_own_invoices_once(self):
        first = self.env.company
        second, level = self._second_company()
        p = self._partner('FU Dua Perusahaan')
        ours, theirs = self._inv(p, 10), self.with_company_invoice(second, p, 40)
        (first | second).clickerp_followup_enabled = True
        for _hari in range(3):
            self.env['res.partner']._cron_followup()
        mails = self._emails(p)
        self.assertEqual(len(mails), 2, 'satu surat dari tiap perusahaan, tidak berulang')
        for company, own, other in ((first, ours, theirs), (second, theirs, ours)):
            mail = mails.filtered(lambda m: own.name in m.body_html)
            self.assertEqual(len(mail), 1)
            self.assertNotIn(other.name, mail.body_html, 'faktur perusahaan lain tidak ikut')
            self.assertIn(company.name, mail.subject)
        self.assertEqual((p.with_company(first).followup_line_id, p.with_company(second).followup_line_id), (self.l7, level))
        self.assertEqual(p.with_company(first).followup_next_action_date, ours.invoice_date_due + timedelta(days=30))
        self.assertFalse(p.with_company(second).followup_next_action_date)

    def with_company_invoice(self, company, partner, days):
        due = self.today - timedelta(days=days)
        move = self.env['account.move'].with_company(company).create({
            'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': due, 'invoice_date_due': due, 'name': 'KEDUA/%s' % days,
            'invoice_line_ids': self._line(500000, company)})
        move.action_post()
        return move

    def test_status_and_letter_follow_the_active_company(self):
        second, _level = self._second_company()
        p = self._partner('FU Status')
        theirs = self.with_company_invoice(second, p, 10)
        there = p.with_company(second)
        self.assertEqual((p.followup_status, there.followup_status), ('no_action_needed', 'in_need_of_action'))
        self.assertNotIn(p, self.env['res.partner'].search([('followup_status', '!=', 'no_action_needed')]))
        self.assertIn(p, self.env['res.partner'].with_company(second).search([('followup_status', '!=', 'no_action_needed')]))
        wizard = self.env['clickerp.followup.send'].with_context(there.action_clickerp_followup_send()['context']).create({})
        self.assertIn(theirs.name, wizard.body, 'surat dari kartu faktur perusahaan kedua memuat fakturnya, apa pun perusahaan yang sedang aktif')
        self.assertIn(second.name, wizard.subject)

    def test_branch_invoices_belong_to_the_parent_unless_it_reminds_by_itself(self):
        parent = self.env.company
        branch = self.env['res.company'].create({'name': 'Cabang FU', 'parent_id': parent.id})
        self.env.user.company_ids |= branch
        p = self._partner('FU Cabang')
        p.with_company(branch).property_account_receivable_id = p.property_account_receivable_id
        move = self.with_company_invoice(branch, p, 10)
        self.assertEqual(p._clickerp_overdue_invoices(), move)
        branch.clickerp_followup_enabled = True
        self.assertFalse(p._clickerp_overdue_invoices(), 'cabang menagih sendiri')
        self.assertEqual(p.with_company(branch)._clickerp_overdue_invoices(), move)
