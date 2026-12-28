from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tests.common import JsonRpcException
from odoo.tools import mute_logger

from .common import LogCommon


@tagged('post_install', '-at_install', 'clickerp_change_log')
class TestLog(LogCommon):

    def bank(self, user=None, **vals):
        partner = self.env['res.partner'].create({'name': 'Pemasok Log'})
        return self.env['res.partner.bank'].with_user(user or self.staff).create({'account_number': '1234567', 'partner_id': partner.id, 'bank_name': 'Bank Uji', **vals})

    def test_01_old_and_new_values(self):
        account = self.bank()
        self.assertEqual(self.logs('res.partner.bank').mapped('action'), ['create'])
        account.write({'account_number': '7654321'})
        log = self.logs('res.partner.bank')[-1]
        self.assertEqual((log.action, log.user_ref, log.user_name, log.res_id), ('write', self.staff.id, 'Staf Pencatat', account.id))
        self.assertIn('1234567 → 7654321', log.summary)
        self.assertEqual(len(self.rows(log)), 1, 'hanya kolom yang berubah')

    def test_02_several_saves_become_one(self):
        account = self.bank()
        self.commit()
        for number in ('111', '222', '333'):
            account.account_number = number
        logs = self.logs('res.partner.bank')
        self.assertEqual(logs.mapped('action'), ['create', 'write'])
        self.assertIn('1234567 → 333', logs[-1].summary)

    def test_03_no_change_no_log(self):
        account = self.bank()
        self.commit()
        account.write({'account_number': '1234567'})
        account.account_number = '999'
        account.account_number = '1234567'
        self.assertEqual(self.logs('res.partner.bank').mapped('action'), ['create'])

    def test_04_rolled_back(self):
        account = self.bank()
        self.commit()
        with self.assertRaises(ZeroDivisionError), self.cr.savepoint():
            account.account_number = '999'
            self.bank()
            1 / 0
        self.assertEqual(self.logs('res.partner.bank').mapped('action'), ['create'])

    def test_05_deleted_content_is_kept(self):
        account = self.bank()
        self.commit()
        name, ref = account.display_name, account.id
        account.sudo().unlink()
        log = self.logs('res.partner.bank')[-1]
        self.assertEqual((log.action, log.document, log.res_id), ('delete', name, ref))
        self.assertIn('1234567', log.summary)
        with self.assertRaisesRegex(UserError, 'sudah tidak ada'):
            log.action_open_document()

    def test_06_sudo_keeps_the_person(self):
        self.bank().sudo().write({'holder_name': 'Orang Lain'})
        self.assertEqual(set(self.logs('res.partner.bank').mapped('user_ref')), {self.staff.id})

    def test_07_rights(self):
        group = self.env['res.groups'].create({'name': 'Kelompok Uji'})
        person = new_test_user(self.env, 'orang.hak', name='Orang Hak')
        self.commit()
        person.with_user(self.admin).write({'group_ids': [(4, group.id)]})
        log = self.logs('res.users')[-1]
        self.assertIn('+', log.summary)
        self.assertIn('Kelompok Uji', log.summary)
        group.with_user(self.admin).write({'user_ids': [(3, person.id)]})
        self.assertIn('Orang Hak', self.logs('res.groups')[-1].summary, 'juga bila diubah dari kelompoknya')

    def test_08_secrets_are_masked(self):
        person = new_test_user(self.env, 'orang.sandi', name='Orang Sandi')
        self.commit()
        person.with_user(self.admin).write({'password': 'rahasia-sekali-1'})
        Param = self.env['ir.config_parameter'].with_user(self.admin)
        Param.create({'key': 'layanan.api_key', 'value': 'kunci-lama-123'})
        self.commit()
        Param.search([('key', '=', 'layanan.api_key')]).value = 'kunci-baru-456'
        logs = self.logs()
        text = ' '.join(logs.mapped('summary') + logs.mapped('details'))
        for secret in ('rahasia-sekali', 'kunci-lama', 'kunci-baru'):
            self.assertNotIn(secret, text)
        self.assertEqual(len(logs.filtered(lambda log: log.res_model == 'res.users' and '•••' in log.summary)), 1)
        self.assertTrue(logs.filtered(lambda log: log.res_model == 'ir.config_parameter' and log.action == 'write'))

    def test_09_ordinary_settings_are_readable(self):
        Param = self.env['ir.config_parameter'].with_user(self.admin)
        Param.create({'key': 'uji.batas', 'value': '10'})
        self.commit()
        Param.search([('key', '=', 'uji.batas')]).value = '99'
        self.assertIn('10 → 99', self.logs('ir.config_parameter')[-1].summary)
        Param.create({'key': 'clickerp_insights.last_refresh.0', 'value': '1'})
        self.assertFalse(self.logs('ir.config_parameter').filtered(lambda log: 'last_refresh' in log.document))

    def test_10_other_columns_are_ignored(self):
        partner = self.env['res.partner'].with_user(self.staff).create({'name': 'Kontak Log', 'comment': 'a'})
        self.commit()
        partner.write({'comment': 'b'})
        self.assertFalse(self.logs('res.partner'))
        partner.write({'name': 'Kontak Baru', 'comment': 'c'})
        self.assertEqual(self.logs('res.partner').mapped('summary'), ['Nama: Kontak Log → Kontak Baru'] if self.env.lang == 'id_ID' else ['Name: Kontak Log → Kontak Baru'])

    # ------------------------------------------------------------------ tidak bisa diubah
    def test_20_nobody_edits_the_log(self):
        self.bank()
        log = self.logs('res.partner.bank')
        for user in (self.admin, self.env.ref('base.user_root')):
            for call in (lambda r: r.write({'summary': 'x'}), lambda r: r.unlink()):
                with self.assertRaises((AccessError, UserError)):
                    call(log.with_user(user).sudo())
        with self.assertRaises(AccessError):
            self.Log.with_user(self.admin).create({'date': '2026-01-01', 'action': 'write', 'res_model': 'res.partner'})
        for query in ("UPDATE clickerp_change_log SET summary = 'x' WHERE id = %s", 'DELETE FROM clickerp_change_log WHERE id = %s', 'UPDATE clickerp_change_log SET seal_id = NULL, summary = NULL WHERE id = %s'):
            with self.assertRaisesRegex(Exception, 'hanya bertambah'), mute_logger('odoo.sql_db'), self.cr.savepoint():
                self.env.cr.execute(query, [log.id])

    def test_21_the_recorder_itself(self):
        rule = self.Rule.search([('model', '=', 'res.users')])
        for call in (lambda: rule.with_user(self.admin).write({'active': False}), lambda: rule.with_user(self.admin).unlink(), lambda: rule.with_user(self.admin).write({'field_ids': [(5,)]})):
            with self.assertRaisesRegex(UserError, 'selalu dicatat'):
                call()
        partner_rule = self.Rule.search([('model', '=', 'res.partner.bank')])
        partner_rule.with_user(self.admin).active = False
        self.assertIn('Rekening' if self.env.lang == 'id_ID' else 'Bank', self.logs('clickerp.change.rule')[-1].document)
        self.commit()
        before = self.Log.search_count([('res_model', '=', 'res.partner.bank')])
        self.bank()
        self.commit()
        self.assertEqual(self.Log.search_count([('res_model', '=', 'res.partner.bank')]), before)

    def test_22_context_does_not_switch_it_off(self):
        account = self.bank()
        self.commit()
        account.with_context(change_log_skip=True, change_rule_seed=True, tracking_disable=True).account_number = '42'
        self.assertIn('→ 42', self.logs('res.partner.bank')[-1].summary)

    def test_23_who_may_read(self):
        self.bank()
        log = self.logs('res.partner.bank')
        with self.assertRaises(AccessError):
            log.with_user(self.staff).read(['summary'])
        log.with_user(self.admin).read(['summary', 'model_name', 'detail_html', 'company_name'])

    def test_24_exports(self):
        partners = self.env['res.partner'].search([], limit=3)
        partners.with_user(self.admin).export_data(['name', 'email'])
        log = self.logs('res.partner')[-1]
        self.assertEqual(log.action, 'export')
        self.assertIn('3', log.document)
        self.assertIn('email', log.summary)

    def test_25_suggestions_do_not_come_back(self):
        self.Rule.search([('model', '=', 'res.partner')]).unlink()
        self.Rule._suggest()
        self.assertFalse(self.Rule.search([('model', '=', 'res.partner')]))

    def test_26_new_rule_works_at_once(self):
        self.Rule.create({'model_id': self.env['ir.model']._get_id('res.partner.category'), 'field_ids': [(6, 0, self.env['ir.model.fields']._get('res.partner.category', 'name').ids)], 'people_only': False})
        tag = self.env['res.partner.category'].create({'name': 'A'})
        tag.name = 'B'
        self.commit()
        tag.name = 'C'
        self.assertIn('B → C', self.logs('res.partner.category')[-1].summary)


    # ------------------------------------------------------------------ jalan memutar
    def test_40_same_name_different_person(self):
        first, second = (new_test_user(self.env, f'budi.{n}', name='Budi Santoso') for n in (1, 2))
        group = self.env['res.groups'].create({'name': 'Kelompok Kembar', 'user_ids': [(4, first.id)]})
        self.commit()
        group.with_user(self.admin).write({'user_ids': [(3, first.id), (4, second.id)]})
        summary = self.logs('res.groups')[-1].summary
        self.assertIn('+Budi Santoso', summary)
        self.assertIn('−Budi Santoso', summary)

    def test_41_archived_members_are_not_new(self):
        gone = new_test_user(self.env, 'mantan.karyawan', name='Mantan Karyawan')
        group = self.env['res.groups'].create({'name': 'Kelompok Lama', 'user_ids': [(4, gone.id)]})
        gone.active = False
        self.commit()
        group.with_user(self.admin).write({'user_ids': [(4, self.staff.id)]})
        self.assertNotIn('Mantan', self.logs('res.groups')[-1].summary)

    def test_42_renaming_a_setting_hides_nothing(self):
        Param = self.env['ir.config_parameter'].with_user(self.admin)
        record = Param.create({'key': 'uji.batas.kredit', 'value': '10'})
        self.commit()
        record.key = 'clickerp_insights.last_refresh.x'
        self.assertIn('last_refresh.x', self.logs('ir.config_parameter')[-1].summary)

    def test_43_children_gone_with_their_parent(self):
        account = self.bank()
        self.commit()
        account.partner_id.with_user(self.admin).unlink()
        deleted = self.logs().filtered(lambda log: log.action == 'delete')
        self.assertEqual(set(deleted.mapped('res_model')), {'res.partner', 'res.partner.bank'})

    def test_44_written_code_is_recorded(self):
        action = self.env['ir.actions.server'].with_user(self.admin).create({'name': 'Tindakan Uji', 'model_id': self.env['ir.model']._get_id('res.partner'), 'state': 'code', 'code': 'pass'})
        self.commit()
        action.code = "env.cr.execute('SELECT 1')"
        self.assertIn('SELECT 1', self.logs('ir.actions.server')[-1].summary)

    def test_45_no_forged_entries(self):
        with self.assertRaises(AccessError):
            self.Log.sudo().create({'date': '2026-01-01', 'action': 'write', 'res_model': 'res.partner', 'user_name': 'Orang Lain'})
        with self.assertRaises(AccessError):
            self.Log.sudo().with_context(change_log_writer=True).create({'date': '2026-01-01', 'action': 'write', 'res_model': 'res.partner'})

    def test_46_staff_accounts(self):
        if 'hr.employee' not in self.env:
            self.skipTest('tanpa data karyawan')
        person = self.env['hr.employee'].create({'name': 'Karyawan Log', 'work_contact_id': self.env['res.partner'].create({'name': 'Karyawan Log'}).id})
        account = self.env['res.partner.bank'].sudo().create({'account_number': '998877665', 'partner_id': person.work_contact_id.id, 'bank_name': 'Bank Uji'})
        person.sudo().bank_account_ids = [(6, 0, account.ids)]
        self.commit()
        account.sudo().write({'bank_name': 'Bank Lain'})
        person.sudo().bank_account_ids = [(5,)]
        self.commit()
        account.sudo().unlink()
        logs = self.logs('res.partner.bank')
        self.assertTrue(logs.filtered(lambda log: log.action == 'delete'))
        self.assertNotIn('998877665', ' '.join(filter(None, logs.mapped('document') + logs.mapped('summary') + logs.mapped('details'))))

    def test_47_other_company(self):
        if 'product.product' not in self.env:
            self.skipTest('tanpa produk')
        branch = self.env['res.company'].create({'name': 'Cabang Log'})
        product = self.env['product.product'].create({'name': 'Barang Log', 'standard_price': 10})
        self.commit()
        keeper = new_test_user(self.env, 'penjaga.harga', groups='base.group_user,product.group_product_manager', company_ids=[(6, 0, (self.env.company | branch).ids)])
        product.with_user(keeper).with_context(allowed_company_ids=[branch.id, self.env.company.id]).standard_price = 77
        log = self.logs('product.product')
        self.assertTrue(log and '77' in log[-1].summary, log.mapped('summary'))
        self.assertNotIn('10 →', log[-1].summary)

    def test_48_readers_see_their_company(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain'})
        reader = new_test_user(self.env, 'pembaca.log', groups='base.group_user,clickerp_change_log.group_change_reader')
        self.logs()
        self.env['clickerp.change.log']._record('write', 'res.partner', [{'document': 'Rahasia Cabang', 'company': other.id}, {'document': 'Milik Sendiri'}])
        names = self.Log.with_user(reader).search([('id', '>', self.last)]).mapped('document')
        self.assertIn('Milik Sendiri', names)
        self.assertNotIn('Rahasia Cabang', names)


@tagged('post_install', '-at_install', 'clickerp_change_log')
class TestOrigin(LogCommon, HttpCase):

    def test_30_screen(self):
        self.authenticate('admin.log', 'admin.log')
        self.env.cr.precommit.data.pop('clickerp_change_log', None)
        category = self.env['res.partner'].create({'name': 'Lewat Layar'})
        self.make_jsonrpc_request('/web/dataset/call_kw/res.partner/web_save', {'model': 'res.partner', 'method': 'web_save', 'args': [[category.id], {'name': 'Diubah Layar'}], 'kwargs': {'specification': {}}})
        log = self.logs('res.partner')[-1]
        self.assertEqual((log.origin, log.user_name), ('screen', 'Admin Pencatat'))
        self.assertTrue(log.address)

    def test_31_settings_screen(self):
        self.authenticate('admin.log', 'admin.log')
        Param = self.env['ir.config_parameter'].sudo()
        call = lambda method, args, kwargs=None: self.make_jsonrpc_request(f'/web/dataset/call_kw/res.config.settings/{method}', {'model': 'res.config.settings', 'method': method, 'args': args, 'kwargs': kwargs or {}})
        before = Param.search([('key', '=', 'base_setup.default_external_email_server')])
        settings = call('create', [{'external_email_server_default': not (before and before.value in ('True', '1'))}])
        call('execute', [[settings] if isinstance(settings, int) else settings])
        self.assertTrue(self.logs('ir.config_parameter'), 'pengaturan disimpan lewat tombol, bukan formulir parameternya')

    def test_32_uninstall_from_the_screen(self):
        self.authenticate('admin.log', 'admin.log')
        module = self.env['ir.module.module'].search([('name', '=', 'clickerp_change_log')])
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/web/dataset/call_kw/ir.module.module/button_immediate_uninstall', {'model': 'ir.module.module', 'method': 'button_immediate_uninstall', 'args': [[module.id]], 'kwargs': {}})
