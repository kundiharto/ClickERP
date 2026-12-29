from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import ProfileCase
from ..lib.social import BadLink, clean


@tagged('post_install', '-at_install', 'clickerp_contact_profile')
class TestProfile(ProfileCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Industry = cls.env['res.partner.industry']
        cls.health = Industry.create({'name': 'Kesehatan Uji'})
        cls.clinic = Industry.create({'name': 'Klinik Uji', 'parent_id': cls.health.id})
        cls.mining = Industry.create({'name': 'Tambang Uji'})

    # ------------------------------------------------------------------ industri
    def test_extra_industry_is_found_and_grouped(self):
        self.alpha.with_user(self.sales).write({'industry_id': self.mining.id, 'extra_industry_ids': [Command.set(self.clinic.ids)]})
        self.beta.industry_id = self.health
        self.env.flush_all()
        Partner = self.env['res.partner'].with_user(self.sales)
        mine = [('id', 'in', (self.alpha | self.beta | self.gamma).ids)]
        self.assertEqual(Partner.search([*mine, ('industry_all_ids', 'child_of', self.health.id)]), self.alpha | self.beta)
        self.assertEqual(Partner.search([*mine, ('industry_all_ids', 'child_of', 'Kesehatan Uji')]), self.alpha | self.beta)
        self.assertEqual(Partner.search([*mine, ('industry_all_ids', 'in', self.mining.ids)]), self.alpha)
        groups = dict(Partner._read_group(mine, ['industry_all_ids'], ['__count']))
        self.assertEqual((groups[self.mining], groups[self.clinic], groups[self.health]), (1, 1, 1))

    def test_main_industry_keeps_its_meaning(self):
        self.alpha.write({'industry_id': self.mining.id, 'extra_industry_ids': [Command.set(self.health.ids)]})
        self.assertEqual(self.env['res.partner'].search([('id', '=', self.alpha.id), ('industry_id', '=', self.health.id)]), self.env['res.partner'])
        product = self.env['product.product'].create({'name': 'Alat Uji', 'list_price': 100})
        order = self.env['sale.order'].create({'partner_id': self.alpha.id, 'order_line': [Command.create({'product_id': product.id})]})
        self.env.flush_all()
        rows = self.env['sale.report']._read_group([('partner_id', '=', self.alpha.id)], ['industry_id'], ['order_reference:count_distinct'])
        self.assertEqual([(industry, count) for industry, count in rows], [(self.mining, 1)], order.name)

    def test_people_follow_their_company(self):
        person = self.person('Ani', self.buyer)
        self.alpha.write({'industry_id': self.mining.id, 'extra_industry_ids': [Command.set(self.health.ids)]})
        self.assertEqual((person.industry_id, person.extra_industry_ids, person.industry_all_ids), (self.mining, self.health, self.mining | self.health))
        self.assertEqual(self.person('Budi', self.buyer).extra_industry_ids, self.health)
        self.alpha.extra_industry_ids = False
        self.assertFalse(person.extra_industry_ids)
        self.assertEqual(person.industry_all_ids, self.mining)

    def test_merge_keeps_industries_roles_and_links(self):
        self.alpha.write({'industry_id': self.mining.id, 'social_ids': [Command.create({'url': 'https://instagram.com/alfa'})]})
        twin = self.env['res.partner'].create({'name': 'PT Alfa Lama', 'is_company': True, 'industry_id': self.health.id, 'extra_industry_ids': [Command.set((self.clinic | self.mining).ids)], 'social_ids': [
            Command.create({'url': '@alfa', 'platform': 'instagram'}), Command.create({'url': 'https://www.tiktok.com/@alfa'})]})
        self.merge(self.alpha, twin)
        self.assertEqual((self.alpha.industry_id, self.alpha.extra_industry_ids), (self.mining, self.health | self.clinic))
        self.assertEqual(self.alpha.industry_all_ids, self.mining | self.health | self.clinic)
        self.assertEqual(sorted(self.alpha.social_ids.mapped('platform')), ['instagram', 'tiktok'])
        first, second = self.person('Ani', self.buyer), self.person('Ani Lama', self.finance | self.buyer, email='ani.lama@alfa.test')
        self.merge(first, second)
        self.assertEqual(first.contact_role_ids, self.buyer | self.finance)

    # ------------------------------------------------------------------ peran
    def test_roles_on_the_person_card(self):
        with Form(self.alpha.with_user(self.sales)) as form:
            with form.child_ids.new() as person:
                person.name = 'Dewi'
                person.contact_role_ids.add(self.buyer)
                person.contact_role_ids.add(self.decision)
        self.assertEqual(self.alpha.child_ids.contact_role_ids, self.buyer | self.decision)
        self.assertEqual(self.env['res.partner'].with_user(self.sales).search([('contact_role_ids', 'ilike', 'pembelian'), ('parent_id', '=', self.alpha.id)]).name, 'Dewi')
        with self.assertRaises(AccessError):
            self.env['clickerp.contact.role'].with_user(self.sales).create({'name': 'Legal'})
        self.env['clickerp.contact.role'].with_user(self.manager).create({'name': 'Legal'})

    # ------------------------------------------------------------------ media sosial
    def test_links_are_tidied(self):
        for given, wanted in (
            (('https://instagram.com/maju/?igsh=1',), ('instagram', 'https://www.instagram.com/maju')), (('@Maju.Jaya', 'instagram'), ('instagram', 'https://www.instagram.com/maju.jaya')),
            (('@maju', 'linkedin', True), ('linkedin', 'https://www.linkedin.com/company/maju')), (('@maju', 'linkedin'), ('linkedin', 'https://www.linkedin.com/in/maju')),
            (('m.facebook.com/profile.php?id=9&mibextid=z',), ('facebook', 'https://www.facebook.com/profile.php?id=9')), (('youtube.com/@maju',), ('youtube', 'https://www.youtube.com/@maju')),
            (('contoh.test/a?x=1',), ('other', 'https://contoh.test/a?x=1')), (('@maju', 'tiktok'), ('tiktok', 'https://www.tiktok.com/@maju'))):
            with self.subTest(given=given):
                self.assertEqual(clean(*given), wanted)
        for bad in ('javascript:alert(1)', 'JaVaScript:alert(1)', 'java\nscript:alert(1)', 'data:text/html,x', 'ftp://contoh.test', 'https://instagram.com@jahat.test/x', 'https://a.test/"onclick=x', '@maju', ''):
            with self.subTest(bad=bad), self.assertRaises(BadLink):
                clean(bad)

    def test_links_on_the_form(self):
        with Form(self.alpha.with_user(self.sales)) as form:
            with form.social_ids.new() as row:
                row.url = 'linkedin.com/company/alfa?trk=x'
                self.assertEqual((row.platform, row.url), ('linkedin', 'https://www.linkedin.com/company/alfa'))
            with form.social_ids.new() as row:       # dari @nama, medianya dipilih dulu
                row.platform = 'instagram'
                row.url = '@alfa'
        self.assertEqual(self.alpha.social_ids.sorted('platform').mapped('url'), ['https://www.instagram.com/alfa', 'https://www.linkedin.com/company/alfa'])
        html = str(self.alpha.social_html)
        self.assertIn('href="https://www.linkedin.com/company/alfa"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertFalse(self.beta.social_html)

    def test_company_page_without_a_tax_number(self):
        self.assertEqual(self.env['clickerp.partner.social'].create({'partner_id': self.alpha.id, 'url': '@alfa', 'platform': 'linkedin'}).url, 'https://www.linkedin.com/company/alfa')
        person = self.person('Ani', self.buyer)
        self.assertEqual(self.env['clickerp.partner.social'].create({'partner_id': person.id, 'url': '@ani', 'platform': 'linkedin'}).url, 'https://www.linkedin.com/in/ani')

    def test_dangerous_links_are_refused_everywhere(self):
        Social = self.env['clickerp.partner.social'].with_user(self.sales)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Social.create({'partner_id': self.alpha.id, 'url': 'javascript:alert(1)', 'platform': 'other'})
        row = Social.create({'partner_id': self.alpha.id, 'url': 'contoh.test'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            row.url = 'javascript:alert(1)'
        self.assertEqual(row.url, 'https://contoh.test')
        with self.assertRaises(AccessError):
            Social.with_user(self.keeper).create({'partner_id': self.alpha.id, 'url': 'contoh.test/b'})

    # ------------------------------------------------------------------ proyek pasar
    def test_market_parties_are_only_shown(self):
        project = self.env['clickerp.market.project'].with_user(self.sales).create({'name': 'Gedung Uji', 'end_user_id': self.beta.id, 'city': 'Cirebon', 'need': 'alat uji',
                                                                                     'party_ids': [Command.create({'partner_id': self.alpha.id, 'role': 'contractor'})]})
        self.assertEqual(self.alpha.with_user(self.sales).market_party_ids.project_id, project)
        self.assertFalse(self.alpha.relation_ids)
        self.assertNotIn('market_party_ids', self.env['res.partner'].with_user(self.keeper).fields_get())
