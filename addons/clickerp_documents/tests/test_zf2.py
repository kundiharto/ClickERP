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

    def test_upload_from_a_record_stays_on_that_record(self):
        """Diunggah dari halaman dokumen sebuah rekaman: berkasnya tertaut ke rekaman itu, bukan hanya masuk Kotak Masuk."""
        inbox = self.env['clickerp.documents.folder'].create({'name': 'Masuk ZF4', 'access_internal': 'edit'})
        partner = self.env['res.partner'].create({'name': 'Pemasok ZF4'})
        att = self.env['ir.attachment'].create({'name': 'lembar data.txt', 'raw': b'zf4'})
        wiz = self.env['clickerp.documents.upload.wizard'].with_context(default_res_model='res.partner', default_res_id=partner.id).create(
            {'folder_id': inbox.id, 'attachment_ids': [(6, 0, att.ids)]})
        action = wiz.with_context({}).action_upload()
        doc = self.env['clickerp.documents.document'].browse(action['domain'][0][2])
        self.assertEqual((doc.res_model, doc.res_id), ('res.partner', partner.id))
        self.assertEqual(action['context'], {'default_res_model': 'res.partner', 'default_res_id': partner.id})
