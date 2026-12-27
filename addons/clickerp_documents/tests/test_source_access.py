"""Salinan lampiran tidak boleh lebih terbuka daripada data asalnya."""
import base64

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged

from .test_documents import Common


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestSourceAccess(Common):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Doc = cls.env['clickerp.documents.document']
        cls.Folder = cls.env['clickerp.documents.folder']
        Central = cls.env['clickerp.documents.central']
        # ir.cron tidak terbaca pengguna biasa, res.partner terbaca
        cls.secret = cls.env['ir.cron'].sudo().search([], limit=1)
        cls.partner = cls.env['res.partner'].create({'name': 'Kontak Terbuka'})
        for model in ('ir.cron', 'res.partner'):
            Central.with_context(active_test=False).search([('res_model', '=', model)]).unlink()
            Central.create({'name': model, 'res_model': model, 'folder_id': cls.readonly.id, 'group_field': '__self__'})

    def _attach(self, record, user=None, name='rahasia.txt'):
        att = self.env['ir.attachment'].with_user(user or self.mgr).sudo().create({
            'name': name, 'raw': b'isi rahasia', 'res_model': record._name, 'res_id': record.id})
        return self.Doc.search([('source_attachment_id', '=', att.id)])

    def _sees(self, doc, user):
        self.env.flush_all()
        self.env.transaction.invalidate_access_cache()  # izin diubah di tengah transaksi yang sama
        found = bool(self.Doc.with_user(user).with_context(active_test=False).search_count([('id', '=', doc.id)]))
        self.assertEqual(found, doc.with_user(user).has_access('read'), 'pencarian dan pembacaan langsung harus sepakat')
        return found

    def test_01_copy_follows_the_source(self):
        doc = self._attach(self.secret)
        self.assertTrue(doc.follow_source)
        self.assertFalse(self._sees(doc, self.u1))
        self.assertTrue(self._sees(doc, self.mgr))
        self.assertTrue(self._sees(self._attach(self.partner), self.u1))

    def test_02_content_and_versions_are_closed_too(self):
        doc = self._attach(self.secret)
        with self.assertRaises(AccessError):
            doc.with_user(self.u1).read(['datas'])
        files = self.env['ir.attachment'].sudo().search([
            ('res_model', 'in', (self.Doc._name, 'clickerp.documents.version')), ('res_field', '!=', False),
            ('res_id', 'in', [doc.id, *doc.version_ids.ids])])
        mine = files.filtered(lambda a: (a.res_model, a.res_id) in {(doc._name, doc.id), *((v._name, v.id) for v in doc.version_ids)})
        self.assertGreaterEqual(len(mine), 2)
        for file in mine:
            self.assertFalse(file.with_user(self.u1).has_access('read'), file.res_model)

    def test_03_explicit_permission_still_opens(self):
        doc = self._attach(self.secret)
        self.env['clickerp.documents.permission'].create({'document_id': doc.id, 'partner_id': self.u1.partner_id.id})
        self.assertTrue(self._sees(doc, self.u1))
        self.assertFalse(self._sees(doc, self.u2))
        self.env['clickerp.documents.permission'].create({'folder_id': self.readonly.id, 'partner_id': self.u2.partner_id.id})
        self.assertTrue(self._sees(doc, self.u2))

    def test_04_uploader_keeps_nothing_extra(self):
        doc = self._attach(self.secret, self.u1)
        self.assertEqual(doc.owner_id, self.u1)
        self.assertFalse(self._sees(doc, self.u1), 'pernah mengunggah bukan alasan tetap bisa membaca')
        later = self._attach(self.secret, self.mgr, 'milik orang lain.txt')
        self.assertEqual(later.folder_id, doc.folder_id)
        self.assertFalse(self._sees(later, self.u1), 'pengunggah pertama tidak boleh memiliki sub-foldernya')

    def test_05_stays_closed_after_source_is_deleted(self):
        doc = self._attach(self.secret)
        doc.source_attachment_id.unlink()
        self.assertFalse(doc.active)
        self.assertFalse(self._sees(doc, self.u1))

    def test_06_stays_closed_when_moved_or_duplicated(self):
        doc = self._attach(self.secret)
        doc.with_user(self.mgr).folder_id = self.shared
        self.assertFalse(self._sees(doc, self.u1))
        twin = self.Doc.browse(doc.with_user(self.mgr).action_duplicate()['res_id'])
        self.assertFalse(self._sees(twin, self.u1))

    def test_07_prepared_folder_is_not_used(self):
        trap = self.Folder.with_user(self.u1).create({'name': self.secret.display_name, 'parent_id': self.readonly.id, 'auto_created': True})
        self.assertFalse(trap.auto_created)
        with self.assertRaises(AccessError):
            trap.with_user(self.u1).write({'auto_created': True})
        doc = self._attach(self.secret)
        self.assertNotEqual(doc.folder_id, trap)
        self.assertFalse(self._sees(doc, self.u1))

    def test_08_editors_cannot_unlock_it(self):
        doc = self._attach(self.secret)
        self.env['clickerp.documents.permission'].create({'document_id': doc.id, 'partner_id': self.u1.partner_id.id, 'role': 'edit'})
        for vals in ({'follow_source': False}, {'res_model': 'res.partner', 'res_id': self.partner.id}):
            with self.assertRaises(AccessError):
                doc.with_user(self.u1).write(vals)
        doc.with_user(self.u1).name = 'nama baru.txt'

    def test_09_folder_limited_to_groups(self):
        group = self.env['res.groups'].create({'name': 'Tim Uji'})
        self.u1.group_ids = [(4, group.id)]
        self.shared.group_ids = group
        sub = self.Folder.create({'name': 'Sub', 'parent_id': self.shared.id})
        self.assertEqual(sub.effective_group_ids, group)
        doc = self._doc(self.mgr, folder_id=sub.id)
        self.assertTrue(self._sees(doc, self.u1))
        self.assertTrue(doc.with_user(self.u1).can_edit)
        self.assertFalse(self._sees(doc, self.u2))
        self.assertFalse(sub.with_user(self.u2).has_access('read'))
        with self.assertRaises(AccessError):
            self._doc(self.u2, folder_id=sub.id)
        self.shared.group_ids = False
        self.assertTrue(self._sees(doc, self.u2))

    def test_10_shared_folder_cannot_be_taken_over(self):
        self.env['clickerp.documents.central'].search([('res_model', '=', 'ir.cron')]).folder_id = self.shared
        doc = self._attach(self.secret)
        mine = self.Folder.with_user(self.u1).create({'name': 'Milik saya'})
        for folder in (doc.folder_id, self.shared):
            self.assertTrue(folder.with_user(self.u1).has_access('write'))
            for vals in ({'owner_id': self.u1.id}, {'link_access': 'view'}, {'access_internal': 'edit'}, {'group_ids': False}, {'parent_id': mine.id}):
                with self.assertRaises(AccessError, msg=str(vals)):
                    folder.with_user(self.u1).write(vals)
        self.assertFalse(self._sees(doc, self.u1))
        doc.folder_id.with_user(self.u1).write({'name': 'Ganti nama saja'})

    def test_11_ordinary_folder_can_still_be_moved(self):
        plain = self.Folder.create({'name': 'Biasa', 'parent_id': self.shared.id})
        mine = self.Folder.with_user(self.u1).create({'name': 'Milik saya'})
        plain.with_user(self.u1).parent_id = mine
        self.assertEqual(plain.parent_id, mine)


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestSourceShareLink(HttpCase):

    def test_folder_link_leaves_copies_out(self):
        folder = self.env['clickerp.documents.folder'].create({'name': 'Dibagikan', 'link_access': 'view'})
        Doc = self.env['clickerp.documents.document']
        data = base64.b64encode(b'isi rahasia').decode()
        plain, copy = Doc.create([{'name': 'brosur.txt', 'folder_id': folder.id, 'datas': data},
                                  {'name': 'slip.txt', 'folder_id': folder.id, 'datas': data, 'follow_source': True}])
        url = '/documents/share/%s' % folder.access_token
        page = self.url_open(url).text
        self.assertIn('brosur.txt', page)
        self.assertNotIn('slip.txt', page)
        self.assertEqual(self.url_open('%s/%s' % (url, plain.id)).status_code, 200)
        self.assertEqual(self.url_open('%s/%s' % (url, copy.id)).status_code, 404)
        copy.link_access = 'view'
        self.assertEqual(self.url_open('/documents/share/%s' % copy.access_token).status_code, 200, 'berbagi satu berkas adalah keputusan sadar')

    def test_zip_of_a_closed_folder_does_not_tell_its_name(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Unduh Uji', 'login': 'unduh_uji', 'password': 'unduh_uji_123', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        closed, opened = self.env['clickerp.documents.folder'].create([
            {'name': 'Nama Karyawan', 'access_internal': 'none'}, {'name': 'Umum', 'access_internal': 'view'}])
        self.authenticate(user.login, 'unduh_uji_123')
        self.assertEqual(self.url_open('/documents/zip/%s' % opened.id).status_code, 200)
        answer = self.url_open('/documents/zip/%s' % closed.id)
        self.assertEqual(answer.status_code, 404)
        self.assertNotIn('Karyawan', str(answer.headers))
