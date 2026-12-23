from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase

A = 'clickerp.knowledge.article'


class Common(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        base = cls.env.ref('base.group_user').id
        mk = lambda n: Users.create({'name': n, 'login': n.lower().replace(' ', '_'), 'email': n.lower().replace(' ', '_') + '@example.com',
                                     'group_ids': [(6, 0, [base])]})
        cls.u1, cls.u2, cls.u3 = mk('Know Satu'), mk('Know Dua'), mk('Know Tiga')

    def _art(self, user=None, **kw):
        vals = {'name': 'Artikel', 'body': '<p>isi</p>'}
        vals.update(kw)
        return self.env[A].with_user(user or self.u1).create(vals)

    def _flush(self):
        self.env.flush_all()


@tagged('post_install', '-at_install', 'clickerp_knowledge')
class TestKnowledge(Common):

    def test_01_workspace_default_and_permissions(self):
        art = self._art()
        self.assertEqual(art.category, 'workspace')
        self._flush()
        self.assertIn(art, self.env[A].with_user(self.u2).search([]))
        art.with_user(self.u2).write({'name': 'Diubah u2'})
        art.internal_permission = 'read'
        art.invalidate_recordset()
        with self.assertRaises(AccessError):
            art.with_user(self.u2).write({'name': 'x'})
        self.assertEqual(art.with_user(self.u2).user_permission, 'read')

    def test_02_private_and_shared_categories(self):
        art = self._art(internal_permission='none')
        self.assertEqual(art.category, 'private')
        self._flush()
        self.assertNotIn(art, self.env[A].with_user(self.u2).search([]))
        self.env['clickerp.knowledge.member'].with_user(self.u1).create({'article_id': art.id, 'partner_id': self.u2.partner_id.id, 'permission': 'read'})
        self.assertEqual(art.category, 'shared')
        self._flush()
        self.assertIn(art, self.env[A].with_user(self.u2).search([]))
        with self.assertRaises(AccessError):
            art.with_user(self.u2).write({'name': 'x'})
        member = art.member_ids
        member.with_user(self.u1).permission = 'write'
        art.with_user(self.u2).write({'name': 'boleh'})
        # non-editor tidak boleh mengatur anggota
        with self.assertRaises(AccessError):
            self.env['clickerp.knowledge.member'].with_user(self.u3).create({'article_id': art.id, 'partner_id': self.u3.partner_id.id})

    def test_03_inheritance_and_override(self):
        parent = self._art(internal_permission='none', name='Induk')
        self.env['clickerp.knowledge.member'].create({'article_id': parent.id, 'partner_id': self.u2.partner_id.id, 'permission': 'read'})
        child = self._art(parent_id=parent.id, name='Anak')
        self.assertEqual(child.effective_internal, 'none')
        self.assertIn(self.u2, child.viewer_ids)
        self.assertNotIn(self.u2, child.editor_ids)
        # anak boleh memberi hak lebih tinggi
        self.env['clickerp.knowledge.member'].create({'article_id': child.id, 'partner_id': self.u2.partner_id.id, 'permission': 'write'})
        self.assertIn(self.u2, child.editor_ids)
        self.assertNotIn(self.u2, parent.editor_ids)

    def test_04_explicit_denial(self):
        art = self._art(name='Terbuka')
        self.env['clickerp.knowledge.member'].create({'article_id': art.id, 'partner_id': self.u3.partner_id.id, 'permission': 'none'})
        self._flush()
        self.assertNotIn(art, self.env[A].with_user(self.u3).search([]))
        self.assertIn(art, self.env[A].with_user(self.u2).search([]))
        child = self._art(parent_id=art.id, name='Anak Terbuka')
        self._flush()
        self.assertNotIn(child, self.env[A].with_user(self.u3).search([]))

    def test_05_child_creation_requires_edit_on_parent(self):
        parent = self._art(internal_permission='read')
        with self.assertRaises(AccessError):
            self._art(user=self.u2, parent_id=parent.id)

    def test_06_move_cycle_and_cascade_trash(self):
        a = self._art(name='A')
        b = self._art(name='B', parent_id=a.id)
        c = self._art(name='C', parent_id=b.id)
        with self.assertRaises(UserError):
            a.parent_id = c
        with self.assertRaises(UserError):
            a.parent_id = a
        a.action_trash()
        self.assertTrue(b.trashed and c.trashed)
        self.assertTrue(c.trash_date)
        a.action_restore()
        self.assertFalse(c.trashed)
        a.action_archive_article()
        self.assertFalse(c.active)
        a.action_unarchive_article()
        self.assertTrue(c.active)

    def test_07_purge_cron(self):
        art = self._art()
        art.action_trash()
        art.trash_date = fields.Datetime.subtract(fields.Datetime.now(), days=40)
        self.env[A]._cron_purge_trash()
        self.assertFalse(art.exists())
        fresh = self._art()
        fresh.action_trash()
        self.env[A]._cron_purge_trash()
        self.assertTrue(fresh.exists())

    def test_08_versions_and_restore(self):
        art = self._art(body='<p>satu</p>')
        art.body = '<p>dua</p>'
        self.assertEqual(art.version_count, 1)
        self.assertIn('satu', art.version_ids.body)
        art.body = '<p>tiga</p>'  # dalam jeda 5 menit: tidak membuat versi baru
        self.assertEqual(art.version_count, 1)
        art.action_save_version()
        self.assertEqual(art.version_count, 2)
        first = art.version_ids.sorted('id')[0]
        art.action_restore_version(first.id)
        self.assertIn('satu', art.body)

    def test_09_favorites_templates_children(self):
        art = self._art()
        art.with_user(self.u1).action_toggle_favorite()
        self.assertTrue(art.with_user(self.u1).is_favorite)
        self.assertFalse(art.with_user(self.u2).is_favorite)
        tpl = self.env.ref('clickerp_knowledge.template_meeting')
        res = tpl.with_user(self.u1).action_use_template()
        new = self.env[A].browse(res['res_id'])
        self.assertFalse(new.is_template)
        self.assertIn('Agenda', new.body)
        with self.assertRaises(UserError):
            art.action_use_template()
        saved = art.action_add_to_templates()
        self.assertTrue(self.env[A].browse(saved['res_id']).is_template)
        res = art.action_new_child()
        self.assertEqual(self.env[A].browse(res['res_id']).parent_id, art)

    def test_10_properties(self):
        parent = self._art(name='Induk Properti')
        parent.child_properties_definition = [{'name': 'status', 'string': 'Status', 'type': 'char'}]
        child = self._art(parent_id=parent.id)
        child.article_properties = {'status': 'Selesai'}
        self.assertEqual(child.article_properties['status'], 'Selesai')

    def test_11_search_and_views(self):
        art = self._art(name='Panduan Kopi', body='<p>seduh dengan v60</p>')
        self.assertIn(art, self.env[A].search([('body', 'ilike', 'v60')]))
        self.env[A].get_views([(False, v) for v in ('form', 'list', 'kanban', 'search')])
        self.env['clickerp.knowledge.version'].get_views([(False, 'list'), (False, 'form')])


@tagged('post_install', '-at_install', 'clickerp_knowledge')
class TestKnowledgeHttp(Common, HttpCase):

    def test_share_to_web(self):
        art = self._art(name='Publik', body='<p>halo dunia</p>')
        self.assertEqual(self.url_open('/knowledge/share/%s' % art.share_token).status_code, 404)
        art.share_to_web = True
        res = self.url_open('/knowledge/share/%s' % art.share_token)
        self.assertEqual(res.status_code, 200)
        self.assertIn('halo dunia', res.text)
        art.action_trash()
        self.assertEqual(self.url_open('/knowledge/share/%s' % art.share_token).status_code, 404)

    def test_portal_member_reads(self):
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Portal Know', 'login': 'portal_know', 'password': 'portal_know_pw', 'email': 'pk@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        art = self._art(name='Untuk Portal', body='<p>rahasia portal</p>', internal_permission='none')
        hidden = self._art(name='Tak Terlihat', body='<p>x</p>', internal_permission='none')
        self.env['clickerp.knowledge.member'].create({'article_id': art.id, 'partner_id': portal.partner_id.id, 'permission': 'read'})
        self.env.flush_all()
        self.authenticate('portal_know', 'portal_know_pw')
        self.assertIn('rahasia portal', self.url_open('/my/knowledge/%s' % art.id).text)
        self.assertEqual(self.url_open('/my/knowledge/%s' % hidden.id).status_code, 404)


def _panel_values(env, model, view, field):
    """Isi panel samping seperti yang diminta peramban: batas dan opsi dibaca dari tampilan pencarian."""
    arch = etree.fromstring(env[model].get_view(env.ref(view).id, 'search')['arch'])
    node = arch.xpath(f"//searchpanel/field[@name='{field}']")[0]
    return env[model].search_panel_select_range(
        field, limit=int(node.get('limit', 200)), hierarchize=True, enable_counters=True, expand=False,
        category_domain=[], filter_domain=[], search_domain=[])


@tagged('post_install', '-at_install', 'clickerp_knowledge')
class TestSearchPanel(Common):

    def test_parent_panel_lists_parents(self):
        parent = self._art(name='Induk Panel')
        self._art(name='Anak Panel', parent_id=parent.id)
        self._flush()
        res = _panel_values(self.env(user=self.u1), A, 'clickerp_knowledge.view_article_search', 'parent_id')
        self.assertNotIn('error_msg', res)
        self.assertIn(parent.id, [v['id'] for v in res['values']])
