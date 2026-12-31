from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_guide import action_info
from odoo.addons.clickerp_guide.action_info import adds, asks_when, describe, facts

FORM = """<form>
    <header><button name="action_archive" type="object" string="Tutup Kontak"/><button name="action_unarchive" type="object" string="Ubah" help="Tertulis di tampilan."/></header>
    <sheet><field name="name"/><field name="child_ids"><list><button name="action_archive" type="object" string="Tutup"/></list></field></sheet>
</form>"""


@tagged('post_install', '-at_install', 'clickerp_guide')
class TestActionInfo(TransactionCase):
    """Penjelasan tombol: sampai ke layar, menyebut data yang benar, dan tidak membuat bosan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, 'tindakan_staf', groups='base.group_user,base.group_partner_manager')
        cls.partners = cls.env['res.partner'].create([{'name': f'Mitra Uji {n}'} for n in range(7)])
        cls.service = cls.env['clickerp.guide.service'].with_user(cls.user)
        cls.view = cls.env['ir.ui.view'].create({'name': 'uji tindakan', 'model': 'res.partner', 'type': 'form', 'priority': 0, 'arch': FORM})

    def setUp(self):
        super().setUp()
        for store in (action_info.ACTIONS, action_info.ADDED, action_info.FACTS, action_info.ASKS):
            before = {key: list(value) if type(value) is list else value for key, value in store.items()}
            self.addCleanup(lambda store=store, before=before: (store.clear(), store.update(before)))
            for key in [key for key in store if key[0] == 'res.partner']:
                del store[key]

    def tell(self, risk='high', name='action_archive', **kw):
        kw = {'effects': ['Tidak muncul di pilihan.'], 'undo': 'Pilih Batal Arsip.', 'confirm': 'Ya, Tutup Kontak', **kw}
        describe('res.partner', name, risk, 'Menutup kontak ini.', **kw)
        self.view.arch = FORM       # tampilannya disusun ulang, seperti sesudah modulnya diperbarui

    def buttons(self):
        arch = self.env['res.partner'].with_user(self.user).get_view(self.view.id, 'form')['arch']
        return etree.fromstring(arch).xpath('//button')

    # ------------------------------------------------------------------ katalog
    def test_catalogue_refuses_careless_entries(self):
        for kw in ({'risk': 'gawat'}, {'undo': ''}, {'confirm': ''}, {'confirm': 'OK'}, {'confirm': 'Ya, Lanjutkan'}, {'confirm': 'Tutup Kontak'},
                   {'risk': 'low'}, {'confirm': 'Ya, Tutup', 'opens': 'Membuka jendela.'}):
            with self.subTest(**kw), self.assertRaises(ValueError):
                self.tell(**kw)
        self.tell()
        with self.assertRaises(ValueError):
            self.tell(effects=['Lain.'])

    def test_explanation_reaches_the_button_even_inside_a_list(self):
        self.tell()
        header, written, nested = self.buttons()
        self.assertEqual(header.get('help'), 'Menutup kontak ini. Pilih Batal Arsip.')
        self.assertEqual((header.get('confirm-title'), header.get('confirm-label'), header.get('cancel-label')), ('Tutup Kontak', 'Ya, Tutup Kontak', 'Batal'))
        self.assertIn('• Tidak muncul di pilihan.', header.get('confirm'))
        self.assertEqual(nested.get('confirm-label'), 'Ya, Tutup Kontak')
        self.assertEqual((written.get('help'), written.get('confirm')), ('Tertulis di tampilan.', None))

    def test_simple_actions_are_not_asked(self):
        self.tell('medium', confirm='')
        header = self.buttons()[0]
        self.assertTrue(header.get('help'))
        self.assertIsNone(header.get('confirm'))
        self.assertIsNone(self.service.action_brief('res.partner', 'action_archive_x', 'server', self.partners.ids))

    # ------------------------------------------------------------------ dialog
    def test_brief_names_the_record_and_counts_the_facts(self):
        self.tell()

        @facts('res.partner', 'action_archive')
        def _(partners):
            return [f'{len(partners)} kontak ditutup.', None]
        brief = self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)
        self.assertEqual((brief['records'], brief['facts']), ({'count': 1, 'names': ['Mitra Uji 0'], 'more': 0}, ['1 kontak ditutup.']))
        self.assertTrue(brief['mutable'] and not brief['skip'] and not brief['acknowledge'])
        dirty = self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids, '', False)
        self.assertEqual((dirty['facts'], dirty['dirty']), ([], True))

    def test_bulk_shows_the_real_number_and_cannot_be_muted(self):
        self.tell()
        self.service.mute_action('res.partner', 'action_archive')
        brief = self.service.action_brief('res.partner', 'action_archive', 'object', self.partners.ids)
        self.assertEqual((brief['records']['count'], len(brief['records']['names']), brief['records']['more']), (7, 5, 2))
        self.assertFalse(brief['skip'] or brief['mutable'])

    def test_critical_bulk_needs_a_tick(self):
        self.tell('critical')
        self.assertTrue(self.service.action_brief('res.partner', 'action_archive', 'object', self.partners.ids)['acknowledge'])
        self.assertFalse(self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)['mutable'])
        self.assertFalse(self.service.mute_action('res.partner', 'action_archive'))

    def test_muting_is_personal_and_reversible(self):
        self.tell()
        ask = lambda user: self.env['clickerp.guide.service'].with_user(user).action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)['skip']     # noqa: E731
        self.assertTrue(self.service.mute_action('res.partner', 'action_archive'))
        self.assertFalse(self.service.mute_action('res.partner', 'tidak_ada'))
        other = new_test_user(self.env, 'tindakan_lain', groups='base.group_user')
        self.assertEqual((ask(self.user), ask(other)), (True, False))
        with self.assertRaises(AccessError):
            self.user.with_user(other).action_unmute_confirmations()
        self.assertEqual(self.user.with_user(self.user).muted_confirmation_count, 1)
        self.user.with_user(self.user).action_unmute_confirmations()
        self.assertFalse(ask(self.user))

    def test_administrator_may_ask_only_for_the_irreversible(self):
        self.tell()
        self.env['ir.config_parameter'].set_str('clickerp_guide.confirm_from', 'critical')
        ask = lambda: self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)['skip']     # noqa: E731
        self.assertTrue(ask())
        action_info.ACTIONS.pop(('res.partner', 'action_archive'))
        self.tell('critical')
        self.assertFalse(ask())

    def test_hidden_records_are_counted_but_not_named(self):
        self.tell()
        hidden = self.env['res.partner'].create({'name': 'Rahasia Uji', 'company_id': self.env['res.company'].create({'name': 'Lain Tindakan'}).id})
        brief = self.service.action_brief('res.partner', 'action_archive', 'object', (self.partners[0] | hidden).ids)
        self.assertEqual((brief['records']['count'], brief['records']['names']), (2, ['Mitra Uji 0']))

    def test_facts_never_break_or_change_anything(self):
        self.tell()

        @facts('res.partner', 'action_archive')
        def _(partners):
            partners.name = 'Berubah'
            partners.flush_recordset()
            raise ZeroDivisionError
        self.assertEqual(self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)['facts'], [])
        self.partners.invalidate_recordset()
        self.assertEqual(self.partners[0].name, 'Mitra Uji 0')

    def test_no_access_no_brief(self):
        self.assertIsNone(self.env['clickerp.guide.service'].with_user(new_test_user(self.env, 'tindakan_portal', groups='base.group_portal')).action_brief(
            'ir.model', 'unlink', 'object', self.env['ir.model'].search([], limit=1).ids))

    def test_another_module_adds_its_own_consequence_and_facts(self):
        self.tell()
        adds('res.partner', 'action_archive', 'Titik titipannya ikut ditutup.')
        adds('res.partner', 'action_archive', 'Titik titipannya ikut ditutup.')
        adds('res.partner', 'action_lain', 'Tidak dipakai karena tombolnya belum dijelaskan.')
        for number in (1, 2):
            facts('res.partner', 'action_archive')(lambda partners, number=number: [f'Fakta {number}.'])
        brief = self.service.action_brief('res.partner', 'action_archive', 'object', self.partners[:1].ids)
        self.assertEqual((brief['effects'], brief['facts']), (['Tidak muncul di pilihan.', 'Titik titipannya ikut ditutup.'], ['Fakta 1.', 'Fakta 2.']))
        self.assertIsNone(self.service._action_info('res.partner', 'action_lain'))

    def test_sometimes_dangerous_is_asked_only_then(self):
        self.tell('critical')

        @asks_when('res.partner', 'action_archive')
        def _(partners):
            return {'Mitra Uji 0': True, 'Mitra Uji 1': False}[partners.name]
        ask = lambda *numbers, clean=True: self.service.action_brief('res.partner', 'action_archive', 'object', [self.partners[n].id for n in numbers], '', clean)['skip']     # noqa: E731
        self.assertEqual([ask(0), ask(1), ask(2), ask(1, 3), ask(1, clean=False)], [False, True, False, False, False])

    def test_the_action_menu_finds_its_explanation_by_number(self):
        """Menu Tindakan mengirim nomor aksinya, sedangkan katalog memakai ID XML."""
        action = self.env['ir.actions.server'].create({'name': 'Tutup Banyak', 'model_id': self.env['ir.model']._get_id('res.partner'), 'state': 'code', 'code': 'pass'})
        self.env['ir.model.data'].create({'module': 'clickerp_guide', 'name': 'uji_tutup_banyak', 'model': action._name, 'res_id': action.id})
        self.tell(name='clickerp_guide.uji_tutup_banyak')
        self.view.arch = FORM       # daftar nomor aksinya disusun ulang
        brief = self.service.action_brief('res.partner', str(action.id), 'server', self.partners.ids, action.name)
        self.assertEqual((brief['confirm'], brief['records']['count'], brief['mutable']), ('Ya, Tutup Kontak', len(self.partners), False))

    # ------------------------------------------------------------------ hapus dan arsip
    def test_delete_says_what_goes_with_it(self):
        partner = self.partners[0]
        brief = self.service.action_brief('res.partner', 'unlink', 'object', partner.ids)
        self.assertEqual((brief['risk'], brief['confirm'], brief['mutable']), ('critical', 'Ya, Hapus', False))
        self.assertIn('Arsipkan', brief['check'])
        rule = self.env['clickerp.guide.rule'].create({'code': 'uji_hapus', 'model_id': self.env['ir.model']._get('res.partner').id, 'title': 'x'})
        self.assertFalse(self.env['clickerp.guide.service'].action_brief('clickerp.guide.rule', 'unlink', 'object', rule.ids)['effects'])
        many = self.service.action_brief('res.partner', 'unlink', 'object', self.partners.ids)
        self.assertEqual((many['confirm'], many['acknowledge']), ('Ya, Hapus 7 Data', True))

    def test_delete_counts_cascading_lines(self):
        """Yang ikut terhapus dihitung dari hubungan datanya, bukan ditebak."""
        country = self.env['res.country'].create({'name': 'Negeri Uji', 'code': 'ZU', 'state_ids': [Command.create({'name': f'P{n}', 'code': f'P{n}'}) for n in range(3)]})
        field = self.env['res.country.state']._fields['country_id']
        effects = self.env['clickerp.guide.service']._brief_unlink(country)['effects']
        self.assertEqual(any(line.startswith('Ikut terhapus: 3') for line in effects), field.ondelete == 'cascade')

    def test_archive_is_described_as_reversible(self):
        brief = self.service.action_brief('res.partner', 'action_archive', 'object', self.partners.ids)
        self.assertEqual((brief['risk'], brief['confirm'], brief['acknowledge']), ('medium', 'Ya, Arsipkan 7 Data', False))
        self.partners.with_user(self.user).action_archive()
        self.partners.with_user(self.user).action_unarchive()
        self.assertTrue(all(self.partners.mapped('active')))

    def test_every_entry_points_at_a_real_button_or_method(self):
        """Katalog yang menunjuk metode yang sudah tidak ada berarti penjelasannya basi."""
        for model, name in action_info.ACTIONS:
            if model not in self.env:
                continue
            with self.subTest(action=f'{model} {name}'):
                self.assertTrue(name == 'unlink' or callable(getattr(self.env.registry[model], name, None)) if '.' not in name else self.env.ref(name, raise_if_not_found=False))
