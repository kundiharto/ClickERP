import json

from odoo import Command
from odoo.exceptions import AccessError, RedirectWarning, UserError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_guide.lib.paths import find_paths
from odoo.addons.clickerp_guide.navigation import GuideAccessError, GuideValidationWarning, GuideWarning, guide_error, guide_note, guide_toast, settings_error

RULES = 'clickerp_guide.action_guide_rule'
TEXT = 'Panduannya belum ada. Atur di Pengaturan ▸ User & Perusahaan ▸ Panduan Pengguna.'


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestNavigation(TransactionCase):
    """Petunjuk yang bisa diklik: tujuannya sah, haknya sungguhan, dan pemanggil lama tidak terganggu."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(cls.env, 'arah_admin', groups='base.group_user,base.group_system', company_id=cls.env.company.id)
        cls.staff = new_test_user(cls.env, 'arah_staf', groups='base.group_user,base.group_partner_manager', company_id=cls.env.company.id)
        cls.partner = cls.env['res.partner'].create({'name': 'PT Uji Arah'})
        cls.service = cls.env['clickerp.guide.service']

    def error(self, user, **kw):
        return guide_error(self.env(user=user), TEXT, kw.pop('action', RULES), 'Buka Panduan Pengguna', kw.pop('context', None), **kw)

    # ------------------------------------------------------------------ yang berhak
    def test_allowed_user_gets_the_button_with_context(self):
        error = self.error(self.admin, context={'search_default_model': 'res.partner'})
        self.assertIsInstance(error, RedirectWarning)
        self.assertEqual(error.args, (TEXT, self.env.ref(RULES).id, 'Buka Panduan Pengguna', {'search_default_model': 'res.partner'}))
        self.env['ir.actions.actions'].with_user(self.admin)._for_xml_id(RULES)
        self.env['clickerp.guide.rule'].with_user(self.admin).check_access('write')

    def test_domain_and_record_travel_inside_the_action(self):
        rule = self.env['clickerp.guide.rule'].create({'code': 'uji_arah', 'model_id': self.env['ir.model']._get('res.partner').id, 'title': 'Uji'})
        action = self.error(self.admin, res_id=rule.id).args[1]
        self.assertEqual((action['res_id'], action['views'][0][1], action['type']), (rule.id, 'form', 'ir.actions.act_window'))
        self.assertEqual(self.error(self.admin, domain=[('model', '=', 'res.partner')]).args[1]['domain'], [('model', '=', 'res.partner')])

    # ------------------------------------------------------------------ yang tidak berhak
    def test_reader_gets_the_role_not_the_button(self):
        error = self.error(self.staff)
        self.assertNotIsInstance(error, RedirectWarning)
        self.assertEqual(type(error), UserError)
        self.assertIn('Panduannya belum ada.', str(error))
        self.assertNotIn('Atur di', str(error))
        self.assertIn('dikerjakan oleh', str(error))
        self.assertNotIn('base.group_system', str(error))

    def test_record_rules_count_not_only_groups(self):
        """Kontak pribadi yang tidak boleh dibaca tidak menjadi tombol, walau pengguna boleh membuka daftar kontak."""
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Arah'})
        hidden = self.env['res.partner'].create({'name': 'Tersembunyi', 'company_id': other.id})
        self.assertIsInstance(self.error(self.staff, action='base.action_partner_form', res_id=self.partner.id), GuideWarning)
        self.assertEqual(type(self.error(self.staff, action='base.action_partner_form', res_id=hidden.id)), UserError)

    def test_sudo_does_not_widen_the_right(self):
        error = guide_error(self.env(user=self.staff, su=True), TEXT, RULES, 'Buka')
        self.assertNotIsInstance(error, RedirectWarning)

    def test_portal_user_reads_only_the_message(self):
        portal = new_test_user(self.env, 'arah_portal', groups='base.group_portal')
        self.assertEqual(str(self.error(portal)), TEXT)

    # ------------------------------------------------------------------ pemanggil lama
    def test_existing_handlers_still_catch_it(self):
        for kind, wanted in ((UserError, GuideWarning), (ValidationError, GuideValidationWarning), (AccessError, GuideAccessError)):
            with self.subTest(kind=kind.__name__):
                error = self.error(self.admin, kind=kind)
                self.assertIsInstance(error, wanted)
                with self.assertRaises(kind):
                    raise error
                self.assertEqual(str(error), TEXT)
                self.assertEqual(error.args[0], TEXT)
                self.assertEqual(error.http_status, kind.http_status)

    def test_access_error_keeps_one_argument(self):
        error = self.error(self.admin, kind=AccessError)
        self.assertNotIsInstance(error, RedirectWarning)       # kode galat XML-RPC-nya tetap 4
        self.assertEqual(error.args, (TEXT,))
        self.assertEqual(error.context['clickerp_guide']['links'][0]['action'], self.env.ref(RULES).id)

    def test_import_reports_the_sentence(self):
        """Impor banyak baris mencatat kalimatnya, bukan isi teknis galatnya."""
        cls = type(self.env['res.partner'])

        def create(records, vals_list):
            raise guide_error(records.env, TEXT, RULES, 'Buka')
        self.patch(cls, 'create', create)
        result = self.env['res.partner'].with_user(self.admin).load(['name'], [['A']])
        self.assertFalse(result['ids'])
        self.assertIn(TEXT, result['messages'][0]['message'])
        self.assertNotIn('None)', result['messages'][0]['message'])

    # ------------------------------------------------------------------ keamanan
    def test_only_registered_screens_are_targets(self):
        for bad in ('https://jahat.example.com', '//jahat.example.com', '/web/login', 'javascript:alert(1)', '', None, 7, 'base.main_company', 'clickerp_guide.tidak_ada'):
            with self.subTest(target=bad), self.assertRaises(ValueError):
                self.service._target(bad)
        url = self.env['ir.actions.act_url'].create({'name': 'Luar', 'url': 'https://jahat.example.com'})
        self.env['ir.model.data'].create({'module': 'clickerp_guide', 'name': 'uji_luar', 'model': 'ir.actions.act_url', 'res_id': url.id})
        with self.assertRaises(ValueError):
            self.service._target('clickerp_guide.uji_luar')
        with self.assertLogs('odoo.addons.clickerp_guide.navigation', 'ERROR'):
            self.assertEqual(type(self.error(self.admin, action='clickerp_guide.uji_luar')), UserError)

    def test_missing_module_falls_back_quietly(self):
        with self.assertNoLogs('odoo.addons.clickerp_guide.navigation', 'ERROR'):
            self.assertEqual(str(self.error(self.admin, action='modul_lain.action_x')), TEXT)

    def test_dynamic_text_is_escaped(self):
        evil = '<img src=x onerror=alert(1)>'
        self.assertNotIn('<img', str(guide_note(self.env, evil, RULES, evil, self.admin)))
        toast = guide_toast(self.env(user=self.admin), '100% <b>x</b>', RULES, 'Buka')['params']
        self.assertEqual((toast['message'], toast['links'][0]['url']), ('100%% <b>x</b> %s', f'/odoo/action-{RULES}'))
        self.assertEqual(guide_toast(self.env(user=self.staff), '100%', RULES, 'Buka')['params'].get('links'), None)

    def test_note_links_only_for_a_receiver_who_may_open_it(self):
        self.assertIn(f'/odoo/action-{RULES}', guide_note(self.env, 'Isi', 'base.action_res_users', 'Buka', self.admin).replace('base.action_res_users', RULES))
        portal = new_test_user(self.env, 'arah_portal2', groups='base.group_portal')
        self.assertNotIn('<a', guide_note(self.env, 'Isi', 'base.action_res_users', 'Buka', portal))

    # ------------------------------------------------------------------ minta bantuan
    def help_token(self):
        return self.error(self.staff, record=self.partner).context['clickerp_guide']['help']

    def test_help_reaches_someone_who_can_fix_it(self):
        self.env.user.group_ids = [Command.link(self.env.ref('base.group_system').id)]
        token, service = self.help_token(), self.service.with_user(self.staff)
        said = service.request_help(token)
        activity = self.partner.activity_ids
        self.assertEqual(len(activity), 1)
        self.assertTrue(activity.user_id.has_group('base.group_system'))
        self.assertNotEqual(activity.user_id, self.staff)
        self.assertIn(activity.user_id.name, said)
        self.assertIn('Panduannya belum ada', activity.note)
        service.request_help(token)
        self.assertEqual(len(self.partner.activity_ids), 1, 'permintaan yang sama tidak digandakan')

    def test_help_cannot_be_forged_or_borrowed(self):
        token = self.help_token()
        payload = json.loads(token['payload'])
        payload[5] = 'Isi buatan sendiri'
        with self.assertRaises(AccessError):
            self.service.with_user(self.staff).request_help({'payload': json.dumps(payload), 'sign': token['sign']})
        with self.assertRaises(AccessError):
            self.service.with_user(self.admin).request_help(token)
        for bad in (None, {}, [], 'x', {'payload': 1, 'sign': 2}):
            with self.assertRaises(AccessError):
                self.service.with_user(self.staff).request_help(bad)
        self.assertFalse(self.partner.activity_ids)

    def test_no_help_button_without_a_readable_record(self):
        self.assertFalse(getattr(self.error(self.staff), 'context', None))
        self.assertFalse(getattr(self.error(self.staff, record=self.env['res.partner'].new({'name': 'Baru'})), 'context', None))

    # ------------------------------------------------------------------ jalur menu di teks
    def test_path_in_text_becomes_a_link_for_those_allowed(self):
        rules = self.env.ref(RULES)
        menu = self.env['ir.ui.menu'].search([('action', '=', f'ir.actions.act_window,{rules.id}')], limit=1)
        path = ' ▸ '.join([menu.parent_id.name, menu.name])
        text = f'Tulis di {path}, lalu simpan.'
        link, = self.service.with_user(self.admin).links_for(text)
        self.assertEqual((link['xmlid'], link['label'], link['who']), (RULES, f'Buka {menu.name}', ''))
        refused = self.service.with_user(self.staff).links_for(text)
        self.assertFalse([item for item in refused if item['xmlid']])

    def test_menu_under_a_closed_parent_is_not_offered(self):
        """Menu tanpa grup di bawah induk yang tertutup tidak tampil di layar, jadi tidak boleh menjadi tombol."""
        closed = self.env['ir.ui.menu'].create({'name': 'Induk Tertutup', 'group_ids': [Command.link(self.env.ref('base.group_system').id)]})
        action = self.env['ir.actions.act_window'].create({'name': 'Kontak Uji', 'res_model': 'res.partner'})
        self.env['ir.model.data'].create({'module': 'clickerp_guide', 'name': 'uji_kontak', 'model': 'ir.actions.act_window', 'res_id': action.id})
        self.env['ir.ui.menu'].create({'name': 'Kontak Uji', 'parent_id': closed.id, 'action': f'ir.actions.act_window,{action.id}'})
        found = lambda user: [link['xmlid'] for link in self.service.with_user(user).links_for('Lihat di Induk Tertutup ▸ Kontak Uji.')]     # noqa: E731
        self.assertEqual(found(self.admin), ['clickerp_guide.uji_kontak'])
        self.assertFalse(any(found(self.staff)))
        self.assertNotIsInstance(self.error(self.staff, action='clickerp_guide.uji_kontak', operation='read'), RedirectWarning)

    def test_unknown_or_ambiguous_path_gives_nothing(self):
        self.assertEqual(self.service.with_user(self.admin).links_for('Atur di Menu ▸ Submenu'), [])
        self.assertEqual(self.service.with_user(self.admin).links_for(None), [])
        entries = [(('A', 'Jurnal'), 'x.satu', '', '', 1), (('A', 'Jurnal'), 'x.dua', '', '', 2)]
        self.assertEqual(len(find_paths('Isi di A ▸ Jurnal.', entries)[0]), 2)

    def test_longest_path_wins_and_words_stay_whole(self):
        entries = [(('A', 'Faktur Pajak'), 'x.pendek', '', '', 1), (('A', 'Faktur Pajak yang Ditarik'), 'x.panjang', '', '', 2), (('A', 'Jurnal'), 'x.jurnal', '', '', 3)]
        self.assertEqual([spot[0][1] for spot in find_paths('Lihat A ▸ Faktur Pajak yang Ditarik.', entries)], ['x.panjang'])
        self.assertEqual(find_paths('Lihat A ▸ Jurnalis.', entries), [])
        self.assertEqual([spot[0][1] for spot in find_paths('Lihat A › Jurnal', entries)], ['x.jurnal'])

    def test_settings_error_points_at_the_section(self):
        error = settings_error(self.env(user=self.admin), 'Belum nyala.', 'general_settings', 'uji_bagian')
        self.assertEqual(error.args[3], {'module': 'general_settings', 'clickerp_setting': 'uji_bagian'})
        self.assertNotIsInstance(settings_error(self.env(user=self.staff), 'Belum nyala.', 'general_settings'), RedirectWarning)

    def test_guides_carry_links(self):
        rules = self.env.ref(RULES)
        menu = self.env['ir.ui.menu'].search([('action', '=', f'ir.actions.act_window,{rules.id}')], limit=1)
        self.env['clickerp.guide.rule'].search([('model', '=', 'res.partner')]).unlink()
        self.env['clickerp.guide.rule'].create({
            'code': 'uji_tautan', 'model_id': self.env['ir.model']._get('res.partner').id, 'title': 'Uji', 'domain': '[]', 'level': 'action',
            'steps': f'Buka {menu.parent_id.name} ▸ {menu.name}.'})
        get = lambda user: self.service.with_user(user).for_record('res.partner', self.partner.id)[0]['links']      # noqa: E731
        self.assertEqual([link['xmlid'] for link in get(self.admin)], [RULES])
        self.assertEqual(get(self.staff), [])
