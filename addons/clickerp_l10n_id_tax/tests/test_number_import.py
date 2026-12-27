import io
from datetime import date

from openpyxl import Workbook

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from ..models.number_import import parse_amount, parse_date
from .test_tax import TestIdTax as Fixture

HEADER = ['NPWP Pembeli / Identitas lainnya', 'Nama Pembeli', 'Kode Transaksi', 'Nomor Faktur Pajak', 'Tanggal Faktur Pajak', 'Status Faktur',
          'Harga Jual/Penggantian/DPP', 'DPP Nilai Lain/DPP', 'PPN', 'Referensi']


@tagged('post_install', '-at_install', 'clickerp_l10n_id_tax')
class TestNumberImport(Fixture):
    """Berkas buatan sendiri yang meniru daftar Coretax; berkas asli belum pernah dicoba."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tax_user = new_test_user(cls.env, 'pajak_impor', 'base.group_user,clickerp_l10n_id_tax.group_tax_user', email='pajak_impor@example.com')
        cls.day = date(2030, 3, 10)

    def number(self, index):
        return '0400250%010d' % index

    def row(self, invoice, index, **over):
        values = {'npwp': '0987654321098765', 'number': self.number(index), 'date': '10/03/2030', 'status': 'APPROVED', 'dpp': invoice.amount_untaxed if invoice else 1000000,
                  'reference': invoice.name if invoice else '', **over}
        base = values['dpp']
        return [values['npwp'], 'Pelanggan Uji', '04', values['number'], values['date'], values['status'], base, base * 11 / 12, values.get('ppn', base * 0.11), values['reference']]

    def book(self, rows, header=HEADER, title=None):
        book = Workbook()
        for row in ([title] if title else []) + [header] + rows:
            book.active.append(row)
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()

    def start(self, rows, kind='invoice', name='pajak_keluaran.xlsx', user=None, **kw):
        wizard = self.env['clickerp.tax.number.import.start'].with_user(user or self.tax_user).create(
            {'kind': kind, 'filename': name, 'file': BinaryBytes(self.book(rows, **kw))})
        return self.env['clickerp.tax.number.import'].with_user(user or self.tax_user).browse(wizard.action_read()['res_id'])

    def invoices(self, count, start=1):
        return [self._invoice(1_000_000.0 * i, self.day, taxes=self.tax_sale) for i in range(start, start + count)]

    # ------------------------------------------------------------------ alur lengkap
    def test_01_twenty_rows(self):
        moves = self.invoices(17)
        moves[14].clickerp_fp_number = self.number(15)        # sudah terisi dengan nomor yang sama
        moves[15].clickerp_fp_number = self.number(999)       # sudah terisi dengan nomor lain
        rows = [self.row(m, i) for i, m in enumerate(moves[:10], 1)]                       # 10 cocok persis
        rows += [self.row(moves[10], 11, dpp=99), self.row(moves[11], 12, npwp='0111111111111111')]   # nilai / NPWP berbeda
        rows += [self.row(moves[12], 13), self.row(moves[13], 13)]                          # nomor ganda
        rows += [self.row(moves[14], 15), self.row(moves[15], 16)]
        rows += [self.row(moves[16], 17, status='CANCELED'), self.row(None, 18, reference='INV/TIDAK/ADA', dpp=5)]
        rows += [self.row(moves[0], 1), self.row(moves[16], 20, number='12345')]            # berulang, nomor rusak
        self.assertEqual(len(rows), 20)
        record = self.start(rows)
        self.assertFalse(record.missing_columns)
        states = record.line_ids.mapped('state')
        self.assertEqual(states, ['ready'] * 10 + ['check'] * 4 + ['filled', 'conflict', 'skipped', 'missing', 'skipped', 'skipped'])
        self.assertEqual(record.line_ids.filtered('selected'), record.line_ids[:10], 'hanya yang pasti yang dicentang')
        self.assertFalse(any(m.clickerp_fp_number for m in moves[:10]), 'mencocokkan belum mengubah apa pun')
        self.assertIn('DPP di berkas', record.line_ids[10].note)
        self.assertIn('NPWP berbeda', record.line_ids[11].note)

        record.action_apply()
        self.assertEqual([m.clickerp_fp_number for m in moves[:10]], [self.number(i) for i in range(1, 11)])
        self.assertEqual(moves[0].clickerp_fp_date, self.day)
        self.assertFalse(any(m.clickerp_fp_number for m in moves[10:14] + moves[16:]))
        self.assertEqual(moves[15].clickerp_fp_number, self.number(999))
        self.assertTrue(any('pajak_keluaran.xlsx' in str(msg.body) for msg in moves[0].message_ids))

        # Impor kedua dengan berkas yang sama tidak mengubah apa pun
        again = record._start('invoice', record.name, record.file.content)
        self.assertIn('sudah diproses', again.earlier_note)
        self.assertFalse(again.selected_count)
        self.assertEqual(again.line_ids[:10].mapped('state'), ['filled'] * 10)
        with self.assertRaises(UserError):
            again.action_apply()

        record.action_undo()
        self.assertFalse(any(m.clickerp_fp_number or m.clickerp_fp_date for m in moves[:10]))
        self.assertEqual(moves[14].clickerp_fp_number, self.number(15), 'yang bukan diisi impor ini dibiarkan')

    def test_02_columns_are_chosen_once(self):
        move = self.invoices(1)[0]
        header = ['Kol A', 'Nama', 'Kode', 'Kol D', 'Kol E', 'Kol F', 'Kol G', 'Kol H', 'Kol I', 'Kol J']
        record = self.start([self.row(move, 1)], header=header)
        self.assertTrue(record.missing_columns)
        self.assertFalse(record.line_ids)
        for column, role in ((3, 'number'), (6, 'dpp'), (9, 'reference')):
            record.column_ids[column].role = role
        record.action_reread()
        self.assertEqual(record.line_ids.state, 'ready')
        record.column_ids[8].role = 'dpp'
        with self.assertRaisesRegex(UserError, 'Satu peran'):
            record.action_reread()
        self.assertEqual(self.start([self.row(move, 2)], header=header).line_ids.state, 'ready', 'pilihan kolomnya diingat')

    def test_03_title_rows_and_csv(self):
        move = self.invoices(1)[0]
        self.assertEqual(self.start([self.row(move, 1)], title=['Daftar Pajak Keluaran']).line_ids.state, 'ready')
        text = 'Nomor Faktur Pajak;Referensi;DPP;PPN\n%s;%s;1.000.000,00;110.000\n' % (self.number(5), move.name)
        record = self.env['clickerp.tax.number.import'].with_user(self.tax_user)._start('invoice', 'a.csv', text.encode())
        self.assertEqual((record.line_ids.state, record.line_ids.dpp, record.line_ids.tax), ('ready', 1_000_000, 110_000))

    def test_04_without_reference(self):
        single = self._invoice(7_000_000.0, self.day, taxes=self.tax_sale)
        for _i in range(2):
            self._invoice(8_000_000.0, self.day, taxes=self.tax_sale)
        record = self.start([self.row(single, 1, reference=''), self.row(None, 2, dpp=8_000_000)])
        self.assertEqual((record.line_ids[0].state, record.line_ids[0].move_id, record.line_ids[0].selected), ('check', single, False))
        self.assertEqual((record.line_ids[1].state, record.line_ids[1].move_id.id), ('missing', False))
        self.assertIn('2 dokumen', record.line_ids[1].note)

    def test_05_bad_choices_are_refused(self):
        first, second = self.invoices(2)
        record = self.start([self.row(first, 1), self.row(second, 2, dpp=5)])
        record.line_ids[1].write({'move_id': first.id, 'selected': True})
        with self.assertRaisesRegex(UserError, 'dipakai dua kali'):
            record.action_apply()
        self.assertFalse(first.clickerp_fp_number)
        record.line_ids[1].selected = False
        first.clickerp_fp_number = self.number(77)   # diisi orang lain sementara jendela terbuka
        with self.assertRaisesRegex(UserError, 'sudah punya nomor'):
            record.action_apply()
        self.assertEqual(first.clickerp_fp_number, self.number(77))

    def test_06_vat_period_follows(self):
        move = self.invoices(1)[0]
        period = self.env['clickerp.tax.vat.period'].create({'year': 2030, 'month': '3'})
        period.action_compute()
        self.assertIn('kosong', period.line_ids.issue)
        record = self.start([self.row(move, 1)])
        record.action_apply()
        self.assertEqual(period.line_ids.fp_number, self.number(1))
        self.assertFalse(period.line_ids.issue)
        period.state = 'closed'
        with self.assertRaisesRegex(UserError, 'ditutup'):
            record.action_undo()

    def test_10_date_in_a_closed_period_is_not_ticked(self):
        move = self.invoices(1)[0]
        self.env['clickerp.tax.vat.period'].create({'year': 2030, 'month': '2'}).action_close()
        record = self.start([self.row(move, 1, date='28/02/2030')])
        self.assertEqual((record.line_ids.state, record.line_ids.selected), ('check', False))
        self.assertIn('Masa PPN 02/2030', record.line_ids.note)
        record.line_ids.selected = True
        with self.assertRaisesRegex(UserError, 'baris 2.*Masa PPN 02/2030'):
            record.action_apply()
        self.assertFalse(move.clickerp_fp_number)

    def test_07_withholding_numbers(self):
        self._bill(self.v_npwp, [(1_000_000.0, self.o('pph23_jasa_teknik'))])
        wh = self.env['clickerp.tax.withholding'].search([('partner_id', '=', self.v_npwp.id)], limit=1)
        wh.action_issue()
        header = ['Nomor Bukti Potong', 'NPWP yang Dipotong', 'Tanggal Pemotongan', 'Dasar Pengenaan Pajak', 'PPh', 'Nomor Dokumen Referensi']
        record = self.start([['2600XYZ12', wh.partner_npwp, '10/03/2030', wh.dpp, wh.amount, wh.name]], kind='withholding', header=header)
        self.assertEqual((record.line_ids.state, record.line_ids.withholding_id), ('ready', wh))
        record.action_apply()
        self.assertEqual(wh.coretax_number, '2600XYZ12')

    def test_08_access_and_history(self):
        move = self.invoices(1)[0]
        record = self.start([self.row(move, 1)])
        clerk = new_test_user(self.env, 'pajak_bukan', 'base.group_user', email='pajak_bukan@example.com')
        with self.assertRaises(AccessError):
            record.with_user(clerk).action_apply()
        record.action_apply()
        with self.assertRaisesRegex(UserError, 'riwayat'):
            record.unlink()

    def test_09_parsing(self):
        for text, native, expected in (('1.234.567,89', False, 1234567.89), ('1,234,567.89', False, 1234567.89), ('Rp 1.000', False, 1000), ('1000000.0', True, 1000000),
                                       ('1234.567', True, 1234.567), ('110000', False, 110000), ('-5,5', False, -5.5), ('abc', False, None), ('', False, None)):
            self.assertEqual(parse_amount(text, native), expected, text)
        self.assertEqual({parse_date(t) for t in ('2030-03-10 00:00:00', '10/03/2030', '10-03-2030', '2030-03-10')}, {self.day})
        self.assertFalse(parse_date('besok'))


for _name in [n for n in dir(Fixture) if n.startswith('test_') and n not in vars(TestNumberImport)]:
    setattr(TestNumberImport, _name, None)   # tes milik kelas dasarnya tidak diulang
