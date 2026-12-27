import base64
import io

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfReader, PdfWriter


def make_pdf(pages):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return base64.b64encode(buf.getvalue()).decode()


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        mk = lambda n, extra=(): Users.create({'name': n, 'login': n.lower().replace(' ', '_'),
                                               'email': n.lower().replace(' ', '_') + '@example.com',
                                               'group_ids': [(6, 0, [base, *extra])]})
        cls.u1 = mk('Dok Satu')
        cls.u2 = mk('Dok Dua')
        cls.mgr = mk('Dok Manajer', [cls.env.ref('clickerp_documents.group_documents_manager').id])
        Folder = cls.env['clickerp.documents.folder']
        cls.shared = Folder.create({'name': 'Bersama', 'access_internal': 'edit'})
        cls.readonly = Folder.create({'name': 'Hanya Baca', 'access_internal': 'view'})
        cls.hidden = Folder.create({'name': 'Tertutup', 'access_internal': 'none'})

    def _doc(self, user=None, **kw):
        vals = {'name': 'a.txt', 'folder_id': self.shared.id, 'datas': base64.b64encode(b'halo').decode()}
        vals.update(kw)
        return self.env['clickerp.documents.document'].with_user(user or self.u1).create(vals)


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestDocuments(Common):

    def test_01_access_inheritance(self):
        sub = self.env['clickerp.documents.folder'].create({'name': 'Sub', 'parent_id': self.readonly.id})
        self.assertEqual(sub.effective_internal, 'view')
        self.readonly.access_internal = 'edit'
        self.assertEqual(sub.effective_internal, 'edit')
        self.assertEqual(self.hidden.effective_internal, 'none')

    def test_02_visibility_and_write(self):
        Doc = self.env['clickerp.documents.document']
        d = self._doc(self.mgr)
        self.assertIn(d, Doc.with_user(self.u2).search([]))
        hidden_doc = self._doc(self.mgr, folder_id=self.hidden.id)
        self.assertNotIn(hidden_doc, Doc.with_user(self.u2).search([]))
        ro = self._doc(self.mgr, folder_id=self.readonly.id)
        self.assertIn(ro, Doc.with_user(self.u2).search([]))
        with self.assertRaises(AccessError):
            ro.with_user(self.u2).write({'name': 'x'})
        d.with_user(self.u2).write({'name': 'ubah.txt'})
        self.assertEqual(d.name, 'ubah.txt')

    def test_03_share_with_permission(self):
        hidden_doc = self._doc(self.mgr, folder_id=self.hidden.id)
        Doc = self.env['clickerp.documents.document']
        self.env['clickerp.documents.permission'].with_user(self.mgr).create({
            'document_id': hidden_doc.id, 'partner_id': self.u2.partner_id.id, 'role': 'view'})
        self.env.flush_all()
        self.assertIn(hidden_doc, Doc.with_user(self.u2).search([]))
        with self.assertRaises(AccessError):
            hidden_doc.with_user(self.u2).write({'name': 'x'})
        perm = hidden_doc.permission_ids
        perm.with_user(self.mgr).role = 'edit'
        hidden_doc.with_user(self.u2).write({'name': 'boleh'})
        # non-editor tidak boleh berbagi
        with self.assertRaises(AccessError):
            self.env['clickerp.documents.permission'].with_user(self.u1).create({
                'document_id': hidden_doc.id, 'partner_id': self.u1.partner_id.id, 'role': 'edit'})

    def test_04_folder_permission_cascades(self):
        sub = self.env['clickerp.documents.folder'].create({'name': 'Rahasia Sub', 'parent_id': self.hidden.id})
        doc = self._doc(self.mgr, folder_id=sub.id)
        self.env['clickerp.documents.permission'].create({
            'folder_id': self.hidden.id, 'partner_id': self.u2.partner_id.id, 'role': 'edit'})
        self.assertIn(self.u2, doc.editor_ids)
        self.assertIn(doc, self.env['clickerp.documents.document'].with_user(self.u2).search([]))

    def test_05_expired_permission_cron(self):
        perm = self.env['clickerp.documents.permission'].create({
            'folder_id': self.hidden.id, 'partner_id': self.u2.partner_id.id,
            'expire_date': fields.Date.subtract(fields.Date.today(), days=1)})
        self.env['clickerp.documents.permission']._cron_remove_expired()
        self.assertFalse(perm.exists())
        self.assertNotIn(self.u2, self.hidden.viewer_ids)

    def test_06_create_requires_editable_folder(self):
        with self.assertRaises(AccessError):
            self._doc(self.u1, folder_id=self.readonly.id)

    def test_07_versions_and_restore(self):
        d = self._doc()
        self.assertEqual(d.version_count, 1)
        d.datas = base64.b64encode(b'dua').decode()
        self.assertEqual(d.version_count, 2)
        first = d.version_ids.sorted('id')[0]
        d.action_restore_version(first.id)
        self.assertEqual(d.datas.content, b'halo')
        self.assertEqual(d.version_count, 3)

    def test_08_lock(self):
        d = self._doc(self.u1)
        d.with_user(self.u1).action_lock()
        with self.assertRaises(UserError):
            d.with_user(self.u2).write({'name': 'curi'})
        with self.assertRaises(UserError):
            d.with_user(self.u2).action_unlock()
        d.with_user(self.mgr).action_unlock()
        self.assertFalse(d.lock_user_id)

    def test_09_trash_restore_purge(self):
        d = self._doc()
        d.action_trash()
        self.assertFalse(d.active)
        self.assertTrue(d.trash_date)
        d.action_restore()
        self.assertTrue(d.active)
        d.action_trash()
        d.trash_date = fields.Datetime.subtract(fields.Datetime.now(), days=40)
        self.env['clickerp.documents.folder']._cron_purge_trash()
        self.assertFalse(d.exists())

    def test_10_folder_trash_cascade(self):
        sub = self.env['clickerp.documents.folder'].create({'name': 'Hapus Aku', 'parent_id': self.shared.id})
        d = self._doc(folder_id=sub.id)
        sub.action_trash()
        self.assertFalse(d.active)
        sub.action_restore()
        self.assertTrue(d.active)
        with self.assertRaises(UserError):
            self.shared.write({'parent_id': sub.id})

    def test_11_shortcut_url_and_duplicate(self):
        d = self._doc()
        d.action_create_shortcut()
        short = self.env['clickerp.documents.document'].search([('shortcut_target_id', '=', d.id)])
        self.assertEqual(short.type, 'shortcut')
        dup_action = d.action_duplicate()
        self.assertTrue(self.env['clickerp.documents.document'].browse(dup_action['res_id']).name.endswith('(salinan)'))
        link = self._doc(type='url', url='https://example.com', datas=False, name='')
        self.assertEqual(link.name, 'https://example.com')

    def test_12_request_flow(self):
        wiz = self.env['clickerp.documents.request.wizard'].create({
            'name': 'KTP', 'request_to_id': self.u2.id, 'folder_id': self.shared.id, 'message': 'tolong'})
        res = wiz.action_request()
        req = self.env['clickerp.documents.document'].browse(res['res_id'])
        self.assertEqual(req.type, 'request')
        self.assertEqual(len(req.activity_ids), 1)
        req.datas = base64.b64encode(b'ktp').decode()
        self.assertEqual(req.type, 'binary')
        self.assertFalse(req.activity_ids)

    def test_13_pdf_split_and_merge(self):
        d = self._doc(name='dok.pdf', datas=make_pdf(5))
        wiz = self.env['clickerp.documents.pdf.wizard'].create({
            'mode': 'split', 'document_ids': [(6, 0, d.ids)], 'ranges': '1-2; 3; 4-'})
        self.assertEqual(wiz.page_count, 5)
        res = wiz.action_apply()
        parts = self.env['clickerp.documents.document'].search(res['domain'])
        self.assertEqual(len(parts), 3)
        counts = sorted(len(PdfReader(io.BytesIO(p.datas.content)).pages) for p in parts)
        self.assertEqual(counts, [1, 2, 2])
        self.assertFalse(d.active)
        merge = self.env['clickerp.documents.pdf.wizard'].create({
            'mode': 'merge', 'document_ids': [(6, 0, parts.ids)], 'merged_name': 'Semua'})
        res = merge.action_apply()
        merged = self.env['clickerp.documents.document'].search(res['domain'])
        self.assertEqual(merged.name, 'Semua.pdf')
        self.assertEqual(len(PdfReader(io.BytesIO(merged.datas.content)).pages), 5)

    def test_14_pdf_errors(self):
        d = self._doc(name='x.pdf', datas=make_pdf(2))
        wiz = self.env['clickerp.documents.pdf.wizard'].create({
            'mode': 'split', 'document_ids': [(6, 0, d.ids)], 'ranges': '1-9'})
        with self.assertRaises(UserError):
            wiz.action_apply()
        txt = self._doc(name='t.txt')
        wiz2 = self.env['clickerp.documents.pdf.wizard'].create({
            'mode': 'split', 'document_ids': [(6, 0, txt.ids)], 'ranges': '1'})
        with self.assertRaises(UserError):
            wiz2.action_apply()

    def test_15_drive_is_private(self):
        root = self.env['clickerp.documents.folder']._get_drive_root(self.u1)
        self.assertEqual(root.section, 'drive')
        doc = self._doc(self.u1, folder_id=root.id)
        Doc = self.env['clickerp.documents.document']
        self.env.flush_all()
        self.assertIn(doc, Doc.with_user(self.u1).search([]))
        self.assertNotIn(doc, Doc.with_user(self.u2).search([]))
        with self.assertRaises(AccessError):
            self.env['clickerp.documents.folder'].with_user(self.u2).create({'name': 'Intip', 'parent_id': root.id})
        self.assertEqual(self.env['clickerp.documents.folder']._get_drive_root(self.u1), root)

    def test_16_alias_message_new(self):
        Doc = self.env['clickerp.documents.document']
        tag = self.env.ref('clickerp_documents.tag_final')
        doc = Doc.message_new({'subject': 'Faktur', 'attachments': [('f1.txt', b'satu'), ('f2.txt', b'dua')]},
                              {'folder_id': self.shared.id, 'tag_ids': [(6, 0, tag.ids)]})
        files = Doc.search([('folder_id', '=', self.shared.id), ('name', 'in', ['f1.txt', 'f2.txt'])])
        self.assertEqual(len(files), 2)
        self.assertTrue(all(tag in f.tag_ids for f in files))
        self.assertTrue(doc)
        noatt = Doc.message_new({'subject': 'Hanya Teks'}, {})
        self.assertEqual(noatt.name, 'Hanya Teks')
        self.assertEqual(noatt.folder_id, self.env.ref('clickerp_documents.folder_inbox'))

    def test_17_folder_alias_field(self):
        self.shared.alias_name = 'uji-dokumen'
        self.assertTrue(self.shared.alias_id)
        self.assertEqual(self.shared.alias_id.alias_model_id.model, 'clickerp.documents.document')

    def test_18_server_action_wizard(self):
        model = self.env['ir.model']._get('clickerp.documents.document')
        action = self.env['ir.actions.server'].create({
            'name': 'Tandai Final', 'model_id': model.id, 'state': 'code',
            'code': "records.write({'tag_ids': [(4, %d)]})" % self.env.ref('clickerp_documents.tag_final').id})
        self.shared.server_action_ids = [(4, action.id)]
        d = self._doc()
        wiz = self.env['clickerp.documents.action.wizard'].with_context(
            active_ids=d.ids, active_model=d._name).create({'action_id': action.id})
        wiz.action_run()
        self.assertIn(self.env.ref('clickerp_documents.tag_final'), d.tag_ids)
        other = self.env['ir.actions.server'].create({'name': 'Lain', 'model_id': model.id, 'state': 'code', 'code': 'pass'})
        wiz2 = self.env['clickerp.documents.action.wizard'].create({'document_ids': [(6, 0, d.ids)], 'action_id': other.id})
        with self.assertRaises(UserError):
            wiz2.action_run()

    def test_19_save_attachment_and_linked(self):
        partner = self.env['res.partner'].create({'name': 'Tertaut'})
        att = self.env['ir.attachment'].create({'name': 'kontrak.txt', 'raw': b'x', 'res_model': 'res.partner', 'res_id': partner.id})
        ids = self.env['clickerp.documents.document'].save_attachment_to_documents(att.ids, self.shared.id)
        doc = self.env['clickerp.documents.document'].browse(ids)
        self.assertEqual(doc.linked_name, 'Tertaut')
        self.assertEqual(doc.action_open_linked()['res_id'], partner.id)

    def test_20_favorites_tags_settings(self):
        d = self._doc()
        d.with_user(self.u1).action_toggle_favorite()
        self.assertTrue(d.with_user(self.u1).is_favorite)
        self.assertFalse(d.with_user(self.u2).is_favorite)
        with self.assertRaises(Exception):
            self.env['clickerp.documents.tag'].create({'name': 'Final'})
        wiz = self.env['clickerp.documents.settings'].create({'deletion_delay': 7})
        wiz.action_save()
        self.assertEqual(self.env['ir.config_parameter'].get_int('clickerp_documents.deletion_delay'), 7)


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestDocumentsExtra(Common):

    def test_21_centralization(self):
        Central = self.env['clickerp.documents.central']
        Central.create({'name': 'Kontak', 'res_model': 'res.partner', 'folder_id': self.shared.id, 'group_field': '__self__'})
        partner = self.env['res.partner'].create({'name': 'Pak Budi'})
        att = self.env['ir.attachment'].create({'name': 'ktp.txt', 'raw': b'isi', 'res_model': 'res.partner', 'res_id': partner.id})
        doc = self.env['clickerp.documents.document'].search([('source_attachment_id', '=', att.id)])
        self.assertEqual(len(doc), 1)
        self.assertEqual(doc.folder_id.name, 'Pak Budi')
        self.assertEqual(doc.folder_id.parent_id, self.shared)
        self.assertEqual(doc.datas.content, b'isi')
        self.assertEqual(doc.res_id, partner.id)
        # tidak ganda untuk lampiran yang sama; lampiran field binary tidak ikut
        att._centralize()
        self.assertEqual(self.env['clickerp.documents.document'].search_count([('source_attachment_id', '=', att.id)]), 1)
        att.unlink()
        self.assertFalse(doc.active)
        # lampiran dari kotak pesan: disimpan dulu tanpa pemilik, dipindahkan saat pesannya dikirim
        Doc = self.env['clickerp.documents.document']
        loose = self.env['ir.attachment'].create({'name': 'foto.txt', 'raw': b'foto', 'res_model': 'mail.compose.message', 'res_id': 0})
        self.assertFalse(Doc.search([('source_attachment_id', '=', loose.id)]))
        partner.message_post(body='Ini fotonya', attachment_ids=loose.ids)
        self.assertEqual(loose.res_id, partner.id)
        self.assertEqual(Doc.search([('source_attachment_id', '=', loose.id)]).folder_id.name, 'Pak Budi')
        loose.write({'res_id': partner.id, 'name': 'foto-2.txt'})
        self.assertEqual(Doc.search_count([('source_attachment_id', '=', loose.id)]), 1)

    def test_22_collect_what_was_there_before(self):
        partner = self.env['res.partner'].create({'name': 'Bu Sari'})
        old = self.env['ir.attachment'].create([{'name': f'lama-{n}.txt', 'raw': b'lama', 'res_model': 'res.partner', 'res_id': partner.id} for n in range(2)])
        rule = self.env['clickerp.documents.central'].create({'name': 'Kontak', 'res_model': 'res.partner', 'folder_id': self.shared.id, 'group_field': '__self__'})
        Doc = self.env['clickerp.documents.document']
        self.assertFalse(Doc.search([('source_attachment_id', 'in', old.ids)]))
        rule.action_collect_existing()
        self.assertEqual(Doc.search_count([('source_attachment_id', 'in', old.ids)]), 2)
        rule.action_collect_existing()
        self.assertEqual(Doc.search_count([('source_attachment_id', 'in', old.ids)]), 2, 'Klik kedua tidak menggandakan')

    def test_23_other_models_are_left_alone(self):
        partner = self.env['res.partner'].create({'name': 'Pak Budi'})
        # model lain tidak terpengaruh
        before = self.env['clickerp.documents.document'].search_count([])
        self.env['ir.attachment'].create({'name': 'x', 'raw': b'x', 'res_model': 'res.company', 'res_id': 1})
        self.assertEqual(self.env['clickerp.documents.document'].search_count([]), before)

    def test_22_group_by_related_field(self):
        rule = self.env['clickerp.documents.central'].create({
            'name': 'Mitra', 'res_model': 'res.partner', 'folder_id': self.shared.id, 'group_field': 'country_id'})
        country = self.env.ref('base.id')
        partner = self.env['res.partner'].create({'name': 'Dengan Negara', 'country_id': country.id})
        sub = rule._target_folder(partner)
        self.assertEqual(sub.name, country.name)
        self.assertEqual(rule._target_folder(self.env['res.partner'].create({'name': 'Tanpa'})), self.shared)

    def test_23_ai_sort(self):
        import json
        from unittest.mock import patch
        from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
        inbox = self.env.ref('clickerp_documents.folder_inbox')
        finance = self.env.ref('clickerp_documents.folder_finance')
        finance.access_internal = 'edit'
        tag = self.env.ref('clickerp_documents.tag_final')
        d1 = self._doc(folder_id=inbox.id, name='faktur-001.txt')
        d2 = self._doc(folder_id=inbox.id, name='misterius.txt')
        answer = {'items': [
            {'id': d1.id, 'folder_id': finance.id, 'tags': ['final', 'ngawur'], 'reason': 'faktur'},
            {'id': d2.id, 'folder_id': 99999, 'tags': [], 'reason': 'ragu'},
            {'id': 123456, 'folder_id': finance.id, 'tags': []}]}
        provider = ScriptedProvider([{'content': [{'type': 'text', 'text': '```json\n' + json.dumps(answer) + '\n```'}]}])
        with patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: provider):
            res = inbox.with_user(self.mgr).action_ai_sort()
        self.assertEqual(res['params']['type'], 'success')
        self.assertEqual(d1.folder_id, finance)
        self.assertIn(tag, d1.tag_ids)
        self.assertEqual(d2.folder_id, inbox)
        with patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: None):
            with self.assertRaises(UserError):
                inbox.action_ai_sort()
        empty = self.env['clickerp.documents.folder'].create({'name': 'Kosong', 'access_internal': 'edit'})
        with self.assertRaises(UserError):
            empty.action_ai_sort()

    def test_24_upload_wizard(self):
        att1 = self.env['ir.attachment'].create({'name': 'a.txt', 'raw': b'a'})
        att2 = self.env['ir.attachment'].create({'name': 'b.txt', 'raw': b'b'})
        tag = self.env.ref('clickerp_documents.tag_draft')
        wiz = self.env['clickerp.documents.upload.wizard'].create({
            'folder_id': self.shared.id, 'tag_ids': [(6, 0, tag.ids)], 'attachment_ids': [(6, 0, (att1 | att2).ids)]})
        res = wiz.action_upload()
        docs = self.env['clickerp.documents.document'].search(res['domain'])
        self.assertEqual(sorted(docs.mapped('name')), ['a.txt', 'b.txt'])
        self.assertTrue(all(tag in d.tag_ids for d in docs))
        empty = self.env['clickerp.documents.upload.wizard'].create({'folder_id': self.shared.id})
        with self.assertRaises(UserError):
            empty.action_upload()


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestDocumentsHttp(HttpCase):

    def test_portal_documents(self):
        portal_user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pelanggan Portal', 'login': 'pelanggan_portal', 'password': 'pelanggan_portal_pw',
            'email': 'pp@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        folder = self.env['clickerp.documents.folder'].create({'name': 'Untuk Pelanggan', 'access_internal': 'none'})
        doc = self.env['clickerp.documents.document'].create({
            'name': 'penawaran.txt', 'folder_id': folder.id, 'datas': base64.b64encode(b'rahasia').decode()})
        other = self.env['clickerp.documents.document'].create({
            'name': 'internal.txt', 'folder_id': folder.id, 'datas': base64.b64encode(b'x').decode()})
        self.env['clickerp.documents.permission'].create({
            'document_id': doc.id, 'partner_id': portal_user.partner_id.id, 'role': 'view'})
        self.env.flush_all()
        self.authenticate('pelanggan_portal', 'pelanggan_portal_pw')
        res = self.url_open('/my/documents')
        self.assertEqual(res.status_code, 200, res.text[res.text.find('<main'):res.text.find('<main')+1200] if '<main' in res.text else res.text[-1500:])
        self.assertIn('penawaran.txt', res.text)
        self.assertNotIn('internal.txt', res.text)
        res = self.url_open('/my/documents/%s/download' % doc.id)
        self.assertEqual(res.content, b'rahasia')
        res = self.url_open('/my/documents/%s/download' % other.id)
        self.assertEqual(res.status_code, 404)


    def test_share_link(self):
        folder = self.env['clickerp.documents.folder'].create({'name': 'Publik', 'access_internal': 'edit'})
        doc = self.env['clickerp.documents.document'].create({
            'name': 'info.txt', 'folder_id': folder.id, 'datas': base64.b64encode(b'isi publik').decode()})
        res = self.url_open('/documents/share/%s' % doc.access_token)
        self.assertEqual(res.status_code, 404)
        doc.link_access = 'view'
        res = self.url_open('/documents/share/%s' % doc.access_token)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, b'isi publik')
        self.assertTrue(doc.share_url)
        folder.link_access = 'view'
        res = self.url_open('/documents/share/%s' % folder.access_token)
        self.assertIn('info.txt', res.text)
        res = self.url_open('/documents/share/%s/%s' % (folder.access_token, doc.id))
        self.assertEqual(res.content, b'isi publik')
        # file tertutup tidak ikut
        hidden = self.env['clickerp.documents.document'].create({
            'name': 'rahasia.txt', 'folder_id': folder.id, 'access_internal': 'none', 'datas': base64.b64encode(b'x').decode()})
        res = self.url_open('/documents/share/%s/%s' % (folder.access_token, hidden.id))
        self.assertEqual(res.status_code, 404)


def _panel_values(env, model, view, field):
    """Isi panel samping seperti yang diminta peramban: batas dan opsi dibaca dari tampilan pencarian."""
    arch = etree.fromstring(env[model].get_view(env.ref(view).id, 'search')['arch'])
    node = arch.xpath(f"//searchpanel/field[@name='{field}']")[0]
    return env[model].search_panel_select_range(
        field, limit=int(node.get('limit', 200)), hierarchize=True, enable_counters=True, expand=False,
        category_domain=[], filter_domain=[], search_domain=[])


@tagged('post_install', '-at_install', 'clickerp_documents')
class TestSearchPanel(TransactionCase):

    def test_folder_panel_lists_folders(self):
        folder = self.env['clickerp.documents.folder'].create({'name': 'Legal Panel', 'access_internal': 'edit'})
        self.env['clickerp.documents.document'].create({'name': 'a.txt', 'folder_id': folder.id, 'datas': base64.b64encode(b'x').decode()})
        res = _panel_values(self.env, 'clickerp.documents.document', 'clickerp_documents.view_document_search', 'folder_id')
        self.assertNotIn('error_msg', res)
        self.assertIn(folder.id, [v['id'] for v in res['values']])
