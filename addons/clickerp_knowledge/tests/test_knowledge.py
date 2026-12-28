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
class TestNewArticleAccess(Common):

    def _from(self, template, **context):
        action = template.with_user(self.u1).with_context(**context).action_use_template()
        self._flush()
        return self.env[A].browse(action['res_id'])

    def _refused(self, art, user=None):
        with self.assertRaises(AccessError):
            art.with_user(user or self.u2).write({'body': '<p>diam-diam diganti</p>'})

    def test_sop_article_is_read_only_for_others(self):
        art = self._from(self.env.ref('clickerp_knowledge.template_sop'))
        self.assertEqual((art.effective_internal, art.owner_id), ('read', self.u1))
        self.assertIn(art, self.env[A].with_user(self.u2).search([]))
        self.assertEqual(art.with_user(self.u2).user_permission, 'read')
        self._refused(art)
        art.with_user(self.u1).write({'body': '<p>langkah baru</p>'})
        self.assertIn('langkah baru', art.body)
        art.with_user(self.u1).internal_permission = 'write'     # pemiliknya boleh membuka lagi
        self._flush()
        art.with_user(self.u2).write({'name': 'boleh'})

    def test_mark_on_the_template_decides_not_its_name(self):
        template = self._art(name='Cara Kerja Gudang', is_template=True)
        self.assertEqual(self._from(template).effective_internal, 'write')
        template.sop_template = True
        art = self._from(template)
        self.assertEqual(art.effective_internal, 'read')
        self.assertFalse(art.sop_template, 'penandanya milik templat, tidak ikut ke artikelnya')
        self.assertTrue(self.env[A].browse(art.with_user(self.u1).action_add_to_templates()['res_id']).is_template)
        sop = self.env.ref('clickerp_knowledge.template_sop')
        sop.sop_template = False
        self.assertEqual(self._from(sop).effective_internal, 'write')

    def test_sop_under_a_closed_article_stays_closed(self):
        closed = self._art(name='Ruang Tertutup', internal_permission='none')
        self._flush()
        art = self._from(self.env.ref('clickerp_knowledge.template_sop'), default_parent_id=closed.id)
        self.assertEqual((art.parent_id, art.effective_internal), (closed, 'none'))
        self.assertNotIn(art, self.env[A].with_user(self.u2).search([]))
        opened = self._art(name='Ruang Terbuka')
        self.assertEqual(self._from(self.env.ref('clickerp_knowledge.template_sop'), default_parent_id=opened.id).effective_internal, 'read')

    def test_company_default_for_new_top_level_articles(self):
        old = self._art(name='Sudah ada')
        self._flush()
        self.assertEqual(self.env.company.knowledge_access, 'write')
        self.env['res.config.settings'].create({'knowledge_access': 'read'}).execute()
        self.assertEqual(self.env.company.knowledge_access, 'read')
        old.invalidate_recordset()
        self.assertEqual(old.effective_internal, 'write', 'artikel yang sudah ada tidak berubah')
        art = self._art(name='Baru')
        self._flush()
        self._refused(art)
        self.assertEqual(self._from(self.env.ref('clickerp_knowledge.template_meeting')).effective_internal, 'read')
        self.assertEqual(self._art(name='Sengaja dibuka', internal_permission='write').effective_internal, 'write')
        self.env.company.knowledge_access = 'none'
        self.assertEqual(self._art(name='Catatan sendiri').category, 'private')

    def test_child_follows_its_parent_not_the_company_default(self):
        self.env.company.knowledge_access = 'read'
        closed = self._art(name='Induk', internal_permission='none')
        child = self._art(name='Anak', parent_id=closed.id)
        self.assertEqual(child.effective_internal, 'none')
        loose = self._art(name='Lepas')
        loose.parent_id = closed
        self.assertEqual(loose.effective_internal, 'none', 'artikel yang dipindahkan mengikuti induk barunya')
        loose.parent_id = False
        self.assertEqual(loose.effective_internal, 'read')

    def test_only_administrators_change_the_default(self):
        with self.assertRaises(AccessError):
            self.env['res.config.settings'].with_user(self.u1).create({'knowledge_access': 'none'})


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
