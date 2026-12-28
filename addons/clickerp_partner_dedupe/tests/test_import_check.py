"""Tes impor kontak menyebut baris yang isiannya keliru, tanpa menahan apa pun dan tanpa mengubah impor sungguhan."""
from base64 import b64encode

from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.import_check import valid_email, valid_phone

OPTIONS = {'has_headers': True, 'separator': ',', 'quoting': '"', 'encoding': 'utf-8', 'date_format': '', 'datetime_format': '',
           'float_thousand_separator': ',', 'float_decimal_separator': '.', 'advanced': False, 'keep_matches': False, 'skip': 0}


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe')
class TestImportCheck(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, 'impor_uji', groups='base.group_user,base.group_partner_manager,base.group_allow_export')

    def load(self, rows, fields=('name', 'phone', 'email', 'vat'), model='res.partner', dryrun=True, user=None, **options):
        text = '\n'.join(','.join(r) for r in [fields, *rows])
        wizard = self.env['base_import.import'].with_user(user or self.user).create(
            {'res_model': model, 'file': b64encode(text.encode()).decode(), 'file_name': 'uji.csv', 'file_type': 'text/csv'})
        return wizard.execute_import(list(fields), list(fields), {**OPTIONS, **options}, dryrun=dryrun)

    def warned(self, result):
        return {w['label']: [row[0] for row in w['rows']] for w in result['clickerp_row_warnings']}

    ROWS = [('Impor Benar', '0812-3456-7890', 'benar@example.com', '01.234.567.8-901.000'),
            ('Impor Kosong', '', '', ''),
            ('Impor Huruf', 'hubungi budi', 'bukan email', '12345'),
            ('Impor Pendek', '123', 'a@b', '')]

    def test_wrong_rows_are_named_and_empty_ones_pass(self):
        result = self.load(self.ROWS)
        self.assertEqual(len(result['ids']), 4, 'peringatan tidak menahan impor')
        self.assertFalse(result['messages'])
        self.assertEqual(self.warned(result), {'Telepon': [4, 5], 'Email': [4, 5], 'NPWP': [4]})
        self.assertEqual(result['clickerp_row_warnings'][0]['rows'][0], [4, 'hubungi budi', 'Impor Huruf'])
        self.assertFalse(self.env['res.partner'].search([('name', '=like', 'Impor %')]))
        self.assertEqual(self.warned(self.load(self.ROWS[:2])), {})

    def test_real_import_is_unchanged(self):
        result = self.load(self.ROWS, dryrun=False)
        self.assertNotIn('clickerp_row_warnings', result)
        partners = self.env['res.partner'].browse(result['ids'])
        self.assertEqual(partners.mapped('phone'), ['0812-3456-7890', False, 'hubungi budi', '123'])

    def test_other_models_are_not_checked(self):
        result = self.load([('Lead Uji', 'abc')], fields=('name', 'phone'), model='crm.lead', user=self.env.ref('base.user_admin'))
        self.assertTrue(result['ids'])
        self.assertNotIn('clickerp_row_warnings', result)

    def test_row_numbers_in_later_batches_and_without_header(self):
        first = self.load(self.ROWS, limit=2)
        self.assertEqual((first['nextrow'], self.warned(first)), (2, {}))
        self.assertEqual(self.warned(self.load(self.ROWS, limit=2, skip=2))['Telepon'], [4, 5])
        text = 'Impor Tanpa Judul,abc'
        wizard = self.env['base_import.import'].with_user(self.user).create(
            {'res_model': 'res.partner', 'file': b64encode(text.encode()).decode(), 'file_name': 'uji.csv', 'file_type': 'text/csv'})
        self.assertEqual(self.warned(wizard.execute_import(['name', 'phone'], [], {**OPTIONS, 'has_headers': False}, dryrun=True)), {'Telepon': [1]})

    def test_foreign_contacts_follow_their_country(self):
        rows = [('Impor Singapura', '6123 4567', 'Singapore', '201812345K'), ('Impor Lokal', '6123 4567', 'Indonesia', '201812345')]
        found = self.warned(self.load(rows, fields=('name', 'phone', 'country_id', 'vat')))
        self.assertEqual(found.get('NPWP'), [3], 'NPWP hanya diperiksa untuk kontak Indonesia')
        self.assertNotIn(2, found.get('Telepon', []))

    def test_nik_and_child_contacts(self):
        rows = [('Impor Induk', '3174012305900001', 'Anak Uji', 'xyz'), ('Impor Lain', '1111111111111111', '', '')]
        result = self.load(rows, fields=('name', 'clickerp_nik', 'child_ids/name', 'child_ids/phone'), user=self.env.ref('base.user_admin'))
        self.assertEqual(self.warned(result), {'Telepon': [2], 'NIK': [3]})
        self.assertEqual(result['clickerp_row_warnings'][0]['rows'][0][2], 'Anak Uji')

    def test_what_counts_as_valid(self):
        for phone in ('0812 3456 7890', '+62 812-3456-7890', '(021) 555-1234', '021-5551234 ext. 12', '021-5551234x12', '+65 6123 4567', '81234567890'):
            self.assertTrue(valid_phone(phone), phone)
        for phone in ('0812-BUDI-1234', 'abc', '123', '-', '8.12346E+10', '00000000000'):
            self.assertFalse(valid_phone(phone), phone)
        for email in ('a@example.com', 'Budi <budi@example.co.id>', 'a@example.com; b@example.com'):
            self.assertTrue(valid_email(email), email)
        for email in ('a@b', 'budi', 'a@example.com, budi', 'a b@example.com', ';'):
            self.assertFalse(valid_email(email), email)
