from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

FORM = """<form>
    <header>
        <button name="action_archive" type="object" string="Kunci" groups="clickerp_guide.group_uji_pengelola"/>
        <button name="action_unarchive" type="object" string="Ubah Data"/>
        <button name="open_commercial_entity" type="object" string="Nanti Saja" invisible="not is_company"/>
    </header>
    <sheet><field name="name"/><field name="is_company"/>
        <notebook><page string="Rahasia" groups="clickerp_guide.group_uji_pengelola"><field name="comment"/></page></notebook>
    </sheet>
</form>"""


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestGuideAccess(TransactionCase):
    """Panduan mengikuti hak pembacanya: tidak pernah menyuruh mengerjakan yang tidak bisa dikerjakan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.privilege = cls.env['res.groups.privilege'].create({'name': 'Uji'})
        cls.manager_group = cls.env['res.groups'].create({'name': 'Pengelola Uji', 'privilege_id': cls.privilege.id})
        cls.env['ir.model.data'].create({'module': 'clickerp_guide', 'name': 'group_uji_pengelola', 'model': 'res.groups', 'res_id': cls.manager_group.id})
        cls.env['ir.ui.view'].create({'name': 'uji', 'model': 'res.partner', 'type': 'form', 'priority': 0, 'arch': FORM})
        cls.env['clickerp.guide.rule'].search([('model', '=', 'res.partner')]).unlink()
        cls.model = cls.env['ir.model']._get('res.partner')
        cls.reader = new_test_user(cls.env, 'panduan_pembaca', groups='base.group_user')
        cls.editor = new_test_user(cls.env, 'panduan_pengubah', groups='base.group_user,base.group_partner_manager')
        cls.manager = new_test_user(cls.env, 'panduan_pengelola', groups='base.group_user,base.group_partner_manager')
        cls.manager.group_ids += cls.manager_group
        cls.partner = cls.env['res.partner'].create({'name': 'PT Uji Panduan'})

    def _rule(self, **kw):
        vals = {'code': 'uji_hak', 'model_id': self.model.id, 'title': 'Masih draf — kunci sekarang', 'body': 'Belum berlaku.', 'domain': '[]',
                'steps': 'Periksa isinya.\nKlik “Kunci”.', 'highlight_buttons': 'action_archive', 'highlight_fields': 'name', 'field_hints': 'name|Isi nama'}
        vals.update(kw)
        return self.env['clickerp.guide.rule'].create(vals)

    def _guide(self, user):
        return self.env['clickerp.guide.service'].with_user(user).for_record('res.partner', self.partner.id)[0]

    def test_allowed_user_gets_the_full_guide(self):
        self._rule()
        guide = self._guide(self.manager)
        self.assertEqual((guide['level'], guide['steps'], guide['buttons'], guide['waiting']),
                         ('action', ['Periksa isinya.', 'Klik “Kunci”.'], ['action_archive'], ''))

    def test_reader_gets_the_state_and_who_acts_not_orders(self):
        self._rule()
        guide = self._guide(self.reader)
        self.assertEqual((guide['level'], guide['title'], guide['body'], guide['steps']), ('info', 'Masih draf', 'Belum berlaku.', []))
        self.assertEqual((guide['buttons'], guide['fields'], guide['hints']), ([], [], {}))
        self.assertIn('Pengelola Uji', guide['waiting'])
        self.assertTrue(guide['reader'])

    def test_editor_keeps_own_steps_and_sees_who_does_the_rest(self):
        self._rule()
        guide = self._guide(self.editor)
        self.assertEqual(guide['steps'], ['Periksa isinya.', 'Klik “Kunci” (oleh Pengelola Uji).'])
        self.assertEqual((guide['level'], guide['buttons']), ('info', []))

    def test_reader_texts_replace_orders(self):
        self._rule(reader_title='Belum dikunci', reader_body='Menunggu pemeriksaan.')
        guide = self._guide(self.reader)
        self.assertEqual((guide['title'], guide['body']), ('Belum dikunci', 'Menunggu pemeriksaan.'))
        self.assertEqual(self._guide(self.manager)['title'], 'Masih draf — kunci sekarang')

    def test_button_without_group_needs_the_right_to_edit(self):
        self._rule(steps='Klik “Ubah Data”.', highlight_buttons='action_unarchive')
        self.assertEqual(self._guide(self.editor)['level'], 'action')
        self.assertEqual((self._guide(self.reader)['level'], self._guide(self.reader)['steps']), ('info', []))

    def test_guide_without_button_needs_the_right_to_edit(self):
        self._rule(steps='Isi namanya.', highlight_buttons=False)
        self.assertEqual(self._guide(self.editor)['steps'], ['Isi namanya.'])
        self.assertEqual(self._guide(self.reader)['steps'], [])

    def test_opening_a_document_is_only_work_for_the_person_it_waits_for(self):
        """Tombol "Buka …" cukup dengan hak baca, tetapi baru menjadi langkah bila panduannya khusus untuk orang itu."""
        rule = self._rule(steps='Klik “Nanti Saja”.', highlight_buttons='open_commercial_entity')
        self.partner.is_company = True
        self.assertEqual(self._guide(self.editor)['level'], 'action')
        self.assertEqual((self._guide(self.reader)['level'], self._guide(self.reader)['steps']), ('info', []))
        rule.domain = "[('create_uid', '!=', uid)]"
        self.assertEqual((self._guide(self.reader)['level'], self._guide(self.reader)['steps']), ('action', ['Klik “Nanti Saja”.']))

    def test_button_hidden_by_state_is_not_someone_elses_work(self):
        self._rule(steps='Klik “Ubah Data”.\nSesudahnya klik “Nanti Saja”.', highlight_buttons='action_unarchive')
        self.assertEqual(self._guide(self.editor)['steps'], ['Klik “Ubah Data”.', 'Sesudahnya klik “Nanti Saja”.'])

    def test_warning_stays_a_warning_for_readers(self):
        self._rule(level='warning', title='Berakhir — jangan ditawarkan')
        guide = self._guide(self.reader)
        self.assertEqual((guide['level'], guide['title'], guide['steps']), ('warning', 'Berakhir — jangan ditawarkan', []))

    def test_information_drops_steps_that_are_not_yours(self):
        self._rule(level='success', steps='Klik “Kunci”.\nBaca riwayatnya.', highlight_buttons='action_archive')
        guide = self._guide(self.reader)
        self.assertEqual((guide['steps'], guide['buttons'], guide['waiting']), (['Baca riwayatnya.'], [], ''))

    def test_hidden_tab_is_not_mentioned(self):
        self._rule(level='info', steps='Buka tab “Rahasia”.', highlight_buttons=False)
        self.assertEqual(self._guide(self.editor)['steps'], [])
        self.assertEqual(self._guide(self.manager)['steps'], ['Buka tab “Rahasia”.'])

    def test_actor_groups_decide_when_the_button_has_no_group(self):
        self._rule(steps='Klik “Ubah Data”.', highlight_buttons='action_unarchive', actor_group_ids=[(6, 0, self.manager_group.ids)])
        self.assertEqual(self._guide(self.manager)['level'], 'action')
        guide = self._guide(self.editor)
        self.assertEqual(guide['level'], 'info')
        self.assertIn('Pengelola Uji', guide['waiting'])

    def test_new_record_guide_only_for_those_who_can_create(self):
        self._rule(scope='new', steps='Isi nama.', highlight_buttons=False)
        service = self.env['clickerp.guide.service']
        self.assertTrue(service.with_user(self.editor).for_new('res.partner'))
        self.assertFalse(service.with_user(self.reader).for_new('res.partner'))

    def test_empty_list_does_not_tell_readers_to_click_new(self):
        self._rule(scope='screen', title='Belum ada kontak', steps='Klik “Baru”, lalu isi nama.', highlight_buttons=False, highlight_fields=False, field_hints=False)
        Partner = self.env['res.partner']
        self.assertIn('Klik “Baru”', str(Partner.with_user(self.editor).get_empty_list_help('')))
        # aksi dibaca server dengan sudo; hak yang dipakai tetap hak pengguna
        for model in (Partner.with_user(self.reader), Partner.with_user(self.reader).sudo()):
            text = str(model.get_empty_list_help(''))
            self.assertIn('Belum ada kontak', text)
            self.assertNotIn('Klik “Baru”', text)
            self.assertIn('Dikelola oleh', text)

    def test_action_help_does_not_tell_readers_to_click_new(self):
        action = self.env['ir.actions.act_window'].create({'name': 'Kontak Uji', 'res_model': 'res.partner', 'help': '<p>Belum ada kontak</p><p>Dipakai penawaran. Klik <b>Baru</b> untuk mulai.</p>'})
        self.env['ir.model.data'].create({'module': 'clickerp_guide', 'name': 'action_uji', 'model': 'ir.actions.act_window', 'res_id': action.id})
        self.assertIn('Klik <b>Baru</b>', str(action.with_user(self.editor).sudo().read(['help'])[0]['help']))
        text = str(action.with_user(self.reader).sudo().read(['help'])[0]['help'])
        self.assertNotIn('Baru', text)
        self.assertIn('Dipakai penawaran.', text)
        self.assertIn('Dikelola oleh', text)
