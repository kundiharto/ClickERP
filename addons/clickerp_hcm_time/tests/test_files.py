from datetime import date, datetime

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..lib import holidays as H
from ..lib import punches as P
from ..lib.geo import distance


@tagged('post_install', '-at_install')
class TestFiles(BaseCase):

    def problem(self, data, code):
        with self.assertRaises(P.FileProblem) as caught:
            P.read(data)
        self.assertEqual(caught.exception.code, code)

    def test_layouts(self):
        want = [datetime(2026, 4, 3, 7, 58)]
        for text in ('PIN;Waktu\n7;03/04/2026 07:58', 'NIK,Tanggal,Jam\n7,2026-04-03,07.58', '\ufeffNo. ID\tDate/Time\n7\t3-4-26 7:58:00 AM'.replace('Date/Time', 'Datetime').replace('No. ID', 'No ID'),
                     'Kode|Tanggal|Masuk|Keluar\n7|03/04/2026|07:58|'):
            self.assertEqual(P.read(text.encode())[0][1:], ('7', want, None), text)
        self.assertEqual(P.read('Kode;Tanggal;Masuk;Keluar\n7;03/04/2026;22:00;06:00'.encode())[0][2], [datetime(2026, 4, 3, 22), datetime(2026, 4, 4, 6)])
        self.assertEqual(P.read('PIN;Waktu\n7;03/04/2026 07:58'.encode('utf-16'), 'mdy')[0][2], [datetime(2026, 3, 4, 7, 58)])

    def test_bad_files(self):
        self.problem(b'', 'empty')
        self.problem(b'PIN;Waktu\n', 'empty')
        self.problem(b'Nama;Alamat\nA;B', 'columns')
        self.problem(b'PK\x03\x04isi', 'encoding')
        self.problem(b'x' * (P.MAX_BYTES + 1), 'too_big')
        self.problem(b'PIN;Waktu\n' + b'7;03/04/2026 07:58\n' * (P.MAX_ROWS + 1), 'too_many')

    def test_bad_rows_do_not_stop_the_file(self):
        rows = P.read('PIN;Waktu\n=1+1;03/04/2026 07:58\n;03/04/2026 07:58\n7;31/02/2026 07:58\n7;03/04/2026 25:00\n7;03/04/2026 07:58'.encode())
        self.assertEqual([r[3].code if r[3] else None for r in rows], ['formula', 'code', 'date', 'time', None])
        self.assertEqual([r[0] for r in rows], [2, 3, 4, 5, 6])

    def test_formulas_are_neutral_in_the_report(self):
        for value in ('=1+1', '+62', '-3', '@a', '\tx'):
            self.assertEqual(P.safe_cell(value), "'" + value)
        self.assertEqual((P.safe_cell('Budi'), P.safe_cell(None), P.safe_cell(0)), ('Budi', '', '0'))

    def test_group(self):
        d = lambda day, h, m=0: datetime(2026, 4, day, h, m)
        days = P.group([d(3, 8), d(3, 8, 2), d(3, 17), d(4, 1, 30), d(4, 4)], cutoff=4, gap=5)
        self.assertEqual(days, {date(2026, 4, 3): [d(3, 8), d(3, 17), d(4, 1, 30)], date(2026, 4, 4): [d(4, 4)]})

    def test_holiday_lines(self):
        found, unread = H.read('Selasa, 17 Agustus 2027 Hari Kemerdekaan\n24 dan 26 Desember 2027: Cuti Bersama Natal\n10-12 Maret 2027 Libur Uji\n2028-01-01; Tahun Baru\n01/05/2027 Hari Buruh\nbukan tanggal\n31 Februari 2027 Salah')
        self.assertEqual([(d.isoformat(), k) for d, _n, k in found], [('2027-03-10', 'national'), ('2027-03-11', 'national'), ('2027-03-12', 'national'), ('2027-05-01', 'national'), ('2027-08-17', 'national'),
                                                                     ('2027-12-24', 'joint'), ('2027-12-26', 'joint'), ('2028-01-01', 'national')])
        self.assertEqual(unread, ['bukan tanggal', '31 Februari 2027 Salah'])

    def test_distance(self):
        self.assertAlmostEqual(distance(0, 0, 0, 0.001), 111.19, delta=0.5)
