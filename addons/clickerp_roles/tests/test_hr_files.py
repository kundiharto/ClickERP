"""Berkas SDM, Keuangan, dan Legal hanya terbaca orang yang memang boleh membuka data asalnya."""
import base64

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrFiles(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Doc = cls.env['clickerp.documents.document']
        cls.folder = cls.env.ref('clickerp_documents.folder_hr')
        cls.users = {role: cls._user(role) for role in (
            'role_sales', 'role_sales_manager', 'role_warehouse', 'role_supply', 'role_supply_manager', 'role_accountant', 'role_service',
            'role_production', 'role_hr', 'role_hr_manager', 'role_finance_manager', 'role_director')}
        cls.employee = cls.env['hr.employee'].create({'name': 'Karyawan Berkas Uji'})

    @classmethod
    def _user(cls, role):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Berkas %s' % role, 'login': 'berkas_%s' % role, 'group_ids': [(6, 0, [cls.env.ref('clickerp_roles.%s' % role).id])]})

    def _copy(self, record, uploader=None):
        att = self.env['ir.attachment'].with_user(uploader or self.users['role_hr']).sudo().create({
            'name': 'ktp.pdf', 'raw': b'pribadi', 'res_model': record._name, 'res_id': record.id})
        return self.Doc.search([('source_attachment_id', '=', att.id)])

    def _readers(self, doc):
        self.env.flush_all()  # di pemakaian nyata unggahan dan pembacaan adalah dua permintaan terpisah
        return {role for role, user in self.users.items() if self.Doc.with_user(user).search_count([('id', '=', doc.id)])}

    def test_employee_file(self):
        self.assertEqual(self._readers(self._copy(self.employee)), {'role_hr', 'role_hr_manager'})

    def test_payslip_and_appraisal_match_their_source(self):
        user = self.users['role_sales']
        self.employee.user_id = user
        slip = self.env['hr.payslip'].create({'name': 'Slip', 'employee_id': self.employee.id, 'date_from': '2026-11-01', 'date_to': '2026-11-30'})
        appraisal = self.env['hr.appraisal'].create({'employee_id': self.employee.id})
        first = self._copy(appraisal, user)
        doc = self._copy(slip)
        self.assertEqual(first.folder_id, doc.folder_id)
        for copy, source in ((doc, slip), (first, appraisal)):
            readers = self._readers(copy)
            self.assertLessEqual(readers, {role for role, u in self.users.items() if source.with_user(u).has_access('read')})
            self.assertIn('role_hr_manager', readers)
            self.assertNotIn('role_sales', readers)

    def test_file_put_directly_in_the_hr_folder(self):
        doc = self.Doc.create({'name': 'kontrak.pdf', 'folder_id': self.folder.id, 'datas': base64.b64encode(b'x').decode()})
        self.assertEqual(self._readers(doc), {'role_hr', 'role_hr_manager'})

    def test_vendor_bill_copy_follows_accounting(self):
        partner = self.env['res.partner'].create({'name': 'Pemasok Berkas'})
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': partner.id})
        readers = self._readers(self._copy(bill, self.users['role_accountant']))
        self.assertIn('role_accountant', readers)
        self.assertNotIn('role_warehouse', readers)

    def _put(self, xmlid):
        return self.Doc.create({'name': 'berkas.pdf', 'folder_id': self.env.ref('clickerp_documents.%s' % xmlid).id,
                                'datas': base64.b64encode(b'x').decode()})

    def test_finance_folder_is_for_finance_and_director(self):
        self.assertEqual(self._readers(self._put('folder_finance')), {'role_accountant', 'role_finance_manager', 'role_director'})

    def test_legal_folder_is_for_director(self):
        doc = self._put('folder_legal')
        self.assertEqual(self._readers(doc), {'role_director'})
        self.env['clickerp.documents.permission'].create({'folder_id': doc.folder_id.id, 'partner_id': self.users['role_hr'].partner_id.id})
        self.assertEqual(self._readers(doc), {'role_director', 'role_hr'})

    def test_other_folders_stay_open(self):
        self.assertEqual(self._readers(self._put('folder_sales')), set(self.users))
