import hashlib
from datetime import date

import psycopg2

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools import BinaryBytes, mute_logger

from odoo.addons.clickerp_bank_import.models.parsers import parse_file

CSV = ('Tanggal;Tanggal Valuta;Keterangan;Kredit;Debet;Nama;No Rekening;Referensi\n'
       '05/01/2032;06/01/2032;TRF MASUK;1.500.000,00;0;PT Pengirim Uji;123-456-7890;FT320001\n'
       '07/01/2032;;BIAYA ADMIN;0;5.000,00;;;\n')
OFX = """OFXHEADER:100
<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM><ACCTID>777</ACCTID></BANKACCTFROM><BANKTRANLIST>
%s</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"""
TRN = '<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>%s<TRNAMT>%s<FITID>%s<NAME>%s<MEMO>%s</STMTTRN>\n'
CAMT = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:camt.053.001.02"><BkToCstmrStmt><Stmt><Acct><Id><Othr><Id>777</Id></Othr></Id></Acct>
<Ntry><Amt Ccy="IDR">900000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2032-05-02</Dt></BookgDt><ValDt><Dt>2032-05-03</Dt></ValDt>
<AcctSvcrRef>SVC-1</AcctSvcrRef><NtryDtls><TxDtls><Refs><EndToEndId>NOTPROVIDED</EndToEndId></Refs>
<RltdPties><Dbtr><Nm>PT Pengirim Uji</Nm></Dbtr><DbtrAcct><Id><Othr><Id>5551234</Id></Othr></Id></DbtrAcct></RltdPties></TxDtls></NtryDtls></Ntry>
<Ntry><Amt Ccy="IDR">300000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><BookgDt><Dt>2032-05-02</Dt></BookgDt><AcctSvcrRef>SVC-2</AcctSvcrRef>
<NtryDtls><TxDtls><RltdPties><Dbtr><Nm>PT Satu</Nm></Dbtr></RltdPties></TxDtls><TxDtls><RltdPties><Dbtr><Nm>PT Dua</Nm></Dbtr></RltdPties></TxDtls></NtryDtls></Ntry>
</Stmt></BkToCstmrStmt></Document>"""


@tagged('post_install', '-at_install', 'clickerp_bank_import')
class TestSourceData(TransactionCase):
    """Data asal dari bank tersimpan apa adanya, supaya pemilik uangnya bisa ditelusuri dan mutasi yang sama tidak masuk dua kali."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Line = cls.env['account.bank.statement.line']
        cls.journal = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)

    def _wiz(self, text, filename='mutasi.csv', **values):
        return self.env['clickerp.bank.import'].create({'journal_id': self.journal.id, 'file': BinaryBytes(text.encode(), filename), 'filename': filename, **values})

    def _import(self, text, filename='mutasi.csv', **values):
        return self.Line.search(self._wiz(text, filename, **values).action_import()['domain'], order='date, id')

    # ------------------------------------------------------------------ yang disimpan
    def test_sender_reference_and_dates_are_kept(self):
        line, fee = self._import(CSV)
        self.assertEqual((line.account_number, line.sanitized_account_number, line.partner_name), ('123-456-7890', '1234567890', 'PT Pengirim Uji'))
        self.assertEqual((line.clickerp_bank_ref, line.date, line.clickerp_value_date), ('FT320001', date(2032, 1, 5), date(2032, 1, 6)))
        self.assertEqual((fee.account_number, fee.clickerp_bank_ref, fee.clickerp_value_date), (False, False, False), 'yang tidak ada di berkas tetap kosong')

    def test_raw_row_is_kept(self):
        line = self._import(CSV)[0]
        raw = line.transaction_details['raw']
        self.assertEqual((raw['Kredit'], raw['No Rekening'], raw['Tanggal Valuta']), ('1.500.000,00', '123-456-7890', '06/01/2032'))
        ofx = self._import(OFX % TRN % ('20320301', '1000.00', 'A1', 'PT Pengirim', 'Bayar'), 'a.ofx')
        self.assertEqual((ofx.transaction_details['raw']['FITID'], ofx.transaction_details['raw']['MEMO']), ('A1', 'Bayar'))

    def test_unreadable_value_date_does_not_stop_the_import(self):
        line = self._import('Tanggal;Tanggal Valuta;Keterangan;Jumlah\n05/01/2032;lihat catatan;Setoran;1000\n')
        self.assertFalse(line.clickerp_value_date)
        self.assertEqual(line.transaction_details['raw']['Tanggal Valuta'], 'lihat catatan')

    def test_camt_account_and_combined_entry(self):
        rows = parse_file(CAMT.encode(), 'a.xml')[1]
        self.assertEqual((rows[0]['account_number'], rows[0]['value_date'], rows[0]['external_id'], rows[0]['ref']), ('5551234', date(2032, 5, 3), 'SVC-1', 'SVC-1'))
        self.assertEqual((rows[1]['partner_name'], rows[1]['account_number']), (None, None), 'gabungan beberapa pengirim: tidak ada satu nama yang benar')
        self.assertEqual((rows[0]['raw']['Amt'], rows[1]['raw']['NtryDtls/TxDtls/RltdPties/Dbtr/Nm']), ('900000.00', 'PT Satu | PT Dua'), 'rinciannya tetap ada di baris asli')

    def test_fingerprints_of_earlier_imports_still_match(self):
        """Sidik memakai nilai seperti dibaca versi lama. Bila berubah, mutasi lama masuk lagi saat berkasnya diimpor ulang."""
        wiz = self._wiz(CAMT, 'a.xml')
        rows = parse_file(CAMT.encode(), 'a.xml')[1]
        old = [(date(2032, 5, 2), '900000.0000', 'NOTPROVIDED', 'NOTPROVIDED', 'PT Pengirim Uji'), (date(2032, 5, 2), '300000.0000', 'SVC-2', 'SVC-2', 'PT Satu')]
        expected = [hashlib.sha1(f'{self.journal.id}|{"|".join(map(str, row))}|1'.encode()).hexdigest() for row in old]
        self.assertEqual(wiz._fingerprints(rows), expected)

    # ------------------------------------------------------------------ rekening sendiri bukan rekening pengirim
    def test_own_account_is_not_the_sender(self):
        self.journal.bank_account_id = self.env['res.partner.bank'].create({'account_number': '777-000', 'partner_id': self.env.company.partner_id.id})
        text = 'Tanggal;Keterangan;Jumlah;No Rekening\n05/02/2032;Masuk A;1000;777000\n06/02/2032;Masuk B;2000;888111\n'
        own, other = self._import(text)
        self.assertEqual((own.account_number, own.partner_id, other.account_number), (False, self.env['res.partner'], '888111'))

    def test_same_account_on_money_in_and_out_is_our_own(self):
        text = 'Tanggal;Keterangan;Jumlah;No Rekening\n05/02/2032;Masuk;1000;424242\n06/02/2032;Keluar;-500;424242\n'
        self.assertEqual(self._import(text).mapped('account_number'), [False, False])

    # ------------------------------------------------------------------ batch impor
    def test_batch_remembers_the_file(self):
        lines = self._import(CSV)
        batch = lines.clickerp_import_batch_id
        self.assertEqual((batch.filename, batch.file_format, batch.new_count, batch.duplicate_count), ('mutasi.csv', 'csv', 2, 0))
        self.assertEqual((batch.file_hash, batch.journal_id, batch.company_id, batch.line_ids), (hashlib.sha256(CSV.encode()).hexdigest(), self.journal, self.journal.company_id, lines))
        more = self._import(CSV + '08/01/2032;;SETORAN;10.000,00;0;;;\n').clickerp_import_batch_id
        self.assertEqual((more.new_count, more.duplicate_count), (1, 2))

    def test_batch_is_written_by_the_system_only(self):
        user = new_test_user(self.env, 'impor_uji', 'base.group_user,account.group_account_user')
        action = self._wiz(CSV).with_user(user).action_import()
        batch = self.Line.search(action['domain']).clickerp_import_batch_id
        self.assertEqual(batch.create_uid, user)
        for call in (lambda: batch.with_user(user).write({'filename': 'lain.csv'}), lambda: batch.with_user(user).unlink(),
                     lambda: batch.with_user(user).copy()):
            with self.assertRaises(AccessError):
                call()
        self.assertEqual(batch.with_user(user).action_open_lines()['domain'], [('clickerp_import_batch_id', '=', batch.id)])

    def test_source_data_cannot_be_edited(self):
        user = new_test_user(self.env, 'impor_ubah', 'base.group_user,account.group_account_user')
        line = self._import(CSV)[0].with_user(user)
        for values in ({'clickerp_bank_ref': 'X'}, {'transaction_details': {}}, {'clickerp_import_id': False}):
            with self.assertRaisesRegex(UserError, 'tidak dapat diubah'):
                line.write(values)
        line.partner_id = self.env['res.partner'].create({'name': 'Pemilik Uji'})      # pekerjaan sehari-hari tetap jalan
        manual = self.Line.with_user(user).create({'journal_id': self.journal.id, 'date': line.date, 'payment_ref': 'manual', 'amount': 1})
        manual.clickerp_bank_ref = 'dicatat tangan'

    # ------------------------------------------------------------------ tidak masuk dua kali
    def test_bank_id_catches_a_reworded_line(self):
        self._import(OFX % TRN % ('20320301', '1000.00', 'A1', 'PT Pengirim', 'Bayar'), 'a.ofx')
        with self.assertRaisesRegex(UserError, 'sudah pernah diimpor'):
            self._import(OFX % TRN % ('20320301', '1000.00', 'A1', 'PT Pengirim Uji Tbk', 'Bayar faktur 1'), 'b.ofx')

    def test_sloppy_bank_ids_never_drop_money(self):
        """Ada bank yang memakai satu ID untuk banyak transaksi. Uangnya tetap masuk semua, hanya ID-nya yang tidak dipercaya."""
        rows = TRN % ('20320401', '1000.00', 'X', 'A', 'Satu') + TRN % ('20320401', '1000.00', 'X', 'B', 'Dua')
        lines = self._import(OFX % rows, 'a.ofx')
        self.assertEqual((len(lines), lines.mapped('clickerp_external_id')), (2, [False, False]))
        self._import(OFX % TRN % ('20320402', '1000.00', 'Y', 'A', 'Tiga'), 'b.ofx')
        other = self._import(OFX % TRN % ('20320403', '2500.00', 'Y', 'A', 'Empat'), 'c.ofx')
        self.assertEqual((len(other), other.clickerp_external_id), (1, False), 'ID sama tetapi nilainya lain: transaksi lain')

    def test_database_refuses_the_same_line_twice(self):
        line = self._import(CSV)[0]
        with mute_logger('odoo.db', 'odoo.sql_db'), self.assertRaises(psycopg2.errors.UniqueViolation), self.cr.savepoint():
            self.Line.create({'journal_id': self.journal.id, 'date': line.date, 'payment_ref': 'kembar', 'amount': 1, 'clickerp_import_id': line.clickerp_import_id})
            self.env.flush_all()
        self.Line.create([{'journal_id': self.journal.id, 'date': line.date, 'payment_ref': 'manual', 'amount': 1}] * 2)     # mutasi manual tidak punya ID
        self.env.flush_all()
