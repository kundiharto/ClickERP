from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

NPWP, SHOWN = '012345674901234', '••••1234'
ACCOUNT, ACCOUNT_SHOWN = '9876543210', '••••3210'


@tagged('post_install', '-at_install', 'clickerp_partner_privacy')
class TestPrivacy(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True})
        user = lambda name, groups: new_test_user(cls.env, f'privasi_{name}', groups, name=name.title())      # noqa: E731
        cls.sales = user('sales', 'clickerp_roles.role_sales,base.group_allow_export')
        cls.finance = user('keuangan', 'clickerp_roles.role_accountant')
        cls.buyer = user('pembelian', 'clickerp_roles.role_supply')
        cls.owner = user('direktur', 'clickerp_roles.role_director')
        cls.admin = user('admin', 'base.group_system')
        cls.partner = cls.env['res.partner'].create({'name': 'PT Rahasia Contoh', 'is_company': True, 'country_id': cls.env.ref('base.id').id, 'vat': NPWP})
        cls.bank = cls.env['res.partner.bank'].create({'partner_id': cls.partner.id, 'account_number': ACCOUNT, 'bank_name': 'Bank Contoh'})
        cls.policy = cls.env['clickerp.partner.privacy']._for(cls.env.company)
        cls.policy.write({'mask_npwp': True, 'mask_bank': True})
        cls.env.flush_all()
        cls.env.invalidate_all()

    def seen(self, user, record, field):
        return record.with_user(user).read([field])[0][field]

    # ------------------------------------------------------------------ layar
    def test_who_sees_the_whole_number(self):
        for user in (self.finance, self.buyer, self.owner, self.admin):
            self.assertEqual(self.seen(user, self.partner, 'vat'), NPWP, user.name)
            self.assertEqual(self.seen(user, self.bank, 'account_number'), ACCOUNT, user.name)
        self.assertEqual(self.seen(self.sales, self.partner, 'vat'), SHOWN)
        self.assertEqual(self.seen(self.sales, self.partner, 'npwp_normalized'), SHOWN)
        self.assertEqual(self.seen(self.sales, self.bank, 'account_number'), ACCOUNT_SHOWN)
        self.assertEqual(self.seen(self.sales, self.bank, 'sanitized_account_number'), ACCOUNT_SHOWN)

    def test_the_branch_number_carries_the_same_secret(self):
        self.partner.nitku_code = '000007'
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(self.seen(self.finance, self.partner, 'nitku_code'), f'0{NPWP}000007')
        self.assertNotIn('45674', self.seen(self.sales, self.partner, 'nitku_code'))

    def test_the_name_of_a_bank_account(self):
        self.assertIn(ACCOUNT, self.bank.with_user(self.finance).display_name)
        name = self.bank.with_user(self.sales).display_name
        self.assertIn(ACCOUNT_SHOWN, name)
        self.assertIn('Bank Contoh', name)
        self.assertNotIn(ACCOUNT, str(self.env['res.partner.bank'].with_user(self.sales).name_search('')))
        self.assertNotIn(ACCOUNT, self.bank.with_user(self.sales).sudo().display_name)
        self.assertIn(ACCOUNT, self.bank.with_user(self.env.ref('base.user_root')).display_name, 'tugas terjadwal memakai nomor aslinya')

    def test_our_own_numbers_are_not_secret(self):
        """Sales menyebutkan rekening dan NPWP perusahaan sendiri ke pelanggan."""
        ours = self.env.company.partner_id
        ours.vat = '099887762544332'
        bank = self.env['res.partner.bank'].create({'partner_id': ours.id, 'account_number': '1112223334'})
        self.assertEqual(self.seen(self.sales, ours, 'vat'), '099887762544332')
        self.assertEqual(self.seen(self.sales, self.env.company, 'vat'), '099887762544332')
        self.assertEqual(self.seen(self.sales, bank, 'account_number'), '1112223334')

    def test_the_server_still_works_with_the_real_number(self):
        """Faktur, pencocokan, dan cetakan dijalankan sales juga. Yang tersamar hanya yang keluar ke layarnya."""
        self.assertEqual(self.partner.with_user(self.sales).vat, NPWP)
        self.assertEqual(self.bank.with_user(self.sales).account_number, ACCOUNT)

    # ------------------------------------------------------------------ pintu lain
    def test_export(self):
        rows = self.partner.with_user(self.sales).export_data(['name', 'vat', 'bank_ids/account_number'])['datas']
        self.assertEqual(rows[0][1:], [SHOWN, ACCOUNT_SHOWN])
        rows = self.partner.with_user(self.finance).export_data(['name', 'vat', 'bank_ids/account_number'])['datas']
        self.assertEqual(rows[0][1:], [NPWP, ACCOUNT])

    def test_searching_needs_the_whole_number(self):
        """Mencari nomor yang sudah dipegang tetap bisa. Menebaknya sepotong demi sepotong tidak."""
        Partner, Bank = self.env['res.partner'].with_user(self.sales), self.env['res.partner.bank'].with_user(self.sales)
        mine = [('id', '=', self.partner.id)]
        for value in (NPWP, '01.234.567.4-901.234'):
            self.assertTrue(Partner.search([*mine, ('vat', 'ilike', value)]), value)
        self.assertTrue(Partner.search([*mine, ('vat', '=', NPWP)]))
        self.assertTrue(Partner.search([*mine, ('vat', '!=', False)]))
        self.assertTrue(Bank.search([('id', '=', self.bank.id), ('account_number', 'ilike', ACCOUNT)]))
        for operator, value in (('ilike', '01234'), ('=like', '0123%'), ('like', '1234'), ('>', '0'), ('=ilike', '%1234')):
            self.assertFalse(Partner.search([*mine, ('vat', operator, value)]), (operator, value))
            self.assertFalse(Partner.search([*mine, ('npwp_normalized', operator, value)]), (operator, value))
        self.assertFalse(Bank.search([('id', '=', self.bank.id), ('account_number', 'ilike', '98765')]))
        self.assertFalse(Partner.search([*mine, ('bank_ids.sanitized_account_number', '=like', '98%')]))
        self.assertTrue(Partner.with_user(self.finance).search([*mine, ('vat', 'ilike', '01234')]))

    def test_grouping_would_list_every_number(self):
        for model, field in (('res.partner', 'vat'), ('res.partner', 'npwp_normalized'), ('res.partner.bank', 'sanitized_account_number')):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.sales).formatted_read_group([], [field], ['__count'])
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.sales).formatted_read_group([], [], [f'{field}:array_agg'])
            self.assertTrue(self.env[model].with_user(self.finance).formatted_read_group([], [field], ['__count']))

    def test_the_history_does_not_repeat_the_number(self):
        partner = self.partner.with_context(tracking_disable=False)
        partner.message_ids.unlink()
        partner.vat = '055566673778899'
        self.bank.with_context(tracking_disable=False).account_number = '5554443332'
        self.env.flush_all()
        self.cr.precommit.run()
        messages = partner.message_ids | self.bank.message_ids
        text = ' '.join([*map(str, messages.mapped('body')), str(messages.with_user(self.sales).read(['record_name', 'body', 'preview']))])
        self.assertIn('••••8899', text)
        for number in (NPWP, '055566673778899', ACCOUNT, '5554443332'):
            self.assertNotIn(number, text)

    def test_the_account_of_a_portal_customer(self):
        """Akun pengguna mewarisi semua isian kontaknya."""
        guest = new_test_user(self.env, 'privasi_tamu', 'base.group_portal', partner_id=self.partner.id)
        if guest.with_user(self.sales).has_access('read'):
            self.assertEqual(self.seen(self.sales, guest, 'vat'), SHOWN)
            self.assertFalse(self.env['res.users'].with_user(self.sales).search([('id', '=', guest.id), ('vat', 'like', '0123')]))
        self.assertEqual(self.seen(self.finance, guest, 'vat'), NPWP)
        with self.assertRaises(AccessError):
            self.env['res.users'].with_user(self.sales).formatted_read_group([], ['vat'], ['__count'])

    def test_the_settings_offer_our_roles(self):
        self.assertIn(self.env.ref('clickerp_roles.role_sales'), self.policy.role_ids)
        self.assertNotIn(self.env.ref('clickerp_roles.role_admin'), self.policy.role_ids)
        self.assertLessEqual(self.policy.bank_group_ids | self.policy.npwp_group_ids, self.policy.role_ids)

    def test_the_duplicate_list(self):
        twin = self.env['res.partner'].create({'name': 'PT Rahasia Kembar', 'is_company': True, 'country_id': self.env.ref('base.id').id})
        pair = self.env['partner.duplicate.candidate'].sudo().create({'partner_a_id': self.partner.id, 'partner_b_id': twin.id, 'matched_reasons': 'npwp'})
        self.assertIn(NPWP, pair.with_user(self.finance).sudo(False)._privacy_label(pair.match_label))
        self.assertNotIn(NPWP, pair.with_user(self.sales).sudo(False)._privacy_label(pair.match_label))

    # ------------------------------------------------------------------ mengisi
    def test_sales_can_still_enter_numbers(self):
        form = Form(self.env['res.partner'].with_user(self.sales).with_context(default_is_company=True))
        form.name, form.vat = 'PT Baru Contoh', '011122231334455'
        partner = form.save()
        self.assertEqual(partner.sudo().vat, '011122231334455')
        self.assertEqual(self.seen(self.sales, partner, 'vat'), '••••4455')
        partner.with_user(self.sales).vat = '011122231334466'
        self.assertEqual(partner.sudo().vat, '011122231334466')

    def test_sending_the_mask_back_changes_nothing(self):
        self.partner.with_user(self.sales).write({'vat': SHOWN, 'name': 'PT Rahasia Contoh Baru'})
        self.bank.with_user(self.sales).write({'account_number': ACCOUNT_SHOWN, 'bank_name': 'Bank Lain'})
        self.assertEqual((self.partner.vat, self.partner.name), (NPWP, 'PT Rahasia Contoh Baru'))
        self.assertEqual((self.bank.account_number, self.bank.sanitized_account_number, self.bank.bank_name), (ACCOUNT, ACCOUNT, 'Bank Lain'))

    def test_half_a_mask_is_refused(self):
        with self.assertRaisesRegex(UserError, 'tersamar'):
            self.partner.with_user(self.sales).vat = '••••1235'
        with self.assertRaisesRegex(UserError, 'tersamar'):
            self.env['res.partner'].with_user(self.sales).create({'name': 'Impor', 'vat': SHOWN})
        with self.assertRaisesRegex(UserError, 'tersamar'):
            self.env['res.partner.bank'].with_user(self.sales).create({'partner_id': self.partner.id, 'account_number': ACCOUNT_SHOWN})

    def test_typing_over_the_mask_says_what_to_do(self):
        partner = self.partner.with_user(self.sales)
        with self.assertRaisesRegex(UserError, 'tersamar'):
            partner.onchange({'vat': '••••1299'}, ['vat'], {'vat': {}, 'name': {}})
        self.assertFalse(partner.onchange({'vat': SHOWN}, ['vat'], {'vat': {}, 'name': {}})['value'])

    def test_a_copy_keeps_the_number(self):
        copy = self.partner.with_user(self.sales).copy({'name': 'Salinan', 'parent_id': self.partner.id})
        self.assertNotIn('•', copy.sudo().vat or '')

    def test_the_form_says_why(self):
        self.assertIn('Privasi', self.seen(self.sales, self.partner, 'privacy_note') or '')
        self.assertFalse(self.seen(self.finance, self.partner, 'privacy_note'))
        self.assertTrue(self.seen(self.sales, self.bank, 'privacy_note'))

    # ------------------------------------------------------------------ pengaturan
    def test_the_company_decides(self):
        self.policy.npwp_group_ids = [Command.link(self.env.ref('clickerp_roles.role_sales').id)]
        self.assertEqual(self.seen(self.sales, self.partner, 'vat'), NPWP)
        self.assertEqual(self.seen(self.sales, self.bank, 'account_number'), ACCOUNT_SHOWN, 'rekening punya daftarnya sendiri')
        self.policy.write({'npwp_group_ids': [Command.clear()], 'mask_bank': False})
        self.assertEqual(self.seen(self.finance, self.partner, 'vat'), SHOWN)
        self.assertEqual(self.seen(self.admin, self.partner, 'vat'), NPWP, 'administrator selalu bisa membetulkannya')
        self.assertEqual(self.seen(self.sales, self.bank, 'account_number'), ACCOUNT)

    def test_a_new_role_counts_at_once(self):
        self.assertEqual(self.seen(self.sales, self.partner, 'vat'), SHOWN)
        self.sales.group_ids = [Command.link(self.env.ref('clickerp_roles.role_accountant').id)]
        self.assertEqual(self.seen(self.sales, self.partner, 'vat'), NPWP)

    def test_only_administrators_change_it(self):
        self.assertFalse(self.policy.with_user(self.sales).has_access('write'))
        self.assertTrue(self.policy.with_user(self.admin).has_access('write'))
        self.assertEqual(self.policy.with_user(self.admin)._open()['res_id'], self.policy.id)

    def test_old_history_is_masked_on_install(self):
        from odoo.addons.clickerp_partner_privacy import _mask_old_history
        self.partner.message_ids.unlink()
        label = self.env['res.partner']._fields['vat']._description_string(self.env)
        message = self.env['mail.message'].create({'model': 'res.partner', 'res_id': self.partner.id, 'message_type': 'tracking',
                                                   'body': f'<div>None → <b>{NPWP}</b> <i>({label})</i></div><div>Lama → <b>Baru</b> <i>(Nama)</i></div>'})
        _mask_old_history(self.env)
        self.assertNotIn(NPWP, message.body)
        self.assertIn(SHOWN, message.body)
        self.assertIn('Baru', message.body)
