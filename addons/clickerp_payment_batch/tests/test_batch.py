from datetime import date

from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

D = date(2033, 3, 10)


@tagged('post_install', '-at_install', 'clickerp_payment_batch')
class TestBatch(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.cust = [cls.env['res.partner'].create({'name': f'Pelanggan Batch {i}'}) for i in range(2)]
        cls.vend = [cls.env['res.partner'].create({'name': f'Pemasok Batch {i}'}) for i in range(2)]
        cls.env['res.partner.bank'].create([{'account_number': f'5550001{i}', 'partner_id': v.id, 'bank_name': 'Bank Uji'} for i, v in enumerate(cls.vend)])
        cls.journal.bank_account_id = cls.env['res.partner.bank'].create({'account_number': '9990001234', 'partner_id': cls.env.company.partner_id.id,
                                                                          'bank_name': 'Bank Uji', 'bank_bic': 'BUJIIDJA'})

    def _inv(self, partner, amount, move_type='out_invoice'):
        m = self.env['account.move'].create({'move_type': move_type, 'partner_id': partner.id, 'invoice_date': D, 'invoice_date_due': D, 'date': D,
                                             'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': amount, 'tax_ids': [(5,)]})]})
        m.action_post()
        return m

    def _pay(self, inv, amount=None):
        wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create(
            {'payment_date': D, 'amount': amount or inv.amount_total, 'journal_id': self.journal.id})
        return wiz._create_payments()

    def _inbound(self):
        return self._pay(self._inv(self.cust[0], 1000000)) | self._pay(self._inv(self.cust[1], 500000))

    def _outbound(self):
        return self._pay(self._inv(self.vend[0], 300000, 'in_invoice')) | self._pay(self._inv(self.vend[1], 200000, 'in_invoice'))

    # ------------------------------------------------------------------ pembuatan & validasi
    def test_create_from_payments_and_validate(self):
        pays = self._inbound()
        self.assertEqual(set(pays.mapped('is_matched')), {False})              # belum dicocokkan dengan transaksi bank
        act = pays.action_clickerp_create_batch()
        batch = self.env['account.batch.payment'].browse(act['res_id'])
        self.assertEqual((batch.batch_type, batch.payment_count, batch.amount, batch.state), ('inbound', 2, 1500000.0, 'draft'))
        self.assertRegex(batch.name, r'^BATCH/\d{4}/\d{4}$')
        batch.validate_batch()
        self.assertEqual(batch.state, 'sent')
        self.assertEqual(pays.mapped('batch_payment_id'), batch)
        with self.assertRaises(UserError):
            batch.validate_batch()                                   # sudah divalidasi
        with self.assertRaises(UserError):
            batch.write({'payment_ids': [(5, 0, 0)]})                # tak dapat diubah setelah validasi
        batch.action_reset_draft()
        self.assertEqual(batch.state, 'draft')

    def test_rules_same_journal_type_method(self):
        mixed = self._inbound()[:1] | self._outbound()[:1]
        with self.assertRaises(UserError):
            mixed.action_clickerp_create_batch()
        with self.assertRaises(UserError):
            self.env['account.payment'].browse().action_clickerp_create_batch()
        pays = self._inbound()
        pays.action_clickerp_create_batch()
        with self.assertRaises(UserError):
            pays.action_clickerp_create_batch()                      # sudah di dalam batch
        batch = self.env['account.batch.payment'].create({'batch_type': 'outbound', 'journal_id': self.journal.id,
                                                          'payment_method_line_id': pays[0].payment_method_line_id.id})
        with self.assertRaises(UserError):
            batch.validate_batch()                                   # kosong

    def test_unposted_payment_blocks_validation(self):
        pays = self._inbound()
        batch = self.env['account.batch.payment'].create({'batch_type': 'inbound', 'journal_id': self.journal.id,
                                                          'payment_method_line_id': pays[0].payment_method_line_id.id, 'payment_ids': [(6, 0, pays.ids)]})
        pays[0].action_draft()
        self.assertEqual(pays[0].state, 'draft')
        with self.assertRaises(UserError):
            batch.validate_batch()

    # ------------------------------------------------------------------ file bank
    def test_outbound_pain001_and_csv(self):
        pays = self._outbound()
        batch = self.env['account.batch.payment'].browse(pays.action_clickerp_create_batch()['res_id'])
        self.assertEqual((batch.batch_type, batch.amount), ('outbound', -500000.0))
        batch.validate_batch()
        self.assertEqual(batch.export_filename.rsplit('.', 1)[1], 'xml')
        root = etree.fromstring(batch.export_file.content)
        ns = {'p': 'urn:iso:std:iso:20022:tech:xsd:pain.001.001.09'}
        self.assertEqual(root.findtext('.//p:GrpHdr/p:NbOfTxs', namespaces=ns), '2')
        self.assertEqual(root.findtext('.//p:GrpHdr/p:CtrlSum', namespaces=ns), '500000.00')
        self.assertEqual(root.findtext('.//p:DbtrAcct/p:Id/p:Othr/p:Id', namespaces=ns), '9990001234')
        self.assertEqual(root.findtext('.//p:DbtrAgt/p:FinInstnId/p:BICFI', namespaces=ns), 'BUJIIDJA')
        self.assertEqual(sorted(x.text for x in root.findall('.//p:CdtTrfTxInf/p:CdtrAcct/p:Id/p:Othr/p:Id', ns)), ['55500010', '55500011'])
        batch.export_format = 'csv'
        batch.action_generate_file()
        self.assertTrue(batch.export_filename.endswith('.csv'))
        self.assertIn('Pemasok Batch 0', batch.export_file.content.decode())

    def test_file_errors(self):
        no_bank = self._pay(self._inv(self.env['res.partner'].create({'name': 'Tanpa Rekening'}), 100000, 'in_invoice'))
        b = self.env['account.batch.payment'].browse(no_bank.action_clickerp_create_batch()['res_id'])
        with self.assertRaises(UserError):
            b.validate_batch()                                       # penerima tanpa rekening bank
        inbound = self.env['account.batch.payment'].browse(self._inbound().action_clickerp_create_batch()['res_id'])
        with self.assertRaises(UserError):
            inbound.action_generate_file()                           # file bank hanya untuk batch keluar

    def _batch_without_account(self, name, export_format):
        """Satu penerima punya rekening, satu lagi belum."""
        partner = self.env['res.partner'].create({'name': name})
        pays = self._pay(self._inv(self.vend[0], 300000, 'in_invoice')) | self._pay(self._inv(partner, 100000, 'in_invoice'))
        batch = self.env['account.batch.payment'].browse(pays.action_clickerp_create_batch()['res_id'])
        batch.export_format = export_format
        return batch, partner, pays.filtered(lambda p: p.partner_id == partner)

    def _account(self, partner, number):
        return self.env['res.partner.bank'].create({'account_number': number, 'partner_id': partner.id, 'bank_name': 'Bank Uji'})

    def test_file_with_an_empty_account_is_refused_by_name(self):
        for export_format in ('csv', 'pain'):
            batch = self._batch_without_account('Pemasok Tanpa Rekening', export_format)[0]
            with self.assertRaisesRegex(UserError, 'Pemasok Tanpa Rekening') as error, self.cr.savepoint():
                batch.validate_batch()
            self.assertNotIn('Pemasok Batch 0', str(error.exception))
            batch.invalidate_recordset()
            self.assertEqual((batch.state, bool(batch.export_file)), ('draft', False))

    def test_account_added_to_the_contact_is_used_right_away(self):
        batch, partner, payment = self._batch_without_account('Pemasok Baru', 'csv')
        account = self._account(partner, '77700011')
        batch.validate_batch()
        self.assertEqual(payment.partner_bank_id, account)
        self.assertIn('77700011', batch.export_file.content.decode())

    def test_two_accounts_are_never_guessed(self):
        batch, partner, payment = self._batch_without_account('Pemasok Dua Rekening', 'csv')
        self._account(partner, '77700021')
        account = self._account(partner, '77700022')
        with self.assertRaisesRegex(UserError, 'Pemasok Dua Rekening'), self.cr.savepoint():
            batch.validate_batch()
        payment.partner_bank_id = account
        batch.validate_batch()
        self.assertIn('77700022', batch.export_file.content.decode())

    # ------------------------------------------------------------------ jangan sampai terbayar dua kali
    def _sent(self, pays=None):
        batch = self.env['account.batch.payment'].browse((pays or self._outbound()).action_clickerp_create_batch()['res_id'])
        batch.validate_batch()
        return batch

    def _user(self, *groups):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': groups[-1], 'login': groups[-1],
            'group_ids': [(6, 0, [self.env.ref(g).id for g in ('base.group_user', 'account.group_account_user', *groups)])]})

    def _reset(self, batch, user=None, reason='Rekening penerima salah', confirmed=True):
        batch = batch.with_user(user or self._user('account.group_account_manager'))
        wizard = batch.env['account.batch.payment.reset'].browse(batch.action_reset_draft()['res_id'])
        wizard.write({'reason': reason, 'not_processed': confirmed})
        return wizard.action_confirm()

    def _msg_id(self, batch):
        return etree.fromstring(batch.export_file.content).findtext('.//{*}GrpHdr/{*}MsgId')

    def test_sent_batch_returns_to_draft_only_with_a_reason(self):
        batch, manager = self._sent(), self._user('account.group_account_manager')
        batch.with_user(manager).action_reset_draft()
        self.assertEqual(batch.state, 'sent', 'jendelanya dibuka dulu')
        with self.assertRaisesRegex(UserError, 'alasan'):
            self._reset(batch, manager, reason='  ')
        with self.assertRaisesRegex(UserError, 'belum memproses'):
            self._reset(batch, manager, confirmed=False)
        self.assertEqual(batch.state, 'sent')
        self._reset(batch, manager, reason='Bank menolak filenya')
        self.assertEqual(batch.state, 'draft')
        note = batch.message_ids.filtered(lambda m: 'Bank menolak filenya' in (m.body or ''))
        self.assertEqual(note.author_id, manager.partner_id)
        self.assertIn(batch.export_filename or 'BATCH', note.body)

    def test_accountant_asks_the_finance_manager(self):
        batch = self._sent()
        with self.assertRaisesRegex(UserError, 'Administrator'):
            batch.with_user(self._user('account.group_account_user')).action_reset_draft()
        self.assertEqual(batch.state, 'sent')

    def test_second_export_has_its_own_version(self):
        batch = self._sent()
        first, number = batch.export_filename, self._msg_id(batch)
        self.assertNotIn('-v', first)
        batch.action_generate_file()
        self.assertEqual((batch.export_filename, self._msg_id(batch)), (first, number), 'isi sama tetap satu nomor, supaya bank bisa menolak kiriman kedua')
        self._reset(batch)
        self.assertFalse(batch.export_file, 'file lama tidak boleh terunggah lagi')
        batch.validate_batch()
        self.assertEqual(batch.export_filename, first.replace('.xml', '-v2.xml'))
        self.assertEqual(self._msg_id(batch), f'{number}-V2')
        self.assertTrue(batch.message_ids.filtered(lambda m: '-v2.xml' in (m.body or '')))

    def test_changed_content_is_not_exported_again_silently(self):
        batch = self._sent()
        payment = batch.payment_ids[0]
        payment.partner_bank_id = self.env['res.partner.bank'].create({'account_number': '777888', 'partner_id': payment.partner_id.id})
        with self.assertRaisesRegex(UserError, 'berubah'):
            batch.action_generate_file()

    def test_journal_that_pays_without_bank_lines_is_not_held(self):
        """Jurnal yang memakai akun banknya langsung selalu bertanda cocok, padahal belum ada mutasinya. Batch gaji dibuat dengan cara ini."""
        method = self.journal.outbound_payment_method_line_ids[:1]
        method.payment_account_id = self.journal.default_account_id
        pays = self._outbound()
        self.assertTrue(all(pays.mapped('is_matched')))
        batch = self.env['account.batch.payment'].create({'batch_type': 'outbound', 'journal_id': self.journal.id, 'payment_method_line_id': method.id,
                                                          'payment_ids': [(6, 0, pays.ids)]})
        batch.validate_batch()
        self.assertTrue(batch.export_file)

    def test_payments_already_at_the_bank_cannot_go_back(self):
        batch = self._sent()
        payment = batch.payment_ids[0]
        line = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'x', 'amount': -payment.amount})
        aml = payment.move_id.line_ids.filtered(lambda l: l.account_id == payment.outstanding_account_id)
        line.clickerp_reconcile(matches=[{'aml_id': aml.id}])
        self.assertTrue(payment.is_matched)
        self.assertEqual(batch.state, 'sent')
        with self.assertRaisesRegex(UserError, 'mutasi bank'):
            self._reset(batch)

    def test_sent_batch_has_no_side_door(self):
        batch = self._sent()
        payments, manager = batch.payment_ids, self._user('account.group_account_manager')
        mine = batch.with_user(manager)
        with self.assertRaises(UserError):
            mine.unlink()
        with self.assertRaises(UserError):
            mine.write({'state': 'draft'})
        with self.assertRaises(UserError):
            payments[0].with_user(manager).batch_payment_id = False
        with self.assertRaises(UserError):
            self.env['account.batch.payment'].with_user(manager).create({
                'batch_type': 'outbound', 'journal_id': batch.journal_id.id, 'payment_method_line_id': batch.payment_method_line_id.id,
                'payment_ids': [(6, 0, payments.ids)]})
        self.assertEqual((batch.state, batch.payment_ids), ('sent', payments))
        self._reset(batch, manager)
        with self.assertRaisesRegex(UserError, 'riwayat'):
            mine.unlink()
        mine.write({'payment_ids': [(3, payments[0].id)]})
        self.assertEqual(batch.payment_ids, payments[1:])

    def test_accountant_still_does_the_daily_round_alone(self):
        """Dari pembayaran sampai cocok dengan mutasi, tanpa Administrator. Tes lain berjalan sebagai superuser, yang tidak dijaga."""
        accountant = self._user('account.group_account_user')
        payments = self._outbound().with_user(accountant)
        batch = payments.env['account.batch.payment'].browse(payments.action_clickerp_create_batch()['res_id'])
        batch.validate_batch()
        batch.action_generate_file()
        self.assertEqual((batch.state, batch.export_version), ('sent', 1))
        line = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'x', 'amount': batch.amount})
        self.assertTrue(line.with_user(accountant).clickerp_reconcile_batch(batch.id)['is_reconciled'])
        self.assertEqual(batch.state, 'reconciled')

    def test_accountant_undoes_an_incoming_batch_without_a_window(self):
        pays = self._inbound()
        accountant = self._user('account.group_account_user')
        batch = self.env['account.batch.payment'].with_user(accountant).browse(pays.action_clickerp_create_batch()['res_id'])
        batch.validate_batch()
        batch.action_reset_draft()
        self.assertEqual(batch.state, 'draft')

    def test_payment_in_a_bank_file_is_not_cancelled_by_anyone(self):
        payment = self._sent().payment_ids[0]
        accountant, manager = self._user('account.group_account_user'), self._user('account.group_account_manager')
        for method in ('action_draft', 'action_cancel'):
            with self.assertRaisesRegex(UserError, 'file bank'):
                getattr(payment.with_user(accountant), method)()
        payment.with_user(manager).action_cancel()      # bank menolak satu pembayaran saja
        self.assertEqual(payment.state, 'canceled')

    def test_draft_batch_can_still_be_deleted(self):
        batch = self.env['account.batch.payment'].browse(self._outbound().action_clickerp_create_batch()['res_id'])
        batch.with_user(self._user('account.group_account_user')).unlink()
        self.assertFalse(batch.exists())

    def test_batch_from_before_the_update_counts_as_the_first_version(self):
        batch = self._sent()
        batch.sudo().write({'export_key': False, 'export_version': 0})
        self._reset(batch)
        batch.validate_batch()
        self.assertTrue(batch.export_filename.endswith('-v2.xml'))

    # ------------------------------------------------------------------ mata uang
    def _dollar_payment(self):
        dollar = self.env['res.currency'].with_context(active_test=False).search([('name', '=', 'USD')])
        dollar.active = True
        if dollar == self.env.company.currency_id:
            dollar = self.env['res.currency'].with_context(active_test=False).search([('name', '=', 'EUR')])
            dollar.active = True
        self.env['res.currency.rate'].create({'currency_id': dollar.id, 'name': D, 'rate': 0.5, 'company_id': self.env.company.id})
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.vend[0].id, 'invoice_date': D, 'date': D, 'currency_id': dollar.id,
            'invoice_line_ids': [(0, 0, {'name': 'x', 'quantity': 1, 'price_unit': 100, 'tax_ids': [(5,)]})]})
        bill.action_post()
        return self.env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create(
            {'payment_date': D, 'amount': 100, 'currency_id': dollar.id, 'journal_id': self.journal.id})._create_payments()

    def test_mixed_currencies_are_refused_by_name(self):
        rupiah, dollar = self._outbound(), self._dollar_payment()
        with self.assertRaisesRegex(UserError, dollar.name.replace('/', '.')):
            (rupiah | dollar).action_clickerp_create_batch()
        batch = self.env['account.batch.payment'].browse(rupiah.action_clickerp_create_batch()['res_id'])
        with self.assertRaisesRegex(UserError, 'mata uang'):
            batch.payment_ids = [(4, dollar.id)]

    def test_foreign_batch_shows_its_own_currency(self):
        dollar = self._dollar_payment()
        batch = self._sent(dollar)
        self.assertEqual((batch.currency_id, batch.amount), (dollar.currency_id, -100.0))
        root = etree.fromstring(batch.export_file.content)
        self.assertEqual(root.findtext('.//{*}DbtrAcct/{*}Ccy'), (self.journal.currency_id or self.env.company.currency_id).name)
        self.assertEqual(root.find('.//{*}InstdAmt').get('Ccy'), dollar.currency_id.name)
        same_number = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'x', 'amount': -100})
        self.assertEqual(same_number.clickerp_batches(), [], '100 rupiah bukan 100 dolar')
        with self.assertRaises(UserError):
            same_number.clickerp_reconcile_batch(batch.id)

    # ------------------------------------------------------------------ rekonsiliasi per batch
    def test_reconcile_whole_batch_with_one_bank_line(self):
        pays = self._inbound()
        batch = self.env['account.batch.payment'].browse(pays.action_clickerp_create_batch()['res_id'])
        batch.validate_batch()
        St = self.env['account.bank.statement.line']
        st = St.create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'SETORAN BATCH', 'amount': 1500000})
        cand = st.clickerp_batches()
        self.assertEqual([c['id'] for c in cand], [batch.id])
        wrong = St.create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'lain', 'amount': 1400000})
        self.assertEqual(wrong.clickerp_batches(), [])
        with self.assertRaises(UserError):
            wrong.clickerp_reconcile_batch(batch.id)
        info = st.clickerp_reconcile_batch(batch.id)
        self.assertTrue(info['is_reconciled'])
        self.assertEqual(batch.state, 'reconciled')
        self.assertEqual(set(pays.mapped('is_matched')), {True})

    def test_outbound_batch_reconciles_with_negative_line(self):
        pays = self._outbound()
        batch = self.env['account.batch.payment'].browse(pays.action_clickerp_create_batch()['res_id'])
        batch.validate_batch()
        st = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'BI-FAST BATCH', 'amount': -500000})
        self.assertTrue(st.clickerp_reconcile_batch(batch.id)['is_reconciled'])
        self.assertEqual(batch.state, 'reconciled')

    def test_unvalidated_batch_cannot_be_reconciled(self):
        pays = self._inbound()
        batch = self.env['account.batch.payment'].browse(pays.action_clickerp_create_batch()['res_id'])
        st = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': 'x', 'amount': 1500000})
        with self.assertRaises(UserError):
            st.clickerp_reconcile_batch(batch.id)

    # ------------------------------------------------------------------ cetak & akses
    def test_print_report(self):
        batch = self.env['account.batch.payment'].browse(self._inbound().action_clickerp_create_batch()['res_id'])
        act = batch.action_print()
        if act['type'] == 'ir.actions.act_window':      # pertama kali: Odoo meminta tata letak dokumen diatur dulu
            self.assertEqual(act['res_model'], 'base.document.layout')
            self.env.company.external_report_layout_id = self.env.ref('web.external_layout_standard')
            act = batch.action_print()
        self.assertEqual(act['type'], 'ir.actions.report')
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_payment_batch.report_batch', batch.ids)[0]
        self.assertIn(batch.name, html.decode() if isinstance(html, bytes) else html)

    def test_user_without_accounting_rights_denied(self):
        user = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_pb', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['account.batch.payment'].with_user(user).search([])

    def test_batches_ranked_with_reason(self):
        """Beberapa batch berjumlah sama: yang nomornya tertulis di mutasi berada di atas dan bertanda yakin (ZF-026)."""
        a = self.env['account.batch.payment'].browse(self._inbound().action_clickerp_create_batch()['res_id'])
        b = self.env['account.batch.payment'].browse(self._inbound().action_clickerp_create_batch()['res_id'])
        (a | b).validate_batch()
        st = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': D, 'payment_ref': f'TRSF {b.name}', 'amount': a.amount})
        got = st.clickerp_batches()
        self.assertEqual([x['id'] for x in got], [b.id, a.id])
        self.assertEqual([x['confidence'] for x in got], ['high', 'low'])
        self.assertIn('Nomor', got[0]['why'])
        st.payment_ref = 'TRSF'
        self.assertEqual({x['confidence'] for x in st.clickerp_batches()}, {'low'})
