import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

DOC = 'clickerp.documents.document'


def scripted(payload):
    from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider
    text = payload if isinstance(payload, str) else '```json\n' + json.dumps(payload) + '\n```'
    return ScriptedProvider([{'content': [{'type': 'text', 'text': text}]}])


def with_provider(provider):
    return patch('odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider', lambda s: provider)


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        mk = lambda n: Users.create({'name': n, 'login': n.lower().replace(' ', '_'),
                                     'email': n.lower().replace(' ', '_') + '@example.com',
                                     'group_ids': [(6, 0, [base])]})
        cls.u1 = mk('Sheet Satu')
        cls.u2 = mk('Sheet Dua')
        cls.folder = cls.env['clickerp.documents.folder'].create({'name': 'Folder Sheet', 'access_internal': 'edit'})
        cls.readonly_folder = cls.env['clickerp.documents.folder'].create({'name': 'Folder Baca', 'access_internal': 'view'})

    def _sheet(self, user=None, template='blank', **kw):
        Doc = self.env[DOC].with_user(user or self.u1)
        doc_id = Doc.sheet_create(kw.get('name', 'Lembar Uji'), kw.get('folder', self.folder.id), template)
        return Doc.browse(doc_id)

    def _sheet_names(self, doc):
        return [s['name'] for s in doc._sheet_data()['sheets']]


@tagged('post_install', '-at_install', 'clickerp_spreadsheet')
class TestSpreadsheet(Common):

    def test_01_create_load_save(self):
        doc = self._sheet()
        self.assertEqual(doc.type, 'spreadsheet')
        res = doc.sheet_load()
        self.assertTrue(res['can_edit'])
        self.assertEqual(res['revisions'], [])
        self.assertEqual(len(res['data']['sheets']), 1)
        data = res['data']
        data['sheets'][0]['cells'] = {'A1': 'halo'}
        out = doc.sheet_save(data, res['rev'])
        self.assertFalse(out['conflict'])
        self.assertEqual(doc._sheet_data()['sheets'][0]['cells']['A1'], 'halo')
        self.assertEqual(doc.version_count, 2)
        # bentrok bila revisi basi
        stale = doc.sheet_save(data, res['rev'])
        self.assertTrue(stale['conflict'])
        with self.assertRaises(UserError):
            doc.sheet_save({'bukan': 'sheet'}, doc.sheet_rev)

    def test_02_ordinary_documents_get_no_sheet_data(self):
        doc = self.env[DOC].create({'name': 'a.txt', 'folder_id': self.folder.id})
        self.assertFalse(doc.spreadsheet_binary_data)
        with self.assertRaises(UserError):
            doc.sheet_load()

    def test_03_access_and_lock(self):
        doc = self._sheet(self.u1)
        # u2 bisa edit (folder edit) tetapi tidak bila dikunci u1
        doc.with_user(self.u1).action_lock()
        loaded = doc.with_user(self.u2).sheet_load()
        self.assertFalse(loaded['can_edit'])
        self.assertEqual(loaded['locked_by'], self.u1.name)
        with self.assertRaises(UserError):
            doc.with_user(self.u2).sheet_save(loaded['data'], loaded['rev'])
        doc.with_user(self.u1).action_unlock()
        doc.with_user(self.u2).sheet_save(loaded['data'], loaded['rev'])
        # folder hanya-baca: pengguna lain boleh baca, tidak boleh simpan
        ro = self.env[DOC].sudo().create({'name': 'RO', 'type': 'spreadsheet', 'folder_id': self.readonly_folder.id,
                                          'owner_id': self.u1.id})
        loaded = ro.with_user(self.u2).sheet_load()
        self.assertFalse(loaded['can_edit'])
        with self.assertRaises(AccessError):
            ro.with_user(self.u2).sheet_save(loaded['data'], loaded['rev'])

    def test_04_insert_list(self):
        doc = self._sheet()
        doc.invalidate_recordset()
        data, list_id = doc._sheet_insert_list('res.partner', ['name', 'email', 'country_id'],
                                               [('is_company', '=', True)], 50, 'Mitra')
        data = doc._sheet_data()
        self.assertEqual(list_id, '1')
        lst = data['lists']['1']
        self.assertEqual(lst['model'], 'res.partner')
        self.assertEqual([c['name'] for c in lst['columns']], ['name', 'email', 'country_id'])
        self.assertEqual(data['listNextId'], 2)
        sheet = [s for s in data['sheets'] if s['name'] == 'Mitra'][0]
        self.assertEqual(sheet['cells']['A1'], '=ODOO.LIST("1",50)')
        # id berikutnya bertambah
        _d, second = doc._sheet_insert_list('res.partner', ['name'], [], 10, 'Mitra 2')
        self.assertEqual(second, '2')

    def test_05_insert_pivot(self):
        doc = self._sheet()
        doc._sheet_insert_pivot('res.partner', rows=['country_id'], cols=[], measures=[], name='Mitra per Negara')
        pivot = doc._sheet_data()['pivots']['1']
        self.assertEqual(pivot['type'], 'ODOO')
        self.assertEqual(pivot['rows'], [{'fieldName': 'country_id'}])
        self.assertEqual(pivot['measures'], [{'id': '__count', 'fieldName': '__count'}])
        doc._sheet_insert_pivot('res.partner', rows=['create_date:quarter'], measures=['id'], name='Per Kuartal')
        p2 = doc._sheet_data()['pivots']['2']
        self.assertEqual(p2['rows'], [{'fieldName': 'create_date', 'granularity': 'quarter'}])

    def test_06_insert_validation(self):
        doc = self._sheet()
        with self.assertRaises(UserError):
            doc._sheet_insert_list('model.tidak.ada', ['name'])
        with self.assertRaises(UserError):
            doc._sheet_insert_list('res.partner', ['field_ngawur'])
        with self.assertRaises(UserError):
            doc._sheet_insert_list('res.partner', [])
        with self.assertRaises(UserError):
            doc._sheet_insert_list('res.partner', ['image_1920'])
        with self.assertRaises(UserError):
            doc._sheet_insert_pivot('res.partner', rows=['tidak_ada'])
        # pengguna tanpa hak baca model tidak boleh menarik datanya
        with self.assertRaises(AccessError):
            doc.with_user(self.u1)._sheet_insert_list('ir.config_parameter', ['key'])

    def test_07_templates(self):
        keys = {t['key'] for t in self.env[DOC].sheet_templates()}
        self.assertTrue({'blank', 'rab', 'budget'} <= keys)
        for key in keys:
            doc = self._sheet(user=self.env.user, template=key, name='T-%s' % key)
            data = doc._sheet_data()
            self.assertTrue(data['sheets'], key)
            self.assertTrue(any(s.get('cells') for s in data['sheets']) or key == 'blank', key)
        rab = self._sheet(user=self.env.user, template='rab')
        cells = rab._sheet_data()['sheets'][0]['cells']
        self.assertIn('=SUM(F4:F13)', cells.values())
        with self.assertRaises(UserError):
            self.env[DOC].sheet_create('x', self.folder.id, 'tidak_ada')

    def test_08_ai_build(self):
        doc = self._sheet()
        spec = {'title': 'Anggaran Dapur', 'header_rows': [0], 'widths': [200, 100],
                'rows': [['Item', 'Biaya'], ['Kompor', 1500000], ['Total', '=SUM(B2:B2)']],
                'blocks': [{'type': 'list', 'model': 'res.partner', 'fields': ['name'], 'domain': [], 'limit': 20, 'title': 'Mitra AI'}]}
        with with_provider(scripted(spec)):
            doc.sheet_ai_build('buat anggaran dapur')
        names = self._sheet_names(doc)
        self.assertIn('Anggaran Dapur', names)
        self.assertIn('Mitra AI', names)
        sheet = [s for s in doc._sheet_data()['sheets'] if s['name'] == 'Anggaran Dapur'][0]
        self.assertEqual(sheet['cells']['B2'], '1500000')
        self.assertEqual(sheet['cells']['B3'], '=SUM(B2:B2)')

    def test_09_ai_rejects_bad_output(self):
        doc = self._sheet()
        for bad in ({'rows': []}, {'rows': [[{'a': 1}]]}, {'rows': [['x'] * 40]},
                    {'rows': [['=' + 'A' * 600]]}, {'rows': [[1]], 'blocks': [{'type': 'list', 'model': 'x.y', 'fields': ['a']}]}):
            with with_provider(scripted(bad)), self.assertRaises(UserError):
                doc.sheet_ai_build('x')
        with with_provider(scripted('maaf tidak bisa')), self.assertRaises(UserError):
            doc.sheet_ai_build('x')
        with with_provider(None), self.assertRaises(UserError):
            doc.sheet_ai_build('x')
        before = self._sheet_names(doc)
        self.assertEqual(len(before), 1)

    def test_10_ai_formula_and_explain(self):
        doc = self._sheet()
        with with_provider(scripted({'formula': '=SUM(A1:A10)', 'explanation': 'Menjumlahkan A1 sampai A10.'})):
            res = doc.sheet_ai_formula('jumlahkan kolom A')
        self.assertEqual(res['formula'], '=SUM(A1:A10)')
        with with_provider(scripted({'formula': 'bukan rumus', 'explanation': ''})), self.assertRaises(UserError):
            doc.sheet_ai_formula('x')
        with with_provider(scripted('Rumus ini menjumlahkan.')):
            self.assertIn('menjumlahkan', doc.sheet_ai_explain('=SUM(A1)'))

    def test_11_version_restore(self):
        doc = self._sheet()
        base = doc._sheet_data()
        base['sheets'][0]['cells'] = {'A1': 'satu'}
        doc.sheet_save(base, doc.sheet_rev)
        first = doc.version_ids.sorted('id')[-1]
        doc._sheet_insert_list('res.partner', ['name'], [], 5, 'Tambahan')
        self.assertIn('Tambahan', self._sheet_names(doc))
        doc.action_restore_version(first.id)
        self.assertNotIn('Tambahan', self._sheet_names(doc))
        self.assertEqual(doc._sheet_data()['sheets'][0]['cells']['A1'], 'satu')

    def test_12_wizards(self):
        doc = self._sheet()
        model = self.env['ir.model']._get('res.partner')
        fields_ = self.env['ir.model.fields'].search([('model_id', '=', model.id), ('name', 'in', ['name', 'email'])])
        wiz = self.env['clickerp.spreadsheet.insert.wizard'].create({
            'document_id': doc.id, 'kind': 'list', 'model_id': model.id, 'field_ids': [(6, 0, fields_.ids)],
            'domain': "[('is_company', '=', True)]", 'name': 'Perusahaan', 'limit': 30})
        res = wiz.action_insert()
        self.assertEqual(res['tag'], 'clickerp_spreadsheet_editor')
        self.assertEqual(doc._sheet_data()['lists']['1']['domain'], [['is_company', '=', True]])
        bad = self.env['clickerp.spreadsheet.insert.wizard'].create({
            'document_id': doc.id, 'kind': 'list', 'model_id': model.id, 'field_ids': [(6, 0, fields_.ids)], 'domain': 'bukan domain'})
        with self.assertRaises(UserError):
            bad.action_insert()
        new = self.env['clickerp.spreadsheet.new.wizard'].create({'name': 'Dari Wizard', 'folder_id': self.folder.id, 'template': 'rab'})
        self.assertTrue(new.description)
        res = new.action_create()
        created = self.env[DOC].browse(res['params']['doc_id'])
        self.assertEqual(created.name, 'Dari Wizard')
        ai = self.env['clickerp.spreadsheet.ai.wizard'].create({'document_id': doc.id, 'mode': 'formula', 'prompt': 'jumlahkan'})
        with with_provider(scripted({'formula': '=SUM(A:A)', 'explanation': 'ok'})):
            ai.action_run()
        self.assertIn('=SUM(A:A)', ai.result)

    def test_13_open_action_and_views(self):
        doc = self._sheet()
        act = doc.action_open_spreadsheet()
        self.assertEqual(act['tag'], 'clickerp_spreadsheet_editor')
        self.assertEqual(act['params']['doc_id'], doc.id)
        for model, views in (('clickerp.documents.document', ['form', 'search']),
                             ('clickerp.spreadsheet.insert.wizard', ['form']),
                             ('clickerp.spreadsheet.new.wizard', ['form']),
                             ('clickerp.spreadsheet.ai.wizard', ['form'])):
            self.env[model].get_views([(False, v) for v in views])


@tagged('post_install', '-at_install', 'clickerp_spreadsheet')
class TestCollaboration(Common):

    def setUp(self):
        super().setUp()
        self.sent = []
        patcher = patch('odoo.addons.bus.models.bus.BusBus._sendone',
                        lambda s, target, kind, message: self.sent.append((target, kind, message)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _collab_doc(self):
        doc = self._sheet()
        doc.action_toggle_collab()
        return doc

    def _rev(self, doc, nxt, server=None, commands=None, type_='REMOTE_REVISION'):
        return {'type': type_, 'serverRevisionId': server or doc._sheet_current_revision_id(), 'nextRevisionId': nxt,
                'clientId': 'c1', 'commands': commands or [{'type': 'X'}], 'version': 1}

    def test_20_toggle_and_join(self):
        doc = self._collab_doc()
        self.assertTrue(doc.collab_enabled)
        res = doc.sheet_load()
        self.assertTrue(res['collab'])
        self.assertTrue(res['channel'].startswith('clickerp_sheet:'))
        start = res['data']['revisionId']
        self.assertNotEqual(start, 'START_REVISION')
        self.assertEqual(doc._sheet_current_revision_id(), start)
        # mode tunggal tidak boleh dipakai saat kolaborasi aktif
        with self.assertRaises(UserError):
            doc.sheet_save(res['data'], res['rev'])

    def test_21_revisions_ordering_and_reject(self):
        doc = self._collab_doc()
        start = doc._sheet_current_revision_id()
        self.assertTrue(doc.sheet_message(self._rev(doc, 'r1')))
        self.assertEqual(doc._sheet_current_revision_id(), 'r1')
        # pesan dengan serverRevisionId basi ditolak dan tidak disiarkan
        sent_before = len(self.sent)
        self.assertFalse(doc.sheet_message(self._rev(doc, 'r2', server=start)))
        self.assertEqual(len(self.sent), sent_before)
        self.assertTrue(doc.sheet_message(self._rev(doc, 'r2', server='r1')))
        loaded = doc.sheet_load()
        self.assertEqual([m['nextRevisionId'] for m in loaded['revisions']], ['r1', 'r2'])
        self.assertTrue(all(kind == 'clickerp_spreadsheet' and msg['doc_id'] == doc.id for _t, kind, msg in self.sent))
        undo = {'type': 'REVISION_UNDONE', 'serverRevisionId': 'r2', 'nextRevisionId': 'r3', 'undoneRevisionId': 'r2', 'version': 1}
        self.assertTrue(doc.sheet_message(undo))
        self.assertEqual(doc._sheet_current_revision_id(), 'r3')

    def test_22_snapshot_resets_history(self):
        doc = self._collab_doc()
        doc.sheet_message(self._rev(doc, 'r1'))
        snapshot = {'type': 'SNAPSHOT', 'serverRevisionId': 'r1', 'nextRevisionId': 'snap1', 'version': 1,
                    'data': {'sheets': [{'id': 's', 'name': 'Setelah Snapshot', 'cells': {'A1': 'x'}}], 'revisionId': 'ignored'}}
        self.assertTrue(doc.sheet_message(snapshot))
        self.assertFalse(doc.revision_ids)
        data = doc._sheet_data()
        self.assertEqual(data['revisionId'], 'snap1')
        self.assertEqual(data['sheets'][0]['name'], 'Setelah Snapshot')
        self.assertEqual(self.sent[-1][2]['message']['type'], 'SNAPSHOT_CREATED')
        # snapshot basi ditolak
        self.assertFalse(doc.sheet_message(dict(snapshot, serverRevisionId='r1', nextRevisionId='snap2')))

    def test_23_positions_and_permissions(self):
        doc = self._collab_doc()
        ro = self.env[DOC].sudo().create({'name': 'RO', 'type': 'spreadsheet', 'folder_id': self.readonly_folder.id,
                                          'owner_id': self.u1.id, 'collab_enabled': True})
        joined = {'type': 'CLIENT_JOINED', 'version': 1, 'client': {'id': 'c9', 'name': 'X', 'position': {'sheetId': 's', 'col': 0, 'row': 0}}}
        # pembaca boleh mengirim posisi, tetapi tidak boleh menulis revisi
        self.assertTrue(ro.with_user(self.u2).sheet_message(joined))
        with self.assertRaises(AccessError):
            ro.with_user(self.u2).sheet_message(self._rev(ro, 'rx'))
        self.assertTrue(doc.with_user(self.u2).sheet_message(joined))
        with self.assertRaises(UserError):
            doc.sheet_message({'type': 'ANEH', 'version': 1})
        solo = self._sheet()
        with self.assertRaises(UserError):
            solo.sheet_message(joined)

    def test_24_server_changes_reset_collaboration(self):
        doc = self._collab_doc()
        doc.sheet_message(self._rev(doc, 'r1'))
        doc._sheet_insert_list('res.partner', ['name'], [], 5, 'Server')
        self.assertFalse(doc.revision_ids)
        self.assertNotIn(doc._sheet_data()['revisionId'], ('r1', 'START_REVISION'))
        self.assertEqual(self.sent[-1][2]['message']['type'], 'SNAPSHOT_CREATED')
        doc.action_toggle_collab()
        self.assertFalse(doc.collab_enabled)
        self.assertEqual(doc._sheet_data()['revisionId'], 'START_REVISION')


@tagged('post_install', '-at_install', 'clickerp_spreadsheet')
class TestBundle(HttpCase):

    def test_bundle_compiles_with_editor(self):
        nodes = self.env['ir.qweb']._get_asset_nodes('spreadsheet.o_spreadsheet', js=True, css=False)
        urls = [attrs.get('src') for _tag, attrs in nodes if attrs.get('src')]
        self.assertTrue(urls)
        content = ''.join(self.url_open(u).text for u in urls)
        self.assertIn('clickerp_spreadsheet_editor', content)
        self.assertIn('clickerp_spreadsheet.Editor', content)
