"""Profil perusahaan: dibandingkan dulu, diterapkan dengan hak orangnya, tidak menggandakan, dan bisa dikembalikan."""
import json

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_setup.profile import codec
from odoo.addons.clickerp_setup.profile.parts import PARTS


@tagged('post_install', '-at_install', 'clickerp_setup')
class TestSetupProfile(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'PT Uji Profil', 'country_id': cls.env.ref('base.id').id})
        everything = 'clickerp_roles.role_admin' if cls.env.ref('clickerp_roles.role_admin', raise_if_not_found=False) else 'base.group_system'
        cls.admin = new_test_user(cls.env, 'profil_admin', f'base.group_user,{everything}', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.clerk = new_test_user(cls.env, 'profil_staf', 'base.group_user', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])

    def profile(self, user=None):
        return self.env['clickerp.setup.profile'].with_user(user or self.admin).with_company(self.company)

    def load(self, **parts):
        return self.profile().load(self.text(parts))

    @staticmethod
    def text(parts, **top):
        return json.dumps({'profil_clickerp': 1, 'nama': 'Uji', 'bagian': {key.replace('__', '.'): {'asal': 'uji', 'isi': value} for key, value in parts.items()}, **top})

    def part(self, page, key):
        return next(part for part in page['parts'] if part['key'] == key)

    def apply(self, key, page=None):
        return self.profile().apply(key, self.part(page or self.profile().page(), key)['mark'])

    # ------------------------------------------------------------------ satu data
    def test_nothing_changes_before_it_is_approved(self):
        page = self.load(identity__company={'name': 'PT Baru', 'city': 'Semarang'})
        part = self.part(page, 'identity.company')
        self.assertEqual((page['different'], page['ready'], part['can_apply'], part['origin']), (1, 1, True, 'uji'))
        self.assertEqual([(line['before'], line['after']) for line in part['changes'][0]['lines']], [('PT Uji Profil', 'PT Baru'), ('Kosong', 'Semarang')])
        self.assertEqual((self.company.name, self.company.city), ('PT Uji Profil', False))

    def test_apply_then_nothing_is_left_and_undo_restores(self):
        self.load(identity__company={'name': 'PT Baru', 'city': 'Semarang'})
        page = self.apply('identity.company')
        self.assertEqual((self.company.name, self.company.city, page['different']), ('PT Baru', 'Semarang', 0))
        run = self.part(page, 'identity.company')['run']
        self.assertTrue(run['can_undo'])
        page = self.profile().undo(run['id'])
        self.assertEqual((self.company.name, self.company.city or '', page['kept']), ('PT Uji Profil', '', []))
        self.assertIsNone(self.part(page, 'identity.company')['run'])
        with self.assertRaises(UserError):
            self.profile().undo(run['id'])

    def test_quotation_validity_reaches_the_next_quotation(self):
        if 'sale.order' not in self.env:
            self.skipTest('Penjualan tidak terpasang')
        self.load(sales__validity={'quotation_validity_days': 9})
        self.apply('sales.validity')
        order = self.env['sale.order'].with_company(self.company).create({'partner_id': self.env['res.partner'].create({'name': 'Pelanggan Uji'}).id, 'company_id': self.company.id})
        self.assertEqual((order.validity_date - fields.Date.context_today(order)).days, 9)

    def test_what_someone_changed_afterwards_is_kept(self):
        self.load(identity__company={'name': 'PT Baru', 'city': 'Semarang'})
        run = self.part(self.apply('identity.company'), 'identity.company')['run']
        self.company.city = 'Solo'
        page = self.profile().undo(run['id'])
        self.assertEqual((self.company.name, self.company.city), ('PT Uji Profil', 'Solo'))
        self.assertEqual(len(page['kept']), 1)

    def test_data_that_moved_since_the_comparison_is_not_overwritten(self):
        page = self.load(identity__company={'name': 'PT Baru'})
        self.company.name = 'PT Diganti Orang'
        with self.assertRaises(UserError):
            self.apply('identity.company', page)
        with self.assertRaises(UserError):
            self.profile().apply_all(page['mark'])
        self.assertEqual(self.company.name, 'PT Diganti Orang')

    # ------------------------------------------------------------------ daftar
    def test_rows_are_made_once_and_put_away_on_undo(self):
        term = {'name': 'Termin Profil Uji', 'line_ids': [{'value': 'percent', 'value_amount': 30.0, 'nb_days': 0}, {'value': 'percent', 'value_amount': 70.0, 'nb_days': 14}]}
        if 'account.payment.term' not in self.env:
            self.skipTest('Akuntansi tidak terpasang')
        find = lambda: self.env['account.payment.term'].with_context(active_test=False).search([('name', '=', 'Termin Profil Uji')])     # noqa: E731
        self.load(sales__terms=[term])
        page = self.apply('sales.terms')
        made = find()
        self.assertEqual((len(made), made.line_ids.mapped('value_amount'), made.company_id, page['different']), (1, [30.0, 70.0], self.company, 0))
        # baris yang berubah diperbarui di tempatnya
        term['line_ids'][1]['nb_days'] = 30
        lines = made.line_ids
        self.load(sales__terms=[term])
        page = self.apply('sales.terms')
        self.assertEqual((find(), made.line_ids, made.line_ids.mapped('nb_days')), (made, lines, [0, 30]))
        page = self.profile().undo(self.part(page, 'sales.terms')['run']['id'])
        self.assertEqual(made.line_ids.mapped('nb_days'), [0, 14])
        self.profile().undo(self.part(page, 'sales.terms')['run']['id'])
        self.assertFalse(made.active)
        # yang diarsipkan dibangunkan lagi, bukan dibuat dua kali
        self.load(sales__terms=[term])
        self.assertEqual(self.part(self.profile().page(), 'sales.terms')['changes'][0]['kind'], 'wake')
        self.apply('sales.terms')
        self.assertEqual((find(), made.active), (made, True))

    def test_users_get_a_role_but_no_invitation(self):
        if not self.env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False):
            self.skipTest('Peran tidak terpasang')
        mails = self.env['mail.mail'].search_count([])
        self.load(people__users=[{'login': 'baru@example.com', 'name': 'Orang Baru', 'email': 'baru@example.com', 'roles': ['Staf Gudang']}])
        page = self.apply('people.users')
        user = self.env['res.users'].search([('login', '=', 'baru@example.com')])
        self.assertTrue(user.has_group('clickerp_roles.role_warehouse'))
        self.assertEqual((user.company_id, self.env['mail.mail'].search_count([]) - mails, page['different']), (self.company, 0, 0))
        self.load(people__users=[{'login': 'baru@example.com', 'roles': ['Peran Karangan']}])
        self.assertIn('Peran Karangan', self.part(self.profile().page(), 'people.users')['problems'][0])

    def test_only_people_who_already_use_the_account_are_warned(self):
        fresh = new_test_user(self.env, 'belum@example.com', 'base.group_user', name='Belum Masuk', email='lama1@example.com', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        active = new_test_user(self.env, 'sudah@example.com', 'base.group_user', name='Sudah Masuk', email='lama2@example.com', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        self.env['res.users.log'].with_user(active).sudo().create({})
        self.load(people__users=[{'login': user.login, 'email': f'baru-{user.id}@example.com'} for user in (fresh, active)])
        self.apply('people.users')
        self.assertEqual(self.env['mail.mail'].search([('email_to', 'in', ('lama1@example.com', 'lama2@example.com'))]).mapped('email_to'), ['lama2@example.com'])

    def test_parts_wait_for_each_other_then_run_in_order(self):
        if 'hr.department' not in self.env:
            self.skipTest('Karyawan tidak terpasang')
        parts = {'staff.managers': [{'name': 'Uji Teknik', 'parent_id': '', 'manager_id': 'Kepala Uji'}], 'staff.employees': [{'name': 'Kepala Uji', 'department_id': 'Uji Teknik'}],
                 'staff.departments': [{'name': 'Uji Teknik', 'parent_id': ''}, {'name': 'Uji Lab', 'parent_id': 'Uji Teknik'}]}
        page = self.profile().load(self.text(parts))
        self.assertTrue(self.part(page, 'staff.managers')['waits'])
        self.assertFalse(self.part(page, 'staff.employees')['can_apply'])
        page = self.profile().apply_all(page['mark'])
        self.assertEqual((page['failed'], page['done'], page['different']), ([], 3, 0))
        department = self.env['hr.department'].search([('name', '=', 'Uji Teknik'), ('company_id', '=', self.company.id)])
        self.assertEqual((department.manager_id.name, department.child_ids.mapped('name')), ('Kepala Uji', ['Uji Lab']))

    def test_one_refused_part_does_not_undo_the_others(self):
        if 'account.payment.term' not in self.env:
            self.skipTest('Akuntansi tidak terpasang')
        page = self.load(identity__company={'city': 'Semarang'}, sales__terms=[{'name': 'Termin Salah Uji', 'line_ids': [{'value': 'percent', 'value_amount': 40.0}]}])
        page = self.profile().apply_all(page['mark'])
        self.assertEqual((page['done'], len(page['failed']), self.company.city), (1, 1, 'Semarang'))
        self.assertFalse(self.env['account.payment.term'].search([('name', '=', 'Termin Salah Uji')]))

    # ------------------------------------------------------------------ hak
    def test_only_those_who_may_write_can_apply(self):
        page = self.load(identity__company={'name': 'PT Baru'})
        for call in (lambda: self.profile(self.clerk).page(), lambda: self.profile(self.clerk).load('{}'), lambda: self.profile(self.clerk).export(), lambda: self.profile(self.clerk).remove(),
                     lambda: self.profile(self.clerk).apply('identity.company', self.part(page, 'identity.company')['mark'])):
            with self.assertRaises(AccessError):
                call()
        self.assertEqual(self.company.name, 'PT Uji Profil')

    def test_a_technical_admin_is_told_what_others_must_apply(self):
        if 'account.payment.term' not in self.env:
            self.skipTest('Akuntansi tidak terpasang')
        technical = new_test_user(self.env, 'profil_teknis', 'base.group_user,base.group_system', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        page = self.profile(technical).load(self.text({'sales.terms': [{'name': 'Termin Teknis Uji'}], 'identity.company': {'city': 'Semarang'}}))
        self.assertEqual((page['others'], self.part(page, 'sales.terms')['can_apply']), (['Termin pembayaran'], False))
        page = self.profile(technical).apply_all(page['mark'])
        self.assertEqual((page['done'], page['failed'], page['others'], self.company.city), (1, [], ['Termin pembayaran'], 'Semarang'))
        self.assertIn('left', self.profile(technical).export())

    def test_a_manager_sees_and_applies_only_their_own_part(self):
        if 'clickerp.quotation.layout' not in self.env:
            self.skipTest('Penawaran tidak terpasang')
        manager = new_test_user(self.env, 'profil_manajer', 'base.group_user,sales_team.group_sale_manager', company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        self.load(identity__company={'name': 'PT Baru'}, identity__quotation={'footer_name': 'PT Uji Profil'})
        page = self.profile(manager).page()
        self.assertEqual([part['key'] for part in page['parts']], ['identity.quotation'])
        page = self.profile(manager).apply('identity.quotation', page['parts'][0]['mark'])
        self.assertEqual(self.env['clickerp.quotation.layout'].search([('company_id', '=', self.company.id)]).footer_name, 'PT Uji Profil')
        with self.assertRaises(AccessError):
            self.profile(manager).apply('identity.company', '')
        self.assertEqual(self.env['clickerp.setup.run'].search([('company_id', '=', self.company.id)]).user_id, manager)

    # ------------------------------------------------------------------ berkasnya
    def test_secrets_are_refused_without_repeating_them(self):
        for parts in ({'identity.company': {'smtp_password': 'rahasia-sekali'}}, {'identity.company': {'street': 'sk-abcdefghijklmnopqrstuv'}}, {'people.users': [{'login': 'a', 'sandi': 'rahasia-sekali'}]}):
            with self.assertRaises(UserError) as caught:
                self.profile().load(self.text(parts))
            self.assertNotIn('rahasia-sekali', str(caught.exception))
            self.assertNotIn('sk-abc', str(caught.exception))
        self.assertFalse(self.env['clickerp.setup.profile'].search([('company_id', '=', self.company.id)]))

    def test_strange_files_are_refused(self):
        for text in ('bukan json', '[]', '{}', json.dumps({'profil_clickerp': 99, 'bagian': {}}), self.text({'bagian.karangan': {}}), self.text({'identity.company': []}), self.text({'people.users': {}})):
            with self.assertRaises(UserError):
                self.profile().load(text)

    def test_unknown_fields_and_wrong_values_are_explained(self):
        for values in ({'warna_kesukaan': 'biru'}, {'name': 5}, {'country_id': 'ZZ'}, {'logo': '%%%'}):
            part = self.part(self.load(identity__company=values), 'identity.company')
            self.assertEqual((len(part['problems']), part['can_apply']), (1, False), values)

    def test_valuation_is_closed_once_the_books_have_started(self):
        if 'stock.quant' not in self.env or 'account.move' not in self.env:
            self.skipTest('Persediaan atau akuntansi tidak terpasang')
        wanted = 'standard' if self.company.cost_method != 'standard' else 'average'
        self.assertTrue(self.part(self.load(finance__valuation={'cost_method': wanted}), 'finance.valuation')['can_apply'])
        account = self.env['account.account'].with_company(self.company).create({'name': 'Uji', 'code': 'UJP1', 'account_type': 'asset_current', 'company_ids': [(6, 0, self.company.ids)]})
        journal = self.env['account.journal'].with_company(self.company).create({'name': 'Uji', 'code': 'UJP', 'type': 'general', 'company_id': self.company.id})
        move = self.env['account.move'].with_company(self.company).create({'journal_id': journal.id, 'line_ids': [(0, 0, {'account_id': account.id, 'debit': 1}), (0, 0, {'account_id': account.id, 'credit': 1})]})
        move.action_post()
        self.assertFalse(self.part(self.profile().page(), 'finance.valuation')['can_apply'])

    # ------------------------------------------------------------------ seluruhnya
    def test_every_part_can_be_read_and_reads_the_same_twice(self):
        """Yang disimpan sekarang, bila dimuat lagi, tidak mengusulkan apa pun."""
        saved = json.loads(self.profile().export()['text'])
        installed = [key for key, part in PARTS.items() if part.model in self.env and key != 'staff.managers']
        self.assertFalse([key for key in saved['bagian'] if key not in installed])
        page = self.profile().load(json.dumps(saved))
        self.assertEqual([(part['key'], part['problems'], part['waits'], part['changes']) for part in page['parts'] if part['problems'] or part['waits'] or part['changes']], [])

    def test_saved_profile_never_offers_technical_or_secret_fields(self):
        for key, part in PARTS.items():
            if part.model not in self.env:
                continue
            for name, field in codec.shape(self.env[part.model], (*part.keys, *part.names) if part.names or part.keys else None, part.skip).items():
                self.assertFalse(field.type in ('char', 'text') and codec.SECRET_NAME.search(name), f'{key}.{name}')

    def test_example_fits_a_new_company(self):
        page = self.profile().load(self.profile().example()['text'])
        problems = {part['key']: part['problems'] for part in page['parts'] if part['problems']}
        problems.pop('identity.numbering', None)        # nomor dokumen perusahaan kedua dibuat saat dipakai
        problems.pop('sales.pricing', None)
        self.assertFalse({key: value for key, value in problems.items() if any('tidak dikenal' in text or 'bukan pilihan' in text or 'harus' in text for text in value)})
