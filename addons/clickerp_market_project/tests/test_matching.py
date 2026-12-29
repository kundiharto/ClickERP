from odoo.tests import BaseCase, tagged

from ..lib.matching import number_key, prepare, score


@tagged('post_install', '-at_install', 'clickerp_market_project')
class TestMatching(BaseCase):
    """Hitungan murni, tanpa database."""

    def project(self, **vals):
        name = vals.pop('name', 'Pengadaan Alat Laboratorium Dinas LH Kota Bandung')
        return {'number': '', 'name': name, 'names': [name], 'end_user': 'Dinas Lingkungan Hidup Bandung', 'city': 'Kota Bandung', 'year': 2026, 'need': 'spektrofotometer, pH meter, oven laboratorium', 'parties': set(), **vals}

    def level(self, text, project=None, **ask):
        return score(prepare(project or self.project()), {'text': text, 'need': '', 'number': '', 'partner': False, **ask})[0]

    def test_same_number_wins(self):
        project = self.project(number=number_key('LPSE/12.345-A'))
        self.assertEqual(self.level('mohon harga untuk tender lpse 12345 a', project), 'exact')
        self.assertEqual(self.level('tender 2027 nomor LPSE-12345-A', project, place='Bogor'), 'exact')
        self.assertEqual(number_key('A-1'), '')

    def test_short_numbers_are_not_phones_or_dates(self):
        self.assertIsNone(self.level('hubungi 0812-3456-789', self.project(number='12345')))
        self.assertIsNone(self.level('kirim 12 Des 2026, 10 unit kabel', self.project(number=number_key('2026/1'))))
        self.assertIsNone(self.level('hubungi 0812-3456-7890', self.project(number='12345678')))
        self.assertEqual(self.level('nomor 1234.5678', self.project(number='12345678')), 'exact')

    def test_real_request_from_a_contractor(self):
        text = 'Kami menang di Dinas Lingkungan Hidup Bandung, butuh spektrofotometer dan pH meter'
        self.assertEqual(self.level(text), 'high')
        self.assertEqual(self.level(text, place='RSUD, Bandung'), 'high')
        self.assertEqual(self.level(text, place='Jakarta'), 'possible', 'lokasi bebas hanya menurunkan')
        self.assertEqual(self.level(text + ', dikirim 5 Januari 2027'), 'possible', 'tanggal kirim bukan tahun anggaran')

    def test_another_city_year_or_lot_is_another_project(self):
        text = 'alat laboratorium dinas lingkungan hidup, spektrofotometer, pH meter, oven laboratorium'
        self.assertIsNone(self.level(text, city='Kota Bogor'))
        self.assertIsNone(self.level(text, city='Bandung', year=2027))
        project = self.project(name='Alat Laboratorium Dinas LH Bandung lot 1')
        self.assertIsNone(self.level(text + ' lot 2 bandung', project))
        self.assertTrue(self.level(text + ' tahap 2 bandung', project), 'tahap bukan lot')

    def test_another_institution_is_another_project(self):
        project = self.project(name='Alat Laboratorium RSUD Harapan', end_user='RSUD Harapan Jaya')
        text = 'Alat Laboratorium RSUD Bandung spektrofotometer, pH meter, oven laboratorium'
        self.assertIsNone(self.level(text, project, end_user='RSUD Contoh Sejahtera'))
        self.assertTrue(self.level(text, project, end_user='RSUD Harapan Jaya Bandung'))

    def test_a_similar_product_alone_says_nothing(self):
        self.assertIsNone(self.level('butuh pH meter 2 unit untuk pabrik kami di Surabaya'))
        self.assertIsNone(self.level('alat laboratorium untuk sekolah di Bandung'))

    def test_known_party_still_needs_a_reason(self):
        project = self.project(parties={77})
        self.assertIsNone(self.level('Dinas Lingkungan Hidup Bandung minta kabel data', project, partner=77))
        self.assertEqual(self.level('minta penawaran spektrofotometer dan pH meter', project, partner=77), 'high')
        self.assertIsNone(self.level('minta penawaran spektrofotometer dan pH meter', project, partner=78))
