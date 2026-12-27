"""Hasil tanda tangan tidak lebih terbuka daripada data asalnya: kontrak kerja hanya untuk petugas SDM, perjanjian pelanggan hanya untuk yang boleh membuka pesanannya."""
from odoo.addons.clickerp_sign.tests.test_sign import PNG, make_pdf
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSignResults(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Doc = cls.env['clickerp.documents.document']
        cls.inbox = cls.env.ref('clickerp_documents.folder_inbox')
        cls.hr_folder = cls.env.ref('clickerp_documents.folder_hr')
        cls.users = {role: cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Hasil %s' % role, 'login': 'hasil_%s' % role, 'group_ids': [(6, 0, [cls.env.ref('clickerp_roles.%s' % role).id])]})
            for role in ('role_sales_manager', 'role_warehouse', 'role_service', 'role_hr', 'role_hr_manager')}
        cls.role = cls.env.ref('clickerp_sign.role_party1')
        cls.template = cls.env['clickerp.sign.template'].create({'name': 'Naskah Uji', 'datas': make_pdf(1), 'item_ids': [
            (0, 0, {'name': 'TTD', 'type': 'signature', 'role_id': cls.role.id, 'page': 1, 'pos_x': 10, 'pos_y': 80, 'width': 30, 'height': 10})]})
        cls.partner = cls.env['res.partner'].create({'name': 'Penandatangan Uji', 'email': 'ttd@example.com'})
        cls.employee = cls.env['hr.employee'].create({'name': 'Karyawan Kontrak Uji', 'work_contact_id': cls.partner.id})

    def _wizard(self, record, user=None):
        Wizard = self.env['clickerp.sign.send.wizard'].with_user(user or self.env.user)
        return Wizard.with_context(default_res_model=record._name, default_res_id=record.id).create({
            'template_id': self.template.id, 'line_ids': [(0, 0, {'role_id': self.role.id, 'partner_id': self.partner.id})]})

    def _signed(self, record=None, user=None, **vals):
        """Permintaan yang sudah ditandatangani semua pihak."""
        request = self.env['clickerp.sign.request'].with_user(user or self.env.user).create({
            'name': 'Naskah', 'template_id': self.template.id, 'signer_ids': [(0, 0, {'role_id': self.role.id, 'partner_id': self.partner.id})],
            **({'res_model': record._name, 'res_id': record.id} if record else {}), **vals})
        return self._finish(request)

    def _finish(self, request):
        before = self.Doc.search([])
        request.action_send()
        signer = request.sudo().signer_ids
        signer.submit({str(item.id): PNG for item in signer._items()})
        self.assertEqual(request.state, 'signed')
        self.env.flush_all()
        return self.Doc.search([('name', 'like', 'Naskah (')]) - before

    def _readers(self, docs):
        self.env.invalidate_all()
        found = [{role for role, user in self.users.items() if self.Doc.with_user(user).search_count([('id', '=', doc.id)])} for doc in docs]
        self.assertEqual(len(found), 2, 'hasil dan sertifikatnya')
        self.assertEqual(found[0], found[1])
        return found[0]

    def test_employee_contract_goes_to_the_hr_folder(self):
        docs = self._signed(self.employee, self.users['role_hr'])
        self.assertEqual(docs.folder_id, self.hr_folder)
        self.assertEqual(self._readers(docs), {'role_hr', 'role_hr_manager'})

    def test_employee_contract_stays_closed_in_an_open_folder(self):
        docs = self._signed(self.employee, self.users['role_hr'], folder_id=self.inbox.id)
        self.assertEqual(docs.folder_id, self.inbox, 'pilihan foldernya tetap dihormati')
        self.assertEqual(self._readers(docs), {'role_hr', 'role_hr_manager'})

    def test_form_shows_the_hr_folder(self):
        self.assertEqual(self._wizard(self.employee, self.users['role_hr']).folder_id, self.hr_folder)
        self.assertFalse(self._wizard(self.partner).folder_id)

    def test_customer_agreement_follows_its_order(self):
        order = self.env['sale.order'].create({'partner_id': self.partner.id})
        docs = self._signed(order)
        self.assertEqual(docs.folder_id, self.inbox)
        readers = self._readers(docs)
        self.assertEqual(readers, {role for role, user in self.users.items() if order.with_user(user)._filtered_access('read')})
        self.assertIn('role_sales_manager', readers)
        self.assertNotIn('role_service', readers)

    def test_request_without_a_record_belongs_to_its_sender(self):
        docs = self._signed(user=self.users['role_hr'])
        self.assertIn('role_hr', self._readers(docs))
        self.assertFalse(self._readers(docs) & {'role_sales_manager', 'role_warehouse', 'role_service'})

    def test_contact_does_not_open_its_agreement(self):
        """Hampir semua orang boleh membuka kontak, termasuk kontak karyawan. Isi perjanjiannya tidak ikut terbuka."""
        docs = self._signed(self.partner, self.users['role_hr'])
        self.assertIn('role_hr', self._readers(docs))
        self.assertFalse(self._readers(docs) & {'role_sales_manager', 'role_warehouse', 'role_service'})

    def test_chosen_folder_decides_for_other_documents(self):
        docs = self._signed(folder_id=self.inbox.id)
        self.assertEqual(self._readers(docs), set(self.users))

    def test_older_results_are_closed_too(self):
        order = self.env['sale.order'].create({'partner_id': self.partner.id})
        contract, agreement, chosen = self._signed(self.employee), self._signed(order), self._signed(folder_id=self.inbox.id)
        requests = self.env['clickerp.sign.request'].search([('name', '=', 'Naskah')], order='id')
        for docs, request in zip((contract, agreement, chosen), requests):   # keadaan sebelum perbaikan
            docs.write({'folder_id': self.inbox.id, 'follow_source': False, 'res_model': request._name, 'res_id': request.id})
        self.assertEqual(self._readers(contract), set(self.users))
        self.env['clickerp.sign.request']._close_open_results()
        self.assertEqual(contract.folder_id, self.hr_folder)
        self.assertEqual(self._readers(contract), {'role_hr', 'role_hr_manager'})
        self.assertNotIn('role_service', self._readers(agreement))
        self.assertEqual(self._readers(chosen), set(self.users), 'folder yang dipilih orang tidak diubah')
