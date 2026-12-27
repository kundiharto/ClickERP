from datetime import date

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase


class MonthCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Perusahaan sendiri, supaya mutasi bank dan draf lain di database tidak ikut diperiksa.
        cls.company = cls.env['res.company'].create({'name': 'Perusahaan Tutup Bulan', 'country_id': cls.env.ref('base.id').id})
        cls.env['account.chart.template'].try_loading('generic_coa', company=cls.company, install_demo=False)
        cls.company.clickerp_month_closing = True
        cls.accountant = new_test_user(cls.env, 'tutup_akuntan', 'base.group_user,account.group_account_user', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.boss = new_test_user(cls.env, 'tutup_admin', 'base.group_user,account.group_account_user,account.group_account_manager', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Bulan', 'company_id': False})
        cls.startClassPatcher(freeze_time('2041-02-10 05:00:00'))

    def _closing(self, user=None, **vals):
        return self.env['clickerp.closing'].with_user(user or self.accountant).create(vals)

    def _entry(self, day, user=None, post=True):
        accounts = self.env['account.account'].with_company(self.company)
        income, expense = (accounts.search([('account_type', '=', kind), ('company_ids', 'in', self.company.ids)], limit=1) for kind in ('income', 'expense'))
        move = self.env['account.move'].with_user(user or self.boss).create({'move_type': 'entry', 'date': day, 'line_ids': [
            (0, 0, {'name': 'uji', 'account_id': expense.id, 'debit': 100}), (0, 0, {'name': 'uji', 'account_id': income.id, 'credit': 100})]})
        if post:
            move.action_post()
        return move

    def _wizard(self, action, **vals):
        wizard = self.env[action['res_model']].with_user(self.boss).browse(action['res_id'])
        wizard.write(vals)
        return wizard

    def _lock(self, closing):
        closing = closing.with_user(self.boss)
        if closing.state == 'draft':
            closing.action_review()
        self._wizard(closing.action_lock()).action_confirm()
        return closing


@tagged('post_install', '-at_install', 'clickerp_account_closing')
class TestMonthClosing(MonthCommon):
    """Tutup bulan: disiapkan Akuntan, dikunci dan dibuka kembali hanya oleh Administrator Akuntansi."""

    def test_01_off_by_default(self):
        other = self.env['res.company'].create({'name': 'Belum Menyalakan'})
        self.assertFalse(other.clickerp_month_closing)
        with self.assertRaisesRegex(ValidationError, 'belum dinyalakan'):
            self.env['clickerp.closing'].create({'company_id': other.id, 'kind': 'month', 'date_from': '2041-01-01', 'date_to': '2041-01-31'})

    def test_02_period_is_prefilled(self):
        closing = self._closing()
        self.assertEqual((closing.kind, closing.date_from, closing.date_to), ('month', date(2041, 1, 1), date(2041, 1, 31)))
        self.assertEqual(closing.name, 'Penutupan Januari 2041')
        with Form(self.env['clickerp.closing'].with_user(self.accountant)) as form:
            form.date_from = '2040-11-17'
            self.assertEqual((form.date_from, form.date_to), (date(2040, 11, 1), date(2040, 11, 30)), 'selalu satu bulan penuh')
        with self.assertRaisesRegex(ValidationError, 'satu bulan penuh'):
            self._closing(date_from='2040-10-02', date_to='2040-10-31')

    def test_03_lock_then_post(self):
        self._entry('2041-01-05')
        closing = self._closing()
        closing.action_review()
        self.assertEqual(closing.state, 'reviewed')
        with self.assertRaises(AccessError):
            closing.action_lock()
        closing = closing.with_user(self.boss)
        wizard = self._wizard(closing.action_lock())
        self.assertFalse(self.company.fiscalyear_lock_date, 'pratinjau belum mengunci')
        self.assertEqual((wizard.current_lock_date, wizard.new_lock_date, wizard.entry_count), (False, date(2041, 1, 31), 1))
        self.assertIn('Semua bulan sebelumnya ikut terkunci', wizard.warnings)
        wizard.action_confirm()
        self.assertEqual((closing.state, closing.lock_date, self.company.fiscalyear_lock_date), ('submitted', date(2041, 1, 31), date(2041, 1, 31)))
        self.assertGreater(self._entry('2041-01-20').date, date(2041, 1, 31), 'dokumen susulan pindah ke bulan yang terbuka')
        self.assertEqual(self._entry('2041-02-05').date, date(2041, 2, 5))

    def test_04_locked_documents_cannot_change(self):
        move = self._entry('2041-01-05')
        self._lock(self._closing())
        with self.assertRaises(UserError):
            move.with_user(self.boss).button_draft()

    def test_05_errors_block(self):
        draft = self._entry('2040-12-05', post=False)   # sisa bulan lama ikut terkunci, jadi ikut diperiksa
        closing = self._closing(self.boss)
        closing.action_review()
        with self.assertRaisesRegex(UserError, 'Entri Draf'):
            closing.action_lock()
        draft.unlink()
        closing.action_refresh_checks()
        self._lock(closing)

    def test_06_running_month_is_refused(self):
        closing = self._closing(self.boss, date_from='2041-02-01', date_to='2041-02-28')
        closing.action_review()
        with self.assertRaisesRegex(UserError, 'belum berakhir'):
            closing.action_lock()

    def test_07_reopen_needs_reason_and_rights(self):
        closing = self._lock(self._closing())
        with self.assertRaises(AccessError):
            closing.with_user(self.accountant).action_reopen()
        with self.assertRaises(AccessError):
            closing.with_user(self.accountant).write({'state': 'draft'})
        with self.assertRaisesRegex(UserError, 'Buka Kembali'):
            closing.action_reset()
        with self.assertRaisesRegex(UserError, 'tidak dapat dihapus'):
            closing.unlink()
        action = closing.action_reopen()
        with self.assertRaisesRegex(UserError, 'alasan'):
            self._wizard(action).action_confirm()
        wizard = self._wizard(action, reason='Tagihan listrik salah akun')
        self.assertTrue(wizard.reopening)
        self.assertEqual(wizard.new_lock_date, date(2040, 12, 31), 'hanya bulan ini yang terbuka')
        wizard.action_confirm()
        self.assertEqual((closing.state, self.company.fiscalyear_lock_date), ('draft', date(2040, 12, 31)))
        self.assertIn('Tagihan listrik salah akun', closing.message_ids[0].body)
        self.assertEqual(closing.message_ids[0].author_id, self.boss.partner_id)
        self.assertEqual(self._entry('2041-01-20').date, date(2041, 1, 20))

    def test_08_reopen_from_the_newest(self):
        december = self._lock(self._closing(date_from='2040-12-01', date_to='2040-12-31'))
        january = self._closing()
        self.assertEqual(january.date_from, date(2041, 1, 1), 'mulai setelah tanggal kunci')
        self._lock(january)
        with self.assertRaisesRegex(UserError, 'lebih baru dulu'):
            december.action_reopen()

    def test_09_accountant_only_prepares(self):
        closing = self._closing()
        closing.action_review()
        with self.assertRaises(AccessError):
            closing.write({'state': 'submitted'})
        with self.assertRaises(AccessError):
            self._closing(date_from='2040-10-01', date_to='2040-10-31', state='submitted')
        with self.assertRaises(AccessError):
            self._closing(kind='year', date_from='2040-01-01', date_to='2040-12-31')

    def test_10_year_after_months(self):
        """Tahunan tetap bisa diselesaikan walau bulan sesudahnya sudah dikunci, dan jalan mundurnya sekarang ada."""
        year = self._closing(self.boss, kind='year', date_from='2040-01-01', date_to='2040-12-31')
        year.action_review()
        year.action_validate()
        january = self._lock(self._closing())
        with self.assertRaisesRegex(UserError, 'sudah terkunci'):
            year.action_closing_entry()
        year.action_submit()
        self.assertEqual((year.state, self.company.fiscalyear_lock_date), ('submitted', date(2041, 1, 31)), 'tanggal kunci tidak mundur')
        self._wizard(january.action_reopen(), reason='Koreksi').action_confirm()
        self._wizard(year.action_reopen(), reason='Koreksi audit').action_confirm()
        self.assertEqual(year.state, 'draft')

    def test_11_month_inside_a_locked_year(self):
        december = self._lock(self._closing(date_from='2040-12-01', date_to='2040-12-31'))
        year = self._closing(self.boss, kind='year', date_from='2040-01-01', date_to='2040-12-31')
        year.action_review()
        year.action_validate()
        year.action_submit()
        with self.assertRaisesRegex(UserError, 'Penutupan Tahunan 2040 sudah dikunci'):
            december.action_reopen()
        self._wizard(year.action_reopen(), reason='Koreksi').action_confirm()
        self.assertEqual(self.company.fiscalyear_lock_date, date(2040, 12, 31), 'bulannya tetap terkunci')
        december.action_reopen()
