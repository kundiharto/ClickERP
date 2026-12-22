from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import BinaryBytes


@tagged('post_install', '-at_install', 'clickerp_documents', 'zf2')
class TestUploadWizard(TransactionCase):
    """Unggah banyak berkas: folder diusulkan dari nama berkas dan berkas yang sudah ada ditandai (ZF-032)."""

    def test_sorts_and_warns(self):
        F = self.env['clickerp.documents.folder']
        inbox, legal = F.create({'name': 'Masuk ZF2', 'access_internal': 'edit'}), F.create({'name': 'Perizinan ZFY', 'access_internal': 'edit'})
        Att = self.env['ir.attachment']
        self.env['clickerp.documents.document'].create({'name': 'lama.txt', 'folder_id': inbox.id, 'datas': BinaryBytes(b'isi lama zf2', 'lama.txt')})
        atts = Att.create([{'name': 'izin perizinan zfy.txt', 'raw': b'baru zf2'}, {'name': 'salinan.txt', 'raw': b'isi lama zf2'}])
        wiz = self.env['clickerp.documents.upload.wizard'].create({'folder_id': inbox.id, 'attachment_ids': [(6, 0, atts.ids)]})
        self.assertIn('salinan.txt', wiz.duplicate_note)
        self.assertNotIn('izin perizinan', wiz.duplicate_note)
        docs = self.env['clickerp.documents.document'].browse(wiz.action_upload()['domain'][0][2])
        self.assertEqual({d.name: d.folder_id for d in docs}, {'izin perizinan zfy.txt': legal, 'salinan.txt': inbox})

    def test_sorting_can_be_switched_off(self):
        F = self.env['clickerp.documents.folder']
        inbox = F.create({'name': 'Masuk ZF3', 'access_internal': 'edit'})
        F.create({'name': 'Perizinan ZFY', 'access_internal': 'edit'})
        att = self.env['ir.attachment'].create({'name': 'izin perizinan zfy.txt', 'raw': b'x'})
        wiz = self.env['clickerp.documents.upload.wizard'].create({'folder_id': inbox.id, 'attachment_ids': [(6, 0, att.ids)], 'sort_by_name': False})
        self.assertEqual(self.env['clickerp.documents.document'].browse(wiz.action_upload()['domain'][0][2]).folder_id, inbox)
