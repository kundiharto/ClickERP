"""Satu kalender: tenggat, rencana terbit, publikasi, dan masa berlaku harga, dibaca dari dokumennya."""
from datetime import date, timedelta

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import PublishCommon


@tagged('post_install', '-at_install', 'clickerp_publish')
class TestAgenda(PublishCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Agenda = cls.env['clickerp.publish.agenda']

    def of(self, record, user=None):
        name = {'pi.creative.request': 'request_id', 'pi.content': 'content_id', 'pi.publication': 'publication_id', 'pi.catalog': 'catalog_id'}[record._name]
        return self.Agenda.with_user(user or self.designer).search([(name, '=', record.id)])

    def planned(self, **vals):
        return self.content(self.make_product('Bahan Artikel'), title='Cara membaca alat', planned_date='2027-02-10', owner_id=self.writer.id, **vals)

    def scheduled(self, content):
        self.approve(content)
        content.with_user(self.writer).action_schedule()
        content.publication_ids.with_user(self.writer).planned_date = '2027-02-12'
        return content.publication_ids

    def test_four_sources(self):
        product = self.make_product()
        request = self.make_request(product, due_date='2027-02-01')
        content = self.planned()
        publication = self.scheduled(content)
        self.priced(product, days=30)
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Harga Februari', 'with_prices': True, 'product_ids': [(6, 0, product.ids)]})
        catalog.action_compile()
        rows = [self.of(record) for record in (request, content, publication, catalog)]
        self.assertEqual([row.kind for row in rows], ['request', 'content', 'publication', 'expiry'])
        self.assertEqual([row.date for row in rows[:3]], [date(2027, 2, 1), date(2027, 2, 10), date(2027, 2, 12)])
        self.assertEqual(rows[3].date, (self.now + timedelta(days=30)).date(), 'hari terakhir berlakunya, bukan sehari sesudahnya')
        self.assertEqual(rows[0].state_label, 'Brief Siap')
        for record, row in zip((request, content, publication, catalog), rows):
            action = row.action_open_source()
            self.assertEqual((action['res_model'], action['res_id']), (record._name, record.id))

    def test_follows_the_source(self):
        request = self.make_request(self.make_product(), due_date='2027-02-01')
        request.due_date = '2027-02-05'
        self.assertEqual(self.of(request).date, date(2027, 2, 5))
        request.with_user(self.designer).action_cancel()
        self.assertFalse(self.of(request))
        content = self.planned()
        content.planned_date = False
        self.assertFalse(self.of(content))
        plain = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Tanpa harga', 'product_ids': [(6, 0, self.make_product().ids)]})
        plain.action_compile()
        self.assertFalse(self.of(plain))

    def test_done_is_marked(self):
        request = self.make_request(self.make_product(), due_date='2027-02-01')
        self.assertFalse(self.of(request).done)
        internal(request.sudo()).write({'state': 'delivered'})
        row = self.of(request)
        row.invalidate_recordset()
        self.assertTrue(row.done)
        self.assertIn('✓', row.display_name)

    def test_reading_rights_follow_the_source(self):
        mine = self.ask('graphic_design', user=self.gudang)
        others = self.make_request(self.make_product(), due_date='2027-02-01')
        content = self.planned()
        visible = self.Agenda.with_user(self.gudang).search([])
        self.assertIn(self.of(mine), visible)
        self.assertEqual(visible.request_id, mine)
        self.assertFalse(visible.content_id or visible.publication_id or visible.catalog_id)
        for record in (others, content):
            with self.assertRaises(AccessError):
                self.of(record).with_user(self.gudang).read(['name'])

    def test_other_company_stays_out(self):
        other = self.env['res.company'].create({'name': 'PT Lain Kalender'})
        request = self.env['pi.creative.request'].with_company(other).create({'title': 'Rahasia sebelah', 'type': 'graphic', 'due_date': '2027-02-01', 'company_id': other.id})
        self.assertFalse(self.of(request))
        there = new_test_user(self.env, 'pb_sebelah', 'base.group_user,clickerp_pi_core.group_pi_creative', company_id=other.id, company_ids=[(6, 0, other.ids)])
        self.assertTrue(self.of(request, there))
        self.assertEqual(self.Agenda.with_user(there).search([]).company_id, other)

    def test_mine_filter_and_read_only(self):
        request = self.make_request(self.make_product(), due_date='2027-02-01')
        content = self.planned()
        mine = ['|', ('user_id', '=', self.designer.id), ('requester_id', '=', self.designer.id)]
        self.assertEqual(self.Agenda.with_user(self.designer).search(mine) & (self.of(request) | self.of(content)), self.of(request))
        arch = self.Agenda.with_user(self.gudang).get_view(view_type='search')['arch']
        self.assertIn('Milik Saya', arch)
        with self.assertRaises(AccessError):
            self.of(request).write({'name': 'x'})
        menus = self.env['ir.ui.menu'].with_user(self.gudang)._visible_menu_ids()
        self.assertIn(self.env.ref('clickerp_publish.menu_agenda').id, menus)
        self.assertTrue(self.env.ref('clickerp_pi_content.action_pi_content_calendar').exists())
