from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_migration.models.migration import BOX, Migration, file_keys

from .common import MigrationCase


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestSteps(MigrationCase):

    def test_only_administrators(self):
        for call in (lambda api: api.page(), lambda api: api.connect('https://x.example.com', 'a', 'b', 'c'), lambda api: api.people(), lambda api: api.start(1, 1), lambda api: api.finish()):
            with self.assertRaises(AccessError):
                call(self.api(self.staff))

    def test_steps_open_one_by_one(self):
        states = lambda: [step['state'] for step in self.api().page()['steps']]  # noqa: E731
        self.assertEqual(states(), ['done', 'now', 'locked', 'locked', 'locked', 'locked'])
        with self.source():
            self.linked()
            self.assertEqual(states(), ['done', 'done', 'now', 'locked', 'locked', 'locked'])
            with self.assertRaisesRegex(UserError, 'Perusahaan'):
                self.api().people()
            with self.assertRaisesRegex(UserError, 'Perusahaan'):
                self.api().start(self.admin.id, self.admin.id)
            self.with_people()
            self.assertEqual(states(), ['done', 'done', 'done', 'done', 'now', 'locked'])

    def test_the_factory_password_comes_first(self):
        with self.source(), patch.object(Migration, '_factory_password', lambda this: True), self.assertRaisesRegex(UserError, 'Administrator'):
            self.linked()

    def test_the_key_is_sealed_and_never_shown(self):
        with self.source():
            mine = self.linked()
            self.assertNotIn('kunci-uji', mine.key_token)
            self.assertEqual(BOX.decrypt(mine.key_token, 'key', file_keys()), 'kunci-uji')
            self.assertNotIn(mine.key_token, str(self.api().page()))
            with self.assertRaises(AccessError):
                mine.with_user(self.admin).read(['key_token'])

    def test_a_used_database_is_refused(self):
        self.env['sale.order'].create({'partner_id': self.env['res.partner'].create({'name': 'X'}).id, 'company_id': self.company.id})
        with self.source(), self.assertRaisesRegex(UserError, 'pesanan penjualan'):
            self.linked()

    def test_a_new_database_opens_with_the_guide(self):
        from odoo.addons.clickerp_migration import _open_first
        action, root = self.env.ref('clickerp_migration.action_start'), self.env.ref('base.user_admin')
        root.action_id = False
        _open_first(self.env)
        self.assertFalse(root.action_id, 'database yang sudah berisi orang tidak diganggu')
        self.admin.action_id = action.id
        with self.source():
            self.linked()
        self.assertFalse(self.admin.action_id)

    def test_the_setup_guide_points_here(self):
        rows = lambda: {row['key']: row for section in self.env['clickerp.setup.guide'].with_user(self.admin).with_company(self.company).get_page()['sections'] for row in section['steps']}  # noqa: E731
        row = rows()['connections.migration']
        self.assertEqual((row['state'], row['target']['action']), ('open', 'clickerp_migration.action_start'))
        with self.source():
            self.work(self.ready())
        self.assertIn('menunggu disahkan', rows()['connections.migration']['detail'])

    def test_company_takes_only_what_was_chosen(self):
        with self.source():
            mine = self.linked()
            rows = {row['key']: row['after'] for row in self.api().company_compare()}
            self.assertEqual((rows['name'], rows['city']), ('PT Lama Jaya', 'Bandung'))
            self.assertNotIn('website', rows, 'yang kosong di sana tidak diusulkan')
            mine.company_id.phone = '+62 22-5550-1234'
            self.assertNotIn('phone', {row['key'] for row in self.api().company_compare()}, 'beda penulisan saja')
            self.api().company_apply(['city', 'state_id'])
        self.assertEqual((mine.company_id.name, mine.company_id.city, mine.company_id.state_id.name), ('PT Tujuan Migrasi', 'Bandung', 'Jawa Barat'))

    def test_people_keep_their_work_not_their_old_rights(self):
        with self.source():
            mine = self.linked()
            self.api().company_apply([])
            rows = {row['name']: row for row in self.api().people()['rows']}
            self.assertEqual(set(rows), {'Dimas', 'Sari'})
            sales = self.env.ref('clickerp_roles.role_sales')
            self.assertEqual((rows['Dimas']['take'], rows['Dimas']['roles']), (True, sales.ids))
            self.assertEqual((rows['Sari']['take'], rows['Sari']['roles']), (False, []))
            mails = self.env['mail.mail'].search_count([])
            self.api().people_confirm([{'id': 7, 'take': True, 'roles': sales.ids}, {'id': 8, 'take': False, 'roles': []}])
        dimas, sari = self.here(mine, 7, 'user'), self.here(mine, 8, 'user')
        self.assertTrue(dimas.active and dimas.has_group('clickerp_roles.role_sales'))
        self.assertFalse(dimas.has_group('base.group_system'))
        self.assertEqual((sari.name, sari.active, sari.partner_id.active), ('Sari', False, False))
        self.assertEqual(self.env['mail.mail'].search_count([]), mails, 'undangannya dikirim orang')

    def test_accounts_made_before_keep_what_was_decided(self):
        """Profil perusahaan sudah membuat akun dan perannya; layar memperlihatkan itu, bukan usulan baru."""
        stock, sales = self.env.ref('clickerp_roles.role_warehouse'), self.env.ref('clickerp_roles.role_sales')
        with self.source():
            mine = self.linked()
            self.api().company_apply([])
            login = next(row['login'] for row in self.api().people()['rows'] if row['name'] == 'Dimas')
            dimas = self.env['res.users'].create({'name': 'Dimas Baru', 'login': login, 'group_ids': [(4, stock.id)]})
            rows = self.api().people()['rows']
            self.assertEqual([(row['take'], row['roles'], row['made']) for row in rows if row['name'] == 'Dimas'], [(True, stock.ids, True)])
            self.api().people_confirm([{'id': row['id'], 'take': row['take'], 'roles': row['roles']} for row in rows])
            self.assertEqual((self.here(mine, 7, 'user'), dimas.name, dimas.has_group('clickerp_roles.role_sales')), (dimas, 'Dimas Baru', False))
            self.api().people_confirm([{'id': row['id'], 'take': row['take'], 'roles': sales.ids if row['name'] == 'Dimas' else []} for row in rows])
        self.assertTrue(dimas.has_group('clickerp_roles.role_sales'), 'yang diubah di layar berlaku')

    def test_an_active_person_needs_a_role(self):
        with self.source():
            self.linked()
            self.api().company_apply([])
            self.api().people()
            with self.assertRaisesRegex(UserError, 'Dimas'):
                self.api().people_confirm([{'id': 7, 'take': True, 'roles': []}, {'id': 8, 'take': False, 'roles': []}])
            with self.assertRaisesRegex(UserError, 'berubah'):
                self.api().people_confirm([{'id': 7, 'take': False, 'roles': []}])

    def test_outside_mail_waits_for_the_day(self):
        outsider = self.env['res.partner'].create({'name': 'Pelanggan', 'email': 'orang@luar.example.com'})
        with self.source():
            mine = self.ready()
        make = lambda **kw: self.env['mail.mail'].create({'subject': 'x', 'body_html': 'x', **kw})  # noqa: E731
        held = make(recipient_ids=[(6, 0, outsider.ids)]) | make(email_to='Orang <orang@luar.example.com>')
        free = make(recipient_ids=[(6, 0, self.staff.partner_id.ids)])
        self.assertEqual(self.env['clickerp.migration']._held_mails(held | free), held)
        held.send()
        self.assertEqual(set(held.mapped('state')), {'cancel'})
        mine.state = 'done'
        self.assertFalse(self.env['clickerp.migration']._held_mails(held | free))
