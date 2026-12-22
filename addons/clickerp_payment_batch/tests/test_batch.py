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
