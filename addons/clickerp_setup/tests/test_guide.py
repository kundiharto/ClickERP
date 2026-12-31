from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_setup import registry
from odoo.addons.clickerp_setup.registry import DONE, MISSING, OFF, REVIEW, step

GROUPS = ['base.group_system']


@tagged('post_install', '-at_install', 'clickerp_setup')
class TestSetupGuide(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(cls.env, 'siap_admin', 'base.group_user,base.group_system')
        cls.clerk = new_test_user(cls.env, 'siap_staf', 'base.group_user')

    def setUp(self):
        super().setUp()
        self.startPatcher(patch.dict(registry.STEPS, clear=True))

    def add(self, key, result, level='advice', groups=GROUPS, **kw):
        def check(env, company):
            if isinstance(result, Exception):
                raise result
            return result
        step(key, 'identity', key.title(), why='Akibatnya terasa.', who='Administrator', groups=groups, open='base.action_res_users', level=level, **kw)(check)

    def page(self, user=None):
        return self.env['clickerp.setup.guide'].with_user(user or self.admin).get_page()

    def states(self, user=None):
        return {row['key']: row['state'] for section in self.page(user)['sections'] for row in section['steps']}

    def test_states_follow_the_check_and_the_level(self):
        self.add('beres', DONE)
        self.add('wajib', MISSING, 'must')
        self.add('susul', (MISSING, 'Belum diisi.'))
        self.add('ragu', (REVIEW, 'Dua dari lima.'), 'must')
        self.add('tak-berlaku', OFF)
        page = self.page()
        self.assertEqual(self.states(), {'beres': 'done', 'wajib': 'blocking', 'susul': 'open', 'ragu': 'open'})
        self.assertEqual((page['total'], page['ready'], page['blocking'], page['open']), (4, 1, 1, 2))
        self.assertEqual(page['sections'][0]['steps'][0]['key'], 'wajib', 'yang menghalangi di atas')

    def test_a_broken_check_is_never_ready(self):
        self.add('rusak', ZeroDivisionError())
        with self.assertLogs('odoo.addons.clickerp_setup.models.guide', 'WARNING'):
            self.assertEqual(self.states(), {'rusak': 'open'})

    def test_steps_of_missing_modules_are_hidden(self):
        self.add('ada', DONE)
        self.add('modul-lain', MISSING, needs=['model.yang.tidak.ada'])
        self.assertEqual(set(self.states()), {'ada'})

    def test_each_person_sees_their_own_part(self):
        group = self.env['res.groups'].create({'name': 'Kepala Bagian Uji'})
        self.env['ir.model.data'].create({'module': 'clickerp_setup', 'name': 'uji_kepala', 'model': 'res.groups', 'res_id': group.id})
        self.add('milik-admin', DONE)
        self.add('milik-kepala', MISSING, groups=['clickerp_setup.uji_kepala'])
        with self.assertRaises(AccessError):
            self.page(self.clerk)
        self.clerk.group_ids += group
        self.assertEqual(self.states(self.clerk), {'milik-kepala': 'open'})
        self.assertEqual(set(self.states()), {'milik-admin', 'milik-kepala'})

    def test_skipping_needs_a_reason_and_can_be_undone(self):
        self.add('susul', MISSING)
        guide = self.env['clickerp.setup.guide'].with_user(self.admin)
        for reason in ('', '  ', 'ya'):
            with self.assertRaises(UserError):
                guide.skip('susul', reason)
        page = guide.skip('susul', 'Belum memakai kas kecil')
        row = page['sections'][0]['steps'][0]
        self.assertEqual((row['state'], page['ready']), ('skipped', 1))
        self.assertIn('Belum memakai kas kecil', row['detail'])
        self.assertIn(self.admin.name, row['detail'])
        guide.unskip('susul')
        self.assertEqual(self.states(), {'susul': 'open'})

    def test_what_blocks_cannot_be_skipped(self):
        self.add('wajib', MISSING, 'must')
        with self.assertRaises(UserError):
            self.env['clickerp.setup.guide'].with_user(self.admin).skip('wajib', 'Ingin cepat selesai')
        self.env['clickerp.setup.skip'].create({'company_id': self.env.company.id, 'key': 'wajib', 'reason': 'Ditulis langsung', 'user_id': self.admin.id})
        self.assertEqual(self.states(), {'wajib': 'blocking'})

    def test_others_cannot_skip(self):
        self.add('susul', MISSING)
        with self.assertRaises(AccessError):
            self.env['clickerp.setup.guide'].with_user(self.clerk).skip('susul', 'Bukan urusan saya')
        with self.assertRaises(AccessError):
            self.env['clickerp.setup.skip'].with_user(self.admin).create({'company_id': self.env.company.id, 'key': 'susul', 'reason': 'Lewat jalan lain'})

    def test_checks_never_write(self):
        partner = self.env.company.partner_id

        def check(env, company):
            company.partner_id.name = 'Berubah'
            raise ValueError
        step('nakal', 'identity', 'Nakal', why='Akibatnya terasa.', who='Administrator', groups=GROUPS, open='base.action_res_users')(check)
        before = partner.name
        with self.assertLogs('odoo.addons.clickerp_setup.models.guide', 'WARNING'):
            self.page()
        partner.invalidate_recordset()
        self.assertEqual(partner.name, before)

    def test_registration_mistakes_are_refused(self):
        kw = {'why': 'Akibatnya.', 'who': 'Siapa', 'groups': GROUPS, 'open': 'base.action_res_users'}
        for args, extra in ((('a', 'tidak-ada', 'A'), {}), (('a', 'identity', 'A'), {'level': 'gawat'}), (('a', 'identity', 'A'), {'groups': []}), (('a', 'identity', 'A'), {'why': 'tanpa titik'})):
            with self.assertRaises(ValueError):
                step(*args, **{**kw, **extra})(lambda env, company: DONE)
        self.add('kembar', DONE)
        with self.assertRaises(ValueError):
            self.add('kembar', DONE)


@tagged('post_install', '-at_install', 'clickerp_setup')
class TestRealSteps(TransactionCase):

    def test_every_step_can_run_and_opens_a_real_screen(self):
        guide = self.env['clickerp.setup.guide']
        service = self.env['clickerp.guide.service']
        steps = [item for item in registry.STEPS.values() if all(model in self.env for model in item.needs)]
        self.assertGreater(len(steps), 5)
        for item in steps:
            with self.subTest(step=item.key):
                self.assertIn(guide._check(item, self.env.company)[0], (DONE, MISSING, REVIEW, OFF))
                self.assertTrue(service._target_action(item.open))
                for group in item.groups:
                    self.assertTrue(self.env.ref(group, raise_if_not_found=False) or group.split('.')[0] not in self.env.registry._init_modules, group)

    def test_the_menu_is_only_for_those_who_have_a_step(self):
        menu = self.env.ref('clickerp_setup.menu_root').id
        admin, clerk = new_test_user(self.env, 'siap_menu1', 'base.group_user,base.group_system'), new_test_user(self.env, 'siap_menu2', 'base.group_user')
        self.assertNotIn(menu, self.env['ir.ui.menu'].with_user(admin)._load_menus_blacklist())
        self.assertIn(menu, self.env['ir.ui.menu'].with_user(clerk)._load_menus_blacklist())

    def test_an_admin_can_open_every_step(self):
        admin = new_test_user(self.env, 'siap_admin2', 'base.group_user,base.group_system')
        role = self.env.ref('clickerp_roles.role_admin', raise_if_not_found=False)
        if not role:
            self.skipTest('Paket peran tidak terpasang')
        admin.group_ids += role
        page = self.env['clickerp.setup.guide'].with_user(admin).get_page()
        self.assertEqual([row['key'] for section in page['sections'] for row in section['steps'] if not row['target']], [])
