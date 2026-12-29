import io
from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tools import BinaryBytes
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_bank_import.models import parsers
from odoo.addons.clickerp_bank_import.models.parsers import ParseError, parse_amount, parse_file

CSV_ID = ('Tanggal;Keterangan;Debet;Kredit;Saldo\n'
          '05/01/2031;TRF DARI PT MAJU;0;1.500.000,00;1.500.000,00\n'
          '06/01/2031;BIAYA ADMIN;25.000,00;0;1.475.000,00\n')
CSV_BCA = 'Date,Description,Amount\n2031-02-01,"Setoran tunai","2,000,000.00 CR"\n2031-02-02,Bayar listrik,"350,000.00 DB"\n'
OFX = b"""OFXHEADER:100
<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM><ACCTID>123456</ACCTID></BANKACCTFROM>
<BANKTRANLIST>
<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20310301120000<TRNAMT>1000000.00<FITID>A1<NAME>PT Maju<MEMO>Pembayaran INV 1</STMTTRN>
<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20310302<TRNAMT>-250000.50<FITID>A2<NAME>Toko ATK<MEMO>Alat tulis</STMTTRN>
</BANKTRANLIST><LEDGERBAL><BALAMT>749999.50<DTASOF>20310302</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"""
QIF = b"!Type:Bank\nD03/04/2031\nT-120,000.00\nPToko Kopi\nMKopi kantor\n^\nD05/04/2031\nT500,000.00\nPPT Maju\nMTransfer\n^\n"
CAMT = b"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:camt.053.001.02"><BkToCstmrStmt><Stmt>
<Acct><Id><IBAN>ID12345678</IBAN></Id></Acct>
<Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp><Amt Ccy="IDR">100000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>
<Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="IDR">1100000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>
<Ntry><Amt Ccy="IDR">1200000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2031-05-02</Dt></BookgDt>
<NtryDtls><TxDtls><Refs><EndToEndId>E2E-1</EndToEndId></Refs><RltdPties><Dbtr><Nm>PT Maju</Nm></Dbtr></RltdPties>
<RmtInf><Ustrd>Pembayaran faktur 77</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>
<Ntry><Amt Ccy="IDR">200000.00</Amt><CdtDbtInd>DBIT</CdtDbtInd><BookgDt><Dt>2031-05-03</Dt></BookgDt>
<NtryDtls><TxDtls><RltdPties><Cdtr><Nm>Toko ATK</Nm></Cdtr></RltdPties><RmtInf><Ustrd>Beli ATK</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>
</Stmt></BkToCstmrStmt></Document>"""


@tagged('post_install', '-at_install', 'clickerp_bank_import')
class TestBankImport(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.Wiz = cls.env['clickerp.bank.import']

    def _wiz(self, content, filename='mutasi.csv', **kw):
        if isinstance(content, str):
            content = content.encode()
        return self.Wiz.create({'journal_id': self.journal.id, 'file': BinaryBytes(content, filename), 'filename': filename, **kw})

    # ------------------------------------------------------------------ angka & tanggal
    def test_parse_amount_variants(self):
        cases = {'1.234.567,89': 1234567.89, '1,234,567.89': 1234567.89, '(500)': -500.0, '500-': -500.0, '1.000,00 DB': -1000.0,
                 '2,000.00 CR': 2000.0, '-1.500': -1500.0, '1.500': 1500.0, '12,5': 12.5, '  ': 0.0, 'Rp 1.000': 1000.0}
        for text, expected in cases.items():
            self.assertAlmostEqual(parse_amount(text), expected, msg=text)
        self.assertAlmostEqual(parse_amount('1.234', ','), 1234.0)   # titik = ribuan bila desimal koma
        self.assertAlmostEqual(parse_amount('1,234', '.'), 1234.0)
        with self.assertRaises(ParseError):
            parse_amount('1.2.3x,,')

    def test_date_formats(self):
        self.assertEqual(parsers.parse_date('05/01/2031'), date(2031, 1, 5))   # DD/MM didahulukan
        self.assertEqual(parsers.parse_date('2031-01-05'), date(2031, 1, 5))
        self.assertEqual(parsers.parse_date('05/01/2031', '%m/%d/%Y'), date(2031, 5, 1))
        with self.assertRaises(ParseError):
            parsers.parse_date('bukan tanggal')

    # ------------------------------------------------------------------ format
    def test_csv_indonesian_headers_with_semicolon_and_comma_decimal(self):
        fmt, rows, _meta = parse_file(CSV_ID.encode(), 'a.csv')
        self.assertEqual(fmt, 'csv')
        self.assertEqual([(r['date'], r['amount']) for r in rows], [(date(2031, 1, 5), 1500000.0), (date(2031, 1, 6), -25000.0)])
        self.assertEqual(rows[0]['payment_ref'], 'TRF DARI PT MAJU')
        self.assertEqual(rows[1]['balance'], 1475000.0)

    def test_csv_amount_with_db_cr_suffix(self):
        _f, rows, _m = parse_file(CSV_BCA.encode(), 'b.csv')
        self.assertEqual([r['amount'] for r in rows], [2000000.0, -350000.0])

    def test_csv_manual_mapping_and_headerless(self):
        content = 'x;y;z\n2031-03-01;Gaji;-5000\n'.encode()
        _f, rows, _m = parse_file(content, 'm.csv', 'csv', {'col_date': 'x', 'col_label': 'y', 'col_amount': 'z'})
        self.assertEqual((rows[0]['payment_ref'], rows[0]['amount']), ('Gaji', -5000.0))
        _f, rows, _m = parse_file('2031-03-01;Gaji;-5000\n'.encode(), 'n.csv', 'csv',
                                  {'has_header': False, 'col_date': '1', 'col_label': '2', 'col_amount': '3', 'delimiter': ';'})
        self.assertEqual(rows[0]['amount'], -5000.0)
        with self.assertRaises(ParseError):
            parse_file(content, 'm.csv', 'csv', {'col_date': 'tidak_ada'})

    def test_xlsx(self):
        import openpyxl  # noqa: PLC0415
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Tanggal', 'Keterangan', 'Jumlah'])
        ws.append([date(2031, 6, 1), 'Penjualan tunai', 750000.5])
        ws.append([date(2031, 6, 2), 'Beli bensin', -80000])
        buf = io.BytesIO()
        wb.save(buf)
        fmt, rows, _m = parse_file(buf.getvalue(), 'k.xlsx')
        self.assertEqual(fmt, 'xlsx')
        self.assertEqual([r['amount'] for r in rows], [750000.5, -80000.0])
        self.assertEqual(rows[0]['date'], date(2031, 6, 1))

    def test_ofx_qif_camt(self):
        fmt, rows, meta = parse_file(OFX, 'a.ofx')
        self.assertEqual((fmt, len(rows), meta['balance_end']), ('ofx', 2, 749999.50))
        self.assertEqual((rows[1]['amount'], rows[1]['ref'], rows[0]['date']), (-250000.5, 'A2', date(2031, 3, 1)))
        fmt, rows, _m = parse_file(QIF, 'a.qif')
        self.assertEqual((fmt, [r['amount'] for r in rows]), ('qif', [-120000.0, 500000.0]))
        fmt, rows, meta = parse_file(CAMT, 'a.xml')
        self.assertEqual((fmt, len(rows), meta['balance_end'], meta['balance_start']), ('camt', 2, 1100000.0, 100000.0))
        self.assertEqual((rows[0]['amount'], rows[0]['partner_name'], rows[0]['payment_ref']), (1200000.0, 'PT Maju', 'Pembayaran faktur 77'))
        self.assertEqual((rows[1]['amount'], rows[1]['partner_name']), (-200000.0, 'Toko ATK'))

    def test_hostile_and_invalid_files(self):
        xxe = b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><Document><BkToCstmrStmt><Stmt><Ntry><AddtlNtryInf>&x;</AddtlNtryInf><Amt>1</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2031-01-01</Dt></BookgDt></Ntry></Stmt></BkToCstmrStmt></Document>'
        try:
            _f, rows, _m = parse_file(xxe, 'x.xml')
            self.assertNotIn('root:', rows[0]['payment_ref'])  # entitas eksternal tidak boleh diselesaikan
        except ParseError:
            pass
        for bad, name in ((b'', 'a.csv'), (b'<Document><x/></Document>', 'a.xml'), (b'sembarang teks', 'a.csv'), (b'PK\x03\x04rusak', 'a.xlsx'),
                          (b'OFXHEADER:100\n<OFX></OFX>', 'a.ofx')):
            with self.assertRaises(ParseError, msg=name):
                parse_file(bad, name)
        with self.assertRaises(ParseError):
            parse_file(b'x' * (parsers.MAX_BYTES + 1), 'big.csv')

    def test_format_autodetect(self):
        self.assertEqual(parsers.sniff_format(OFX), 'ofx')
        self.assertEqual(parsers.sniff_format(QIF), 'qif')
        self.assertEqual(parsers.sniff_format(CAMT), 'camt')
        self.assertEqual(parsers.sniff_format(b'a,b\n1,2'), 'csv')

    # ------------------------------------------------------------------ wizard & duplikat
    def test_import_creates_statement_and_lines_then_skips_duplicates(self):
        wiz = self._wiz(CSV_ID)
        wiz.action_test()
        self.assertIn('Baru: 2', wiz.result)
        action = wiz.action_import()
        columns = self.env['account.bank.statement.line'].get_view(action['views'][0][0], 'list')['arch']
        for name in ('date', 'payment_ref', 'amount'):
            self.assertIn(f'name="{name}"', columns)
        lines = self.env['account.bank.statement.line'].search(action['domain'])
        self.assertEqual(sorted(lines.mapped('amount')), [-25000.0, 1500000.0])
        self.assertEqual(lines[0].statement_id.reference, 'mutasi.csv')
        # impor ulang file yang sama: semuanya duplikat
        with self.assertRaises(UserError):
            self._wiz(CSV_ID).action_import()
        # file diperluas: hanya baris baru yang masuk
        extended = CSV_ID + '07/01/2031;SETORAN;0;300.000,00;1.775.000,00\n'
        wiz2 = self._wiz(extended)
        wiz2.action_test()
        self.assertIn('Baru: 1', wiz2.result)
        self.assertIn('Duplikat (akan dilewati): 2', wiz2.result)
        res = wiz2.action_import()
        self.assertEqual(len(self.env['account.bank.statement.line'].search(res['domain'])), 1)

    def test_identical_rows_in_same_file_are_both_kept(self):
        content = 'Date,Description,Amount\n2031-08-01,Parkir,-5000\n2031-08-01,Parkir,-5000\n'
        action = self._wiz(content).action_import()
        self.assertEqual(len(self.env['account.bank.statement.line'].search(action['domain'])), 2)
        with self.assertRaises(UserError):
            self._wiz(content).action_import()

    def test_partner_matching_by_name_and_bank_account(self):
        p1 = self.env['res.partner'].create({'name': 'PT Maju Unik'})
        p2 = self.env['res.partner'].create({'name': 'Pemilik Rekening'})
        self.env['res.partner.bank'].create({'account_number': '9988-77', 'partner_id': p2.id})
        content = 'Date,Description,Amount,Partner,Account Number\n2031-09-01,Bayar A,100,PT Maju Unik,\n2031-09-02,Bayar B,200,Tidak Dikenal,998877\n'
        action = self._wiz(content).action_import()
        lines = self.env['account.bank.statement.line'].search(action['domain'], order='date')
        self.assertEqual([l.partner_id for l in lines], [p1, p2])

    def test_ofx_import_sets_ending_balance(self):
        action = self._wiz(OFX, 'a.ofx').action_import()
        st = self.env['account.bank.statement.line'].search(action['domain']).statement_id
        self.assertAlmostEqual(st.balance_end_real, 749999.50)

    def test_duplicate_columns_have_indonesian_titles(self):
        titles = {name: info['string'] for name, info in self.env['clickerp.bank.duplicate.line'].fields_get(attributes=['string']).items()}
        self.assertEqual([titles[name] for name in ('selected', 'group_no', 'date', 'payment_ref', 'amount', 'is_reconciled')],
                         ['Pilih', 'Grup', 'Tanggal', 'Keterangan', 'Jumlah', 'Sudah Direkonsiliasi'])

    def test_duplicate_finder_and_delete(self):
        St = self.env['account.bank.statement.line']
        mk = lambda ref: St.create({'journal_id': self.journal.id, 'date': date(2031, 10, 1), 'payment_ref': ref, 'amount': 123.0})  # noqa: E731
        a, b, c = mk('dup 1'), mk('dup 2'), mk('dup 3')
        wiz = self.env['clickerp.bank.duplicate'].create({'journal_id': self.journal.id, 'date_from': date(2031, 10, 1)})
        wiz.action_find()
        mine = wiz.line_ids.filtered(lambda l: l.statement_line_id in (a | b | c))
        self.assertEqual(len(mine), 3)
        self.assertEqual(len(mine.filtered('selected')), 2)        # yang pertama dipertahankan
        wiz.action_delete_selected()
        self.assertEqual(len((a | b | c).exists()), 1)
        with self.assertRaises(UserError):
            wiz.line_ids.write({'selected': False})
            wiz.action_delete_selected()

    def test_users_without_accounting_rights_cannot_import(self):
        user = self.env['res.users'].create({'name': 'Biasa', 'login': 'biasa_bi', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.env['clickerp.bank.import'].with_user(user).create({'journal_id': self.journal.id})

    def test_journal_button_opens_wizard(self):
        action = self.journal.action_clickerp_import_file()
        self.assertEqual((action['res_model'], action['context']['default_journal_id']), ('clickerp.bank.import', self.journal.id))
