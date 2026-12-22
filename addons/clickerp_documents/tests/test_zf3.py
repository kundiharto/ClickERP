from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_documents', 'zf3')
class TestDropFiles(TransactionCase):
    """Berkas yang dijatuhkan ke layar Dokumen masuk ke formulir Unggah untuk diperiksa dulu (ZF-032)."""

    def test_views_accept_dropped_files(self):
        for view_type, js_class in (('kanban', 'clickerp_documents_kanban'), ('list', 'clickerp_documents_list')):
            arch = self.env['clickerp.documents.document'].get_view(self.env.ref('clickerp_documents.view_document_' + view_type).id, view_type)['arch']
            self.assertIn('js_class="%s"' % js_class, arch)

    def test_ordinary_user_uploads_dropped_files(self):
        user = self.env['res.users'].create({'name': 'Jatuh ZF', 'login': 'jatuh_zf3', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        folder = self.env['clickerp.documents.folder'].create({'name': 'Jatuhan ZF3', 'access_internal': 'edit'})
        env = self.env(user=user)
        atts = env['ir.attachment'].create([{'name': n, 'raw': n.encode(), 'res_model': 'clickerp.documents.upload.wizard', 'res_id': 0} for n in ('a.txt', 'b.txt')])
        Wizard = env['clickerp.documents.upload.wizard'].with_context(default_folder_id=folder.id, default_attachment_ids=[(6, 0, atts.ids)])
        with Form(Wizard) as f:
            self.assertEqual(f.folder_id, folder)
        docs = env['clickerp.documents.document'].browse(f.record.action_upload()['domain'][0][2])
        self.assertEqual(sorted(docs.mapped('name')), ['a.txt', 'b.txt'])
