from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import ProfileCase


@tagged('post_install', '-at_install', 'clickerp_contact_profile')
class TestRelation(ProfileCase):

    def read_as(self, partner):
        return [(row.label_id.name, row.other_id) for row in partner.relation_ids]

    def test_read_from_both_sides(self):
        side = self.relate(self.alpha, self.contractor, self.beta)
        self.assertEqual((side.partner_id, side.label_id.name, side.other_id), (self.alpha, 'Kontraktor untuk', self.beta))
        self.assertEqual(self.read_as(self.alpha), [('Kontraktor untuk', self.beta)])
        self.assertEqual(self.read_as(self.beta), [('Pengguna akhir dari', self.alpha)])
        self.assertEqual(self.Relation.search_count([('id', '=', side.relation_id.id)]), 1)

    def test_symmetric_reads_the_same(self):
        side = self.relate(self.gamma, self.group, self.alpha)
        self.assertEqual((side.partner_id, side.other_id), (self.gamma, self.alpha))
        self.assertEqual(self.read_as(self.gamma), [('Satu grup usaha dengan', self.alpha)])
        self.assertEqual(self.read_as(self.alpha), [('Satu grup usaha dengan', self.gamma)])

    def test_sales_fills_it_on_the_contact_form(self):
        with Form(self.beta.with_user(self.sales)) as form:
            with form.relation_ids.new() as row:
                row.label_id = self.label(self.contractor, True)
                row.other_id = self.alpha
                row.note = 'Gedung rawat inap'
        self.assertEqual(self.read_as(self.beta), [('Pengguna akhir dari', self.alpha)])
        self.assertEqual(self.read_as(self.alpha), [('Kontraktor untuk', self.beta)])
        with Form(self.alpha.with_user(self.sales)) as form:       # diubah dari sisi satunya
            with form.relation_ids.edit(0) as row:
                self.assertEqual(row.note, 'Gedung rawat inap')
                row.note = 'Sudah selesai'
                row.date_to = date(2020, 1, 1)
        self.assertEqual((self.beta.relation_ids.note, self.beta.relation_ids.is_current), ('Sudah selesai', False))
        with Form(self.alpha.with_user(self.sales)) as form:
            form.relation_ids.remove(0)
        self.assertFalse(self.beta.relation_ids)

    def test_web_save_returns_the_new_row(self):
        spec = {'relation_ids': {'fields': {'label_id': {'fields': {'display_name': {}}}, 'other_id': {'fields': {'display_name': {}}}}}}
        self.assertFalse(self.alpha.with_user(self.sales).relation_ids)
        out = self.alpha.with_user(self.sales).web_save({'relation_ids': [Command.create({'label_id': self.label(self.contractor).id, 'other_id': self.beta.id})]}, spec)
        self.assertEqual([(row['label_id']['display_name'], row['other_id']['display_name']) for row in out[0]['relation_ids']], [('Kontraktor untuk', 'RSUD Beta Sehat')])
        new = self.env['res.partner'].with_user(self.sales).web_save({'name': 'PT Baru', 'is_company': True, 'relation_ids': [Command.create({'label_id': self.label(self.group).id, 'other_id': self.alpha.id})]}, spec)
        self.assertEqual(len(new[0]['relation_ids']), 1)
        self.assertEqual(len(self.alpha.relation_ids), 2)

    def test_changing_the_side_and_kind(self):
        side = self.relate(self.alpha, self.contractor, self.beta)
        side.write({'label_id': self.label(self.contractor, True).id})
        self.assertEqual(self.read_as(self.beta), [('Kontraktor untuk', self.alpha)])
        self.alpha.relation_ids.write({'label_id': self.label(self.group).id, 'other_id': self.gamma.id})
        self.assertFalse(self.beta.relation_ids)
        self.assertEqual(self.read_as(self.gamma), [('Satu grup usaha dengan', self.alpha)])

    def test_no_doubles_from_either_side(self):
        self.relate(self.alpha, self.contractor, self.beta)
        self.relate(self.alpha, self.group, self.gamma)
        for left, kind, right, reverse in ((self.alpha, self.contractor, self.beta, False), (self.beta, self.contractor, self.alpha, True),
                                           (self.alpha, self.group, self.gamma, False), (self.gamma, self.group, self.alpha, False)):
            with self.subTest(left=left.name, reverse=reverse), self.assertRaises(ValidationError), self.cr.savepoint():
                self.relate(left, kind, right, reverse, date_from=date(2026, 1, 1))
        self.relate(self.beta, self.contractor, self.gamma)      # kontak lain tetap boleh
        self.assertEqual(len(self.beta.relation_ids), 2)

    def test_ended_relation_can_start_again(self):
        self.relate(self.alpha, self.contractor, self.beta, date_from=date(2020, 1, 1), date_to=date(2021, 1, 1))
        self.relate(self.beta, self.contractor, self.alpha, True, date_from=date(2024, 1, 1))
        self.assertEqual(self.alpha.relation_ids.mapped('is_current'), [False, True])
        with self.assertRaises(ValidationError):
            self.relate(self.alpha, self.contractor, self.beta, date_from=date(2020, 6, 1), date_to=date(2020, 7, 1))

    def test_not_with_itself(self):
        with self.assertRaises(ValidationError):
            self.relate(self.alpha, self.group, self.alpha)

    def test_filter_in_the_contact_list(self):
        self.relate(self.alpha, self.contractor, self.beta)
        self.relate(self.gamma, self.contractor, self.beta, date_to=date(2020, 1, 1))
        Partner = self.env['res.partner'].with_user(self.sales)
        mine = [('id', 'in', (self.alpha | self.beta | self.gamma).ids)]
        self.assertEqual(Partner.search([*mine, ('relation_ids.is_current', '=', True)]), self.alpha | self.beta)

        def typed(text):
            return Partner.search([*mine, ('relation_ids', 'any', [('is_current', '=', True), '|', ('label_id', 'ilike', text), ('other_id', 'ilike', text)])])
        self.assertEqual(typed('kontraktor'), self.alpha)
        self.assertEqual(typed('pengguna akhir'), self.beta)
        self.assertEqual(typed('alfa'), self.beta)

    def test_rights(self):
        side = self.relate(self.alpha, self.contractor, self.beta, user=self.sales)
        self.assertEqual(self.read_as(self.alpha.with_user(self.keeper)), [('Kontraktor untuk', self.beta)])
        for action in (lambda: self.relate(self.alpha, self.group, self.gamma, user=self.keeper), lambda: side.with_user(self.keeper).write({'note': 'x'}), lambda: side.with_user(self.keeper).unlink()):
            with self.assertRaises(AccessError), self.cr.savepoint():
                action()
        with self.assertRaises(AccessError):
            self.env['clickerp.relation.type'].with_user(self.sales).create({'name': 'Pemasok untuk', 'reverse_name': 'Dipasok oleh'})
        kind = self.env['clickerp.relation.type'].with_user(self.manager).create({'name': 'Pemasok untuk', 'reverse_name': 'Dipasok oleh'})
        self.assertEqual(self.env['clickerp.relation.label'].with_user(self.sales).search([('type_id', '=', kind.id)]).mapped('name'), ['Pemasok untuk', 'Dipasok oleh'])

    def test_contact_of_another_company_stays_hidden(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Dua'})
        hidden = self.env['res.partner'].create({'name': 'PT Rahasia', 'is_company': True, 'company_id': other.id})
        self.relate(self.alpha, self.contractor, hidden)
        self.assertFalse(self.alpha.with_user(self.sales).relation_ids)
        with self.assertRaises(AccessError):
            self.relate(self.beta, self.contractor, hidden, user=self.sales)

    def test_portal_customer_never_sees_our_notes(self):
        portal = new_test_user(self.env, 'profil_portal', 'base.group_portal', email='portal@alfa.test')
        portal.partner_id.parent_id = self.alpha
        seen = self.env['res.partner'].with_user(portal).fields_get()
        self.assertFalse({'relation_ids', 'contact_role_ids', 'social_ids', 'social_html', 'market_party_ids'} & set(seen))
        with self.assertRaises(AccessError):
            self.Side.with_user(portal).search([])

    def test_kind_needs_both_names_and_keeps_its_direction(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['clickerp.relation.type'].create({'name': 'Rekanan'})
        self.relate(self.alpha, self.contractor, self.beta)
        with self.assertRaises(UserError):
            self.contractor.is_symmetric = True

    def test_only_information(self):
        self.alpha.user_id = self.sales
        self.relate(self.alpha, self.group, self.beta, user=self.sales)
        self.assertFalse(self.beta.user_id)
        self.assertEqual((self.alpha.commercial_partner_id, self.beta.commercial_partner_id), (self.alpha, self.beta))
        self.assertFalse(self.beta.is_protected)

    # ------------------------------------------------------------------ penggabungan kontak
    def twin_setup(self):
        twin = self.env['res.partner'].create({'name': 'PT Alfa Karya Baru', 'is_company': True, 'email': 'info@alfa.test'})
        self.relate(self.alpha, self.contractor, self.beta, date_from=date(2024, 1, 1), note='A')
        self.relate(twin, self.contractor, self.beta, date_from=date(2022, 1, 1), note='B')        # dobel sesudah digabung
        self.relate(self.gamma, self.group, self.alpha)
        self.relate(twin, self.group, self.gamma)                                                   # dobel dari arah sebaliknya
        self.relate(twin, self.group, self.alpha)                                                   # menjadi dirinya sendiri
        self.relate(self.gamma, self.contractor, twin)                                              # hanya milik kontak lama
        return twin

    def check_moved(self, twin):
        rows = {(row.label_id.name, row.other_id): row for row in self.alpha.relation_ids}
        self.assertEqual(len(rows), len(self.alpha.relation_ids))
        self.assertEqual(set(rows), {('Kontraktor untuk', self.beta), ('Satu grup usaha dengan', self.gamma), ('Pengguna akhir dari', self.gamma)})
        first = rows['Kontraktor untuk', self.beta]
        self.assertEqual((first.date_from, first.date_to, set(first.note.split('; '))), (date(2022, 1, 1), False, {'A', 'B'}))
        self.assertFalse(self.Relation.search_count(['|', ('partner_id', '=', twin.id), ('other_id', '=', twin.id)]))

    def test_safe_merge(self):
        twin = self.twin_setup()
        counts = self.env['partner.merge.log']._relation_counts(twin)
        self.assertEqual(counts['contact_relation'], 4)
        self.merge(self.alpha, twin)
        self.assertFalse(twin.active)
        self.check_moved(twin)

    def test_merging_two_old_contacts_at_once(self):
        twins = self.env['res.partner'].create([{'name': f'PT Alfa {n}', 'is_company': True, 'email': 'info@alfa.test'} for n in ('Dua', 'Tiga')])
        for twin in twins:
            self.relate(twin, self.contractor, self.beta)
        self.relate(twins[0], self.group, twins[1])
        self.env['base.partner.merge.automatic.wizard'].create({})._merge((self.alpha | twins).ids, self.alpha)
        self.env.invalidate_all()
        self.assertEqual(self.read_as(self.alpha), [('Kontraktor untuk', self.beta)])

    def test_core_merge(self):
        twin = self.twin_setup()
        self.env['base.partner.merge.automatic.wizard'].create({})._merge((self.alpha | twin).ids, self.alpha)
        self.env.invalidate_all()
        self.assertFalse(twin.exists())
        self.check_moved(twin)
