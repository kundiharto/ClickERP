from datetime import date, timedelta
from unittest.mock import patch

from lxml import etree

from odoo import Command
from odoo.exceptions import AccessDenied, AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tests import Form, HttpCase, new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval

from ..models.auditor import NOTHING

ROLE = 'clickerp_roles.role_auditor'
# Setelan dirinya sendiri; batas "miliknya sendiri" diuji terpisah.
OWN = {'res.users', 'res.partner', 'res.users.settings', 'res.users.settings.embedded.action', 'res.users.settings.volumes', 'ir.filters', 'discuss.channel.member', 'auth.passkey.key'}
# Yang tidak boleh terbaca, menurut awalan nama modelnya.
HIDDEN = ('hr.', 'hcm.', 'crm.', 'sale.', 'pi.', 'purchase.', 'stock.', 'mrp.', 'project.', 'calendar.', 'clickerp.wa.', 'clickerp.omni.', 'clickerp.ai.', 'clickerp.approval.', 'clickerp.kpi.',
          'clickerp.insight', 'clickerp.sla.', 'clickerp.work', 'clickerp.refund.', 'clickerp.knowledge.', 'clickerp.studio.', 'resource.', 'clickerp.sales.', 'clickerp.quotation.', 'helpdesk.')


@tagged('post_install', '-at_install', 'clickerp_roles', 'clickerp_auditor')
class TestAuditor(TransactionCase):
    """Auditor membaca pembukuan tanpa bisa menulis apa pun, tanpa gaji dan data karyawan, dan aksesnya berakhir sendiri (AUD-02)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.today = cls.company._clickerp_local_day()
        cls.auditor = new_test_user(cls.env, 'auditor_uji', groups=ROLE, email='auditor_uji@example.com')
        cls.admin = new_test_user(cls.env, 'admin_uji', groups='base.group_system', email='admin_uji@example.com')
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Audit'})
        cls.employee = cls.env['hr.employee'].create({'name': 'Budi Rahasia'})
        cls.employee.work_contact_id = cls.employee.work_contact_id or cls.env['res.partner'].create({'name': 'Budi Rahasia'})
        A = cls.env['account.account']
        cls.wage = A.create({'name': 'Beban Gaji Uji', 'code': '699701', 'account_type': 'expense'})
        cls.owed = A.create({'name': 'Utang Gaji Uji', 'code': '299701', 'account_type': 'liability_payable', 'reconcile': True})
        cls.general = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.company.id)], limit=1)

    def _as(self, model):
        return self.env[model].with_user(self.auditor)

    def _entry(self, amount=1000, partner=None, name='Jurnal', post=True):
        partner = partner or self.customer
        move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': self.general.id, 'date': self.today, 'line_ids': [
            Command.create({'account_id': self.wage.id, 'debit': amount, 'name': name, 'partner_id': partner.id}), Command.create({'account_id': self.owed.id, 'credit': amount, 'name': name, 'partner_id': partner.id})]})
        if post:
            move.action_post()
        return move

    def test_change_log_without_staff_data(self):
        """Log Perubahan terbaca, tetapi catatan tentang karyawan tidak."""
        Log = self.env['clickerp.change.log']
        for model, name in (('res.partner', 'Pelanggan Audit'), ('hr.employee', 'Budi Rahasia')):
            Log._record('write', model, [{'document': name, 'summary': name}])
        found = self._as('clickerp.change.log').search([]).mapped('document')
        self.assertIn('Pelanggan Audit', found)
        self.assertNotIn('Budi Rahasia', found)
        self.assertTrue(self._as('clickerp.change.log').has_access('read'))
        with self.assertRaises(AccessError):
            self._as('clickerp.change.rule').search([('model', '=', 'product.pricelist')], limit=1).write({'active': False})

    def _invoice(self):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': self.today, 'invoice_line_ids': [
            Command.create({'name': 'Barang', 'quantity': 1, 'price_unit': 500, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def _payslip_entry(self, amount=7000):
        """Slip gaji beserta jurnalnya, seperti yang dibuat Penggajian: satu jurnal per karyawan dengan namanya."""
        move = self._entry(amount, self.employee.work_contact_id, 'Gaji Pokok - Budi Rahasia')
        struct = self.env['hr.payroll.structure'].search([], limit=1)
        slip = self.env['hr.payslip'].create({'employee_id': self.employee.id, 'date_from': date(2037, 1, 1), 'date_to': date(2037, 1, 31), 'struct_id': struct.id})
        slip.move_id = move
        self.env.flush_all()
        return move

    # ------------------------------------------------------------------ tidak menulis
    def test_nothing_can_be_written_anywhere(self):
        """Semua model yang ada, juga modul yang ditambahkan nanti."""
        writable, checked = [], 0
        for name in self.env.registry:
            model = self._as(name)
            if model._abstract or model._transient or name in OWN:
                continue
            checked += 1
            writable += [(name, operation) for operation in ('create', 'write', 'unlink') if model.has_access(operation)]
        self.assertGreater(checked, 500)
        self.assertEqual(writable, [])

    def test_only_the_books_are_readable(self):
        readable = {name for name in self.env.registry if not (self.env[name]._abstract or self.env[name]._transient) and self._as(name)._access_domain('read') not in (Domain.FALSE, NOTHING)}
        self.assertEqual({name for name in readable if name.startswith(HIDDEN)}, set())
        for name in ('hr.payslip', 'hr.employee', 'hr.employee.public', 'hcm.commission.entry', 'crm.lead', 'pi.inquiry', 'sale.order', 'project.task'):
            self.assertFalse(self._as(name).has_access('read'), name)
        for name in ('account.move', 'account.move.line', 'account.payment', 'account.asset', 'account.loan', 'account.loan.line', 'account.report', 'account.bank.statement.line', 'account.tax',
                     'clickerp.tax.withholding', 'clickerp.tax.vat.period', 'clickerp.documents.document', 'clickerp.closing', 'clickerp.budget', 'clickerp.bad.debt', 'res.partner'):
            self.assertIn(name, readable)
        # model bisnis baru sengaja menggagalkan tes ini sampai diputuskan boleh dibaca auditor atau tidak
        frame = ('ir.', 'res.', 'base.', 'bus.', 'web_tour.', 'mail.', 'discuss.', 'report.', 'digest.', 'iap.', 'auth', 'spreadsheet.', 'uom.', 'barcode.')
        self.assertEqual({name for name in readable if not name.startswith((*frame, 'account.', 'clickerp.tax.', 'clickerp.budget', 'clickerp.closing', 'clickerp.documents.', 'l10n_id_efaktur_coretax.', 'product.'))},
                         {'clearing.label', 'clickerp.bad.debt', 'clickerp.bank.import.batch', 'clickerp.followup.line', 'clickerp.petty.count', 'clickerp.guide.rule', 'portal.entry', 'website',
                          'clickerp.change.log', 'clickerp.change.seal', 'clickerp.change.rule'} & set(self.env.registry))

    def test_buttons_refuse_too(self):
        invoice, draft = self._invoice(), self._entry(post=False)
        for work in (lambda: invoice.with_user(self.auditor).button_draft(), lambda: draft.with_user(self.auditor).action_post(), lambda: invoice.with_user(self.auditor).write({'ref': 'x'}),
                     lambda: draft.with_user(self.auditor).unlink(), lambda: draft.with_user(self.auditor).copy(), lambda: invoice.with_user(self.auditor).message_post(body='halo'),
                     lambda: invoice.with_user(self.auditor).action_clickerp_bad_debt(), lambda: invoice.with_user(self.auditor)._reverse_moves(),
                     lambda: self._as('account.payment.register').with_context(active_model='account.move', active_ids=invoice.ids).create({}).action_create_payments(),
                     lambda: self._as('hr.expense').create({'name': 'x'}), lambda: self._as('clickerp.approval.request').create({'name': 'x'})):
            with self.assertRaises((AccessError, UserError)):
                work()
        with self.assertRaisesRegex(AccessError, 'hanya membaca'):
            self._as('account.move').create({'move_type': 'entry'})

    def test_own_settings_only(self):
        self.auditor.with_user(self.auditor).write({'lang': self.auditor.lang, 'tz': 'Asia/Jakarta'})
        for vals in ({'access_until': self.today + timedelta(days=700)}, {'group_ids': [Command.link(self.env.ref('base.group_system').id)]}):
            with self.assertRaises(AccessError):
                self.auditor.with_user(self.auditor).write(vals)
        for record in (self.admin, self.customer, self.admin.partner_id):
            with self.assertRaises(AccessError):
                record.with_user(self.auditor).write({'name': 'x'})
        for operation in ('create', 'unlink'):
            self.assertFalse(self._as('res.partner').has_access(operation))

    # ------------------------------------------------------------------ membaca pembukuan
    def test_screens_open(self):
        invoice, entry = self._invoice(), self._entry()
        for record in (invoice, entry):
            with Form(record.with_user(self.auditor)) as form:
                self.assertEqual(form.state, 'posted')
        self.assertIn(invoice, self._as('account.move').search([('partner_id', '=', self.customer.id)]))

    def _spec(self, model, arch):
        """Kolom yang diminta layar: semua field paling atas di tampilannya."""
        names = [node.get('name') for node in etree.fromstring(arch).xpath('//field[not(ancestor::field)]')]
        return {name: {} if not model._fields[name].relational or model._fields[name].type != 'many2one' else {'fields': {'display_name': {}}} for name in names if name in model._fields}

    def test_every_visible_menu_opens(self):
        self._invoice()
        self._entry()
        Menu, broken, opened = self.env['ir.ui.menu'].with_user(self.auditor), [], []
        for menu in Menu.browse(sorted(Menu._visible_menu_ids(False))).sudo():
            action = menu.action
            if not action or action._name != 'ir.actions.act_window':
                continue
            try:
                context = safe_eval(action.context or '{}', {'uid': self.auditor.id, 'active_id': False, 'active_ids': [], 'allowed_company_ids': self.company.ids})
                model = self._as(action.res_model).with_context(**context)
                views = [(view_id, kind) for view_id, kind in action.views if kind in ('list', 'kanban', 'form', 'pivot', 'graph')]
                for kind, view in model.get_views([(False, 'search'), *views])['views'].items():
                    if kind in ('list', 'kanban') and not model._transient:
                        found = model.web_search_read([], self._spec(model, view['arch']), limit=3)
                        if found['records'] and 'form' in dict((k, v) for v, k in views):
                            form = model.get_views([(dict((k, v) for v, k in views)['form'], 'form')])['views']['form']['arch']
                            model.browse(found['records'][0]['id']).web_read(self._spec(model, form))
                opened.append(menu.complete_name)
            except Exception as error:  # noqa: BLE001
                broken.append(f'{menu.complete_name}: {str(error)[:150]}')
        self.assertEqual(broken, [])
        self.assertGreater(len(opened), 15)

    def test_menu_covers_what_auditors_ask_for(self):
        shown = self.env['ir.ui.menu'].with_user(self.auditor)._visible_menu_ids(False)
        for xmlid in ('account.menu_action_move_journal_line_form', 'account.menu_action_move_out_invoice_type', 'account.menu_action_account_payments_receivable', 'clickerp_account_loan.menu_loan',
                      'clickerp_account_asset.menu_account_asset', 'clickerp_account_closing.menu_closing', 'clickerp_l10n_id_tax.menu_tax_vat_period', 'clickerp_l10n_id_tax.menu_tax_withholding',
                      'clickerp_account_followup.menu_bad_debt', 'clickerp_petty_cash.menu_petty_cash', 'clickerp_documents.menu_documents_root', 'clickerp_help.menu_root'):
            self.assertIn(self.env.ref(xmlid).id, shown, xmlid)

    def test_cash_forecast_is_an_internal_plan(self):
        """Rencana perusahaan, bukan pembukuan yang diperiksa."""
        self.assertNotIn(self.env.ref('clickerp_cash_forecast.menu_cash_forecast').id, self.env['ir.ui.menu'].with_user(self.auditor)._visible_menu_ids(False))
        for call in (lambda env: env['clickerp.cash.plan'].get_page(), lambda env: env['clickerp.forecast'].cashflow(4)):
            with self.assertRaises(AccessError):
                call(self.env(user=self.auditor))

    def test_summary_screen_loads(self):
        Dash = self.env['clickerp.dashboard'].with_user(self.auditor)
        views = {view['id'] for view in Dash.get_layout()['views']}
        self.assertLessEqual(views, {'finance', 'me'})
        for view in views:
            layout = Dash.get_layout(view)
            for code, result in Dash.get_data([{'code': code} for code in [*layout['kpis'], *layout['lists'], *layout['focus'], 'activity']])['widgets'].items():
                self.assertIn(result['status'], ('ok', 'empty'), f'{view}/{code}')

    def test_reports_open_and_export(self):
        for report in self.env['account.report'].search([('clickerp_key', '!=', False)]):
            with self.subTest(report=report.clickerp_key):
                self.assertTrue(report.with_user(self.auditor).clickerp_get_report({})['lines'] is not None)
        self.assertTrue(self.env['account.report'].with_user(self.auditor).clickerp_by_key('neraca').clickerp_export_xlsx({})['data'])

    def test_shared_document_is_readable(self):
        Doc = self.env['clickerp.documents.document']
        folder = self.env['clickerp.documents.folder'].create({'name': 'Rahasia Direksi', 'access_internal': 'none'})
        doc = Doc.create({'name': 'Rekening Koran', 'folder_id': folder.id})
        self.assertFalse(self._as(Doc._name).search([('id', '=', doc.id)]))
        self.env['clickerp.documents.permission'].create({'document_id': doc.id, 'partner_id': self.auditor.partner_id.id, 'role': 'view'})
        self.env.invalidate_all()
        self.assertEqual(self._as(Doc._name).search([('id', '=', doc.id)]), doc)

    # ------------------------------------------------------------------ gaji
    def test_salary_names_never_appear_but_the_total_does(self):
        ordinary, salary = self._entry(1000), self._payslip_entry(7000)
        reversal = salary._reverse_moves([{'date': self.today}])
        paid = self.env['account.payment'].create({'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': self.employee.work_contact_id.id, 'amount': 7000, 'date': self.today,
                                                   'journal_id': self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.company.id)], limit=1).id})
        self.env.flush_all()
        Move, Line = self._as('account.move'), self._as('account.move.line')
        self.assertEqual(Move.search([('id', 'in', (ordinary | salary | reversal).ids)]), ordinary)
        self.assertFalse(Line.search([('move_id', 'in', (salary | reversal).ids)]))
        self.assertFalse(self._as('account.payment').search([('id', '=', paid.id)]))
        for record, field in ((salary, 'ref'), (salary.line_ids[0], 'name'), (salary.line_ids[0], 'balance'), (paid, 'amount'), (self.employee, 'name')):
            with self.assertRaises(AccessError):
                record.with_user(self.auditor).read([field])
        accountant = new_test_user(self.env, 'akuntan_banding', groups='account.group_account_readonly')
        options = {'date_from': str(self.today), 'date_to': str(self.today)}
        Report = self.env['account.report']
        for key in ('neraca_saldo', 'buku_besar', 'laba_rugi', 'neraca'):
            seen, full = ({line['name']: [cell['raw'] for cell in line['columns']] for line in Report.with_user(user).clickerp_by_key(key).clickerp_get_report(options)['lines']} for user in (self.auditor, accountant))
            self.assertEqual(seen, full, f'{key} auditor harus sama dengan milik akuntan')
        ledger = Report.with_user(self.auditor).clickerp_by_key('buku_besar')
        line = next(l for l in ledger.clickerp_get_report(options)['lines'] if '699701' in l['name'])
        self.assertEqual(line['columns'][1]['raw'], 8000)
        rows = ledger.clickerp_unfold(options, line['unfold_token'])
        text = ' '.join(row['name'] for row in rows)
        self.assertNotIn('Budi', text)
        self.assertIn('Gaji dan karyawan (digabung)', text)
        self.assertEqual(rows[-1]['columns'][3]['raw'], line['columns'][3]['raw'], 'saldo berjalannya tetap berakhir di angka yang sama')
        for key in ('buku_besar_mitra', 'umur_hutang'):
            data = Report.with_user(self.auditor).clickerp_by_key(key).clickerp_get_report(options)['lines']
            other = Report.with_user(accountant).clickerp_by_key(key).clickerp_get_report(options)['lines']
            names = [row['name'] for row in data]
            self.assertNotIn('Budi Rahasia', ' '.join(names))
            self.assertIn('Budi Rahasia', ' '.join(row['name'] for row in other))
            self.assertIn('Gaji dan karyawan (digabung)', names)
            self.assertEqual(data[-1]['columns'][-1]['raw'], other[-1]['columns'][-1]['raw'])

    def test_employee_receipt_stays_visible(self):
        """Struk atas nama karyawan adalah bukti biaya, bukan gaji."""
        bill = self.env['account.move'].create({'move_type': 'in_receipt', 'partner_id': self.employee.work_contact_id.id, 'invoice_date': self.today, 'date': self.today,
                                                'invoice_line_ids': [Command.create({'name': 'Bensin', 'quantity': 1, 'price_unit': 100, 'tax_ids': [Command.clear()]})]})
        self.assertEqual(self._as('account.move').search([('id', '=', bill.id)]), bill)

    # ------------------------------------------------------------------ tanggal berakhir
    def test_date_is_always_filled(self):
        self.assertEqual(self.auditor.access_until, self.today + timedelta(days=90))
        self.env['ir.config_parameter'].set_int('clickerp_roles.auditor_access_days', 14)
        self.assertEqual(new_test_user(self.env, 'auditor_dua', groups=ROLE).access_until, self.today + timedelta(days=14))
        with self.assertRaises(ValidationError):
            self.auditor.access_until = False
        plain = new_test_user(self.env, 'staf_biasa', groups='base.group_user')
        self.assertFalse(plain.access_until)
        self.env.ref(ROLE).user_ids = [Command.link(plain.id)]
        self.assertTrue(plain.access_until)

    def test_not_combined_with_another_role(self):
        with self.assertRaisesRegex(ValidationError, 'tidak digabung'):
            self.auditor.group_ids = [Command.link(self.env.ref('clickerp_roles.role_accountant').id)]
        self.assertNotIn(self.env.ref(ROLE), self.env.ref('clickerp_roles.role_admin').all_implied_ids)

    def test_account_ends_by_itself(self):
        self.auditor.access_until = self.today
        self.env['res.users']._cron_access_until()
        self.assertTrue(self.auditor.active, 'hari terakhirnya masih berlaku')
        self.assertTrue(self.auditor._compute_session_token('sesi'))
        self.auditor.access_until = self.today - timedelta(days=1)
        self.assertFalse(self.auditor._compute_session_token('sesi'), 'sesi yang terbuka berhenti sebelum jadwal hariannya berjalan')
        self.env['res.users']._cron_access_until()
        self.assertFalse(self.auditor.active)

    def test_optional_for_other_accounts(self):
        temp = new_test_user(self.env, 'magang_uji', groups='base.group_user')
        temp.access_until = self.today - timedelta(days=1)
        self.env['res.users']._cron_access_until()
        self.assertFalse(temp.active)

    def test_last_administrator_is_never_locked_out(self):
        yesterday = self.today - timedelta(days=1)
        others = self.env['res.users']._access_administrators() - self.admin
        self.admin.access_until = yesterday
        self.assertTrue(self.admin._access_ended())
        others.write({'access_until': yesterday})
        self.assertFalse(self.admin._access_ended())
        self.env['res.users']._cron_access_until()
        self.assertTrue(self.admin.active and all(others.mapped('active')))

    def test_administrators_are_told_a_week_before(self):
        self.auditor.access_until = self.today + timedelta(days=8)
        told = lambda: self.env['mail.message'].search_count([('subject', 'like', self.auditor.name), ('subject', 'like', 'berakhir'), ('partner_ids', 'in', self.admin.partner_id.id)])  # noqa: E731
        self.env['res.users']._cron_access_until()
        self.assertEqual(told(), 0)
        self.auditor.access_until = self.today + timedelta(days=7)
        self.env['res.users']._cron_access_until()
        self.env['res.users']._cron_access_until()
        self.assertEqual(told(), 1, 'satu tanggal dikabarkan sekali saja')

    # ------------------------------------------------------------------ bukan karyawan atau petugas
    def test_not_an_employee_nor_an_officer(self):
        self.assertFalse(self.auditor.employee_ids)
        self.assertFalse(self.auditor.has_group('clickerp_roles.group_employee_self'))
        category = self.env['clickerp.approval.category'].create({'name': 'Uji'})
        with self.assertRaisesRegex(ValidationError, 'Auditor'):
            category.approver_ids = [Command.create({'user_id': self.auditor.id})]
        with self.assertRaisesRegex(ValidationError, 'Auditor'):
            self.customer.activity_schedule('mail.mail_activity_data_todo', user_id=self.auditor.id)

    def test_role_card(self):
        card = next(c for c in self.env['res.users']._default_view_group_hierarchy()['clickerp_roles'] if c['name'] == 'Auditor (hanya baca)')
        self.assertEqual((card['area'], bool(card['allow']), bool(card['deny'])), ('Keuangan', True, True))
        with Form(self.auditor.with_user(self.admin), view='base.view_users_form') as form:
            form.access_until = self.today + timedelta(days=30)
        self.assertEqual(self.auditor.access_until, self.today + timedelta(days=30))

    def test_menu_shows_the_books_only(self):
        menus = self.env['ir.ui.menu'].with_user(self.auditor).load_menus(False)
        top = {menus[i]['name'] for i in menus['root']['children']}
        roots = {menus[i]['xmlid'] for i in menus['root']['children']}
        self.assertIn('account.menu_finance', roots)
        self.assertFalse({x for x in roots if x.split('.')[0] in ('hr', 'crm', 'sale', 'purchase', 'stock', 'mrp', 'project', 'hr_holidays', 'hr_attendance', 'hr_expense', 'clickerp_payroll', 'clickerp_wa_hub',
                                                                  'clickerp_pi_core', 'clickerp_knowledge', 'clickerp_approvals', 'clickerp_performance', 'calendar')}, top)


@tagged('post_install', '-at_install', 'clickerp_roles', 'clickerp_auditor')
class TestAuditorSession(HttpCase):

    def test_open_session_stops_and_login_is_refused(self):
        user = new_test_user(self.env, 'auditor_sesi', groups=ROLE, password='auditor_sesi')
        self.authenticate('auditor_sesi', 'auditor_sesi')
        first = self.url_open('/web/session/get_session_info', json={'params': {}}).json()
        self.assertEqual(first['result']['uid'], user.id)
        for name in ('/web/webclient/load_menus', '/web'):
            self.assertEqual(self.url_open(name).status_code, 200)
        user.access_until = user._access_today() - timedelta(days=1)
        self.env.flush_all()
        again = self.url_open('/web/session/get_session_info', json={'params': {}}).json()
        self.assertIn('error', again)
        with self.assertRaises(AccessDenied), patch.object(type(self.env['res.users']), '_assert_can_auth', lambda *a, **k: self.env.cr.savepoint()):
            self.env['res.users'].authenticate({'type': 'password', 'login': 'auditor_sesi', 'password': 'auditor_sesi'}, {'interactive': False})
