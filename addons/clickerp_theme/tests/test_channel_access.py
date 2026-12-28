"""Channel: siapa yang boleh bergabung dipilih saat dibuat, ditulis di kepalanya, dan benar-benar dijaga (diuji sebagai pengguna lain)."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, HttpCase, new_test_user, tagged

from odoo.addons.mail.tools.discuss import Store


@tagged('post_install', '-at_install', 'clickerp_theme')
class TestChannelAccess(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        privilege = cls.env['res.groups.privilege'].create({'name': 'Peran Uji'})
        cls.group = cls.env['res.groups'].create({'name': 'Pimpinan Uji', 'privilege_id': privilege.id})
        cls.other_group = cls.env['res.groups'].create({'name': 'Gudang Uji', 'privilege_id': privilege.id})
        cls.boss, cls.peer, cls.staff = (new_test_user(cls.env, f'ch_{n}', groups='base.group_user', password=f'ch_{n}_pw', name=n) for n in ('boss', 'peer', 'staff'))
        (cls.boss | cls.peer).group_ids = [Command.link(cls.group.id)]
        cls.employees = cls.env.ref('base.group_user')

    def _create(self, route, **params):
        self.authenticate('ch_boss', 'ch_boss_pw')
        self.make_jsonrpc_request('/mail/store', {'fetch_params': [[route, params]]})
        return self.env['discuss.channel'].search([('name', '=', params['name'])])

    def _seen(self, channel, user):
        return channel in self.env['discuss.channel'].with_user(user).search([('id', '=', channel.id)])

    def _refused(self, channel, user):
        Channel = channel.with_user(user)
        self.assertFalse(self._seen(channel, user))
        with self.assertRaises(AccessError):
            Channel.read(['name'])
        with self.assertRaises(AccessError):
            Channel.channel_join()
        with self.assertRaises(AccessError):
            Channel.message_post(body='menyusup', message_type='comment')
        self.assertFalse(self.env['mail.message'].with_user(user).search([('model', '=', 'discuss.channel'), ('res_id', '=', channel.id)]))

    def _tag(self, channel):
        data = Store().add(channel, '_store_channel_fields').as_dict()
        return next(c for c in data['discuss.channel'] if c['id'] == channel.id).get('join_policy')

    def test_invited_only_is_really_closed(self):
        channel = self._create('/discuss/create_group', users_to=self.boss.ids, name='rahasia uji')
        channel.with_user(self.boss).message_post(body='Rencana rahasia', message_type='comment')
        self.assertEqual((channel.channel_type, channel.join_policy), ('group', 'invited'))
        self._refused(channel, self.staff)
        self._refused(channel, self.peer)
        channel.with_user(self.boss)._add_members(users=self.peer)
        self.assertTrue(self._seen(channel, self.peer))
        self._refused(channel, self.staff)
        self.assertFalse(self._tag(channel), 'percakapan yang tertutup tidak diberi tanda')

    def test_group_channel_opens_only_for_that_group(self):
        channel = self._create('/discuss/create_channel', name='pimpinan uji', group_id=self.group.id, is_readonly=False)
        self.assertEqual((channel.channel_type, channel.join_policy), ('channel', 'group'))
        self.assertTrue(self._seen(channel, self.peer))
        self._refused(channel, self.staff)
        self.assertEqual(self._tag(channel), 'group')

    def test_open_channel_is_marked(self):
        channel = self._create('/discuss/create_channel', name='umum uji', group_id=self.employees.id, is_readonly=False)
        self.assertTrue(self._seen(channel, self.staff))
        self.assertEqual(self._tag(channel), 'employees')
        channel.group_public_id = self.group
        self.assertEqual(self._tag(channel), 'group', 'tandanya mengikuti bila aksesnya dipersempit')
        everyone = self.env['res.groups'].create({'name': 'Ikut semua'})
        self.employees.implied_ids = [Command.link(everyone.id)]
        channel.group_public_id = everyone
        self.assertEqual(self._tag(channel), 'employees', 'grup yang dimiliki semua karyawan sama saja terbuka')

    def test_existing_channels_and_other_conversations(self):
        general = self.env.ref('mail.channel_all_employees')
        before = (general.channel_type, general.group_public_id)
        self.assertEqual(self._tag(general), 'employees')
        self.assertEqual((general.channel_type, general.group_public_id), before)
        chat = self.env['discuss.channel'].with_user(self.boss)._get_or_create_chat(self.staff.partner_id.ids)
        self.assertFalse(self._tag(chat))
        self.assertFalse(chat.join_policy)

    def test_form_asks_who_may_join(self):
        Channel = self.env['discuss.channel'].with_user(self.boss)
        view = 'mail.discuss_channel_view_form'
        with self.assertRaises(AssertionError), Form(Channel, view) as form:
            form.name = 'lupa memilih'
        with Form(Channel, view) as form:
            form.name = 'formulir tertutup'
            form.join_choice = 'invited'
        self.assertEqual((form.record.channel_type, form.record.sudo().self_member_id.channel_role), ('group', 'owner'))
        self._refused(form.record, self.staff)
        with Form(Channel, view) as form:
            form.name = 'formulir grup'
            form.join_choice = 'group'
            self.assertFalse(form.group_public_id, 'grup "semua karyawan" tidak ditawarkan sebagai pembatas')
            form.group_public_id = self.group
        self._refused(form.record, self.staff)
        with Form(Channel, view) as form:
            form.name = 'formulir umum'
            form.join_choice = 'employees'
        self.assertTrue(self._seen(form.record, self.staff))

    def test_wrong_choices_never_open_the_channel(self):
        Channel = self.env['discuss.channel'].with_user(self.boss)
        with self.assertRaisesRegex(UserError, 'Pilih grup'):
            Channel.create({'name': 'x', 'join_choice': 'group'})
        with self.assertRaisesRegex(UserError, 'Pilih grup'):
            Channel.create({'name': 'x', 'join_choice': 'group', 'group_public_id': self.employees.id})
        with self.assertRaisesRegex(UserError, 'admin'):
            Channel.create({'name': 'x', 'join_choice': 'invited', 'is_readonly': True})
        with self.assertRaisesRegex(UserError, 'tidak ada lagi'):
            Channel._create_channel('x', 999999999)

    def test_group_choices(self):
        names = {g['id']: g for g in self.env['discuss.channel'].with_user(self.boss).get_join_groups()}
        self.assertEqual((names[self.group.id]['name'], names[self.group.id]['count']), ('Peran Uji / Pimpinan Uji', 2))
        self.assertNotIn(self.other_group.id, names, 'hanya grup yang diikutinya')
        self.assertNotIn(self.employees.id, names)
        self.assertNotIn(self.group.id, [g['id'] for g in self.env['discuss.channel'].with_user(self.staff).get_join_groups()])
        portal = new_test_user(self.env, 'ch_portal', groups='base.group_portal')
        self.assertEqual(self.env['discuss.channel'].with_user(portal).get_join_groups(), [])
