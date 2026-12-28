"""Hasil tanda tangan dari data karyawan tersimpan sendiri sebagai dokumen karyawan, sejenis yang dipilih di templatnya."""
from odoo.addons.clickerp_sign.tests.test_sign import PNG, make_pdf
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSignEmployeeDocument(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {role: cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Dokumen %s' % role, 'login': 'dokumen_%s' % role, 'group_ids': [(6, 0, [cls.env.ref('clickerp_roles.%s' % role).id])]})
            for role in ('role_hr', 'role_hr_manager', 'role_sales_manager')}
        cls.kind = cls.env.ref('clickerp_hcm.doctype_warning')
        cls.role = cls.env.ref('clickerp_sign.role_employee')
        cls.template = cls.env['clickerp.sign.template'].create({'name': 'Naskah Karyawan', 'datas': make_pdf(1), 'hcm_document_type_id': cls.kind.id, 'item_ids': [
            (0, 0, {'name': 'TTD', 'type': 'signature', 'role_id': cls.role.id, 'page': 1, 'pos_x': 10, 'pos_y': 80, 'width': 30, 'height': 10})]})
        cls.partner = cls.env['res.partner'].create({'name': 'Karyawan Tanda Tangan', 'email': 'tanda@example.com'})
        cls.employee = cls.env['hr.employee'].create({'name': 'Karyawan Tanda Tangan', 'work_contact_id': cls.partner.id})

    def signed(self, record=None, user='role_hr', **vals):
        record = self.employee if record is None else record
        request = self.env['clickerp.sign.request'].with_user(self.users[user]).create({
            'name': 'Naskah.pdf', 'template_id': self.template.id, 'signer_ids': [(0, 0, {'role_id': self.role.id, 'partner_id': self.partner.id})],
            'res_model': record._name, 'res_id': record.id, **vals})
        request.action_send()
        signer = request.sudo().signer_ids
        signer.submit({str(item.id): PNG for item in signer._items()})
        self.env.flush_all()
        self.env.invalidate_all()
        return request.sudo()

    def documents(self):
        return self.env['hcm.document'].search([('employee_id', '=', self.employee.id)])

    def test_saved_once_with_the_kind_of_the_template(self):
        request = self.signed()
        document = self.documents()
        self.assertEqual((len(document), document.type_id, document.sign_request_id), (1, self.kind, request))
        self.assertEqual(document.file.content, request.signed_datas.content)
        self.assertEqual((document.file_name, document.date_issue), ('Naskah (ditandatangani).pdf', self.env['hcm.reminder']._today(self.employee.company_id)))
        request._store_employee_document(self.employee)
        self.assertEqual(self.documents(), document)

    def test_missing_expiry_is_asked_once(self):
        """Tanpa tanggal habis, pengingatnya tidak pernah jalan. Pengirimnya diminta mengisi satu isian itu."""
        self.signed()
        document = self.documents()
        self.assertEqual(document.activity_ids.user_id, self.users['role_hr'])
        document.with_user(self.users['role_hr']).date_expiry = '2030-01-01'
        self.assertFalse(document.activity_ids)

    def test_nothing_without_a_kind_or_an_employee(self):
        self.signed(self.partner)
        self.template.hcm_document_type_id = False
        self.signed()
        self.assertFalse(self.documents())

    def test_not_a_way_around_the_rights(self):
        """Pengirim yang tidak boleh mengunggah dokumen karyawan juga tidak bisa lewat tanda tangan."""
        request = self.signed(user='role_sales_manager')
        self.assertEqual(request.state, 'signed')
        self.assertFalse(self.documents())
        self.assertIn('tidak tersimpan', ' '.join(request.message_ids.mapped('body')))

    def test_medical_result_is_as_closed_as_an_upload(self):
        self.template.hcm_document_type_id = self.env.ref('clickerp_hcm.doctype_medical')
        staff, manager = self.users['role_hr'], self.users['role_hr_manager']
        policy = self.env['hcm.policy']._for(self.employee.company_id)
        policy.write({'medical_group_ids': [(5,)], 'medical_user_ids': [(6, 0, manager.ids)]})
        self.signed(user='role_hr_manager')
        document = self.documents()
        self.assertEqual(len(document), 1)
        self.assertFalse(self.env['hcm.document'].with_user(staff).search_count([('id', '=', document.id)]))
        self.assertTrue(self.env['hcm.document'].with_user(manager).search_count([('id', '=', document.id)]))
        self.assertFalse(self.env['clickerp.documents.document'].with_user(staff).search_count([('name', 'like', 'Naskah (')]), 'salinannya juga tertutup')
        self.assertFalse(self.employee.message_ids.attachment_ids, 'berkasnya tidak ikut di catatan karyawan')

    def test_medical_needs_the_medical_right(self):
        self.template.hcm_document_type_id = self.env.ref('clickerp_hcm.doctype_medical')
        self.env['hcm.policy']._for(self.employee.company_id).write({'medical_group_ids': [(5,)], 'medical_user_ids': [(6, 0, self.users['role_hr_manager'].ids)]})
        self.signed(user='role_hr')
        self.assertFalse(self.documents())

    def test_ordinary_result_still_reaches_the_employee_page(self):
        self.signed()
        self.assertTrue(self.employee.message_ids.attachment_ids)
