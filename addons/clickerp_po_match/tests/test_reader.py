from odoo.tests import BaseCase, tagged

from odoo.addons.clickerp_po_match.lib.reader import candidates, read_rows, read_text, settle, similarity


@tagged('post_install', '-at_install')
class TestReader(BaseCase):
    def test_numbers_are_settled_by_their_product(self):
        self.assertEqual(settle('2', '15.125', '30.250')[:3], (2, 15125, 30250))
        self.assertEqual(settle('2.5', '1000.0', '2500.0')[:3], (2.5, 1000, 2500))
        self.assertEqual(settle('3', 'Rp 1.250.000,-', 'Rp 3.750.000,-'), (3, 1250000, 3750000, True))
        self.assertEqual(settle('2', '1,250.50', '2,501.00'), (2, 1250.5, 2501, True))
        self.assertFalse(settle('2', '100.000', '150.000')[3])
        self.assertEqual(candidates('5000000.0')[0], 5000000)
        self.assertEqual(candidates('-'), [])

    def test_table_with_letterhead(self):
        data = read_rows([
            ['PT Contoh Pembeli', '', '', '', '', ''], ['PURCHASE ORDER', '', '', '', '', ''], ['No. PO : 045/PO-CP/XII/2026', '', '', '', '', ''],
            ['No', 'Nama Barang', 'Qty', 'Satuan', 'Harga Satuan (Rp)', 'Total'],
            ['1', 'Anemometer AX-20', '2', 'unit', '5000000', '10000000'], ['', 'lengkap dengan koper', '', '', '', ''],
            ['2', 'Kabel sensor', '10', 'pcs', '150000', '1500000'],
            ['', 'Sub Total', '', '', '', '11500000'], ['', 'PPN 11%', '', '', '', '1265000'], ['', 'Grand Total', '', '', '', '12765000'],
            ['', 'Mengetahui', '', '', '', '']])
        self.assertEqual((data['number'], data['total']), ('045/PO-CP/XII/2026', 12765000))
        self.assertEqual([(l['qty'], l['uom'], l['price'], l['sure']) for l in data['lines']], [(2, 'unit', 5000000, True), (10, 'pcs', 150000, True)])
        self.assertIn('koper', data['lines'][0]['name'])

    def test_pdf_text(self):
        data = read_text('PT Contoh Pembeli\nJl. Mawar 12 Bandung 40111\nPurchase Order No. PO-2026-0099\nTanggal 12 12 2026\n'
                         '1 Anemometer AX-20 2 unit 5.000.000 10.000.000\n2. Kabel sensor 5 m 10 pcs Rp150.000 Rp1.500.000\n'
                         'Total 11.500.000\nPPN 1.265.000\nGrand Total 12.765.000\n')
        self.assertEqual((data['number'], data['total']), ('PO-2026-0099', 12765000))
        self.assertEqual([(l['name'], l['qty'], l['price']) for l in data['lines']],
                         [('Anemometer AX-20', 2, 5000000), ('Kabel sensor 5 m', 10, 150000)])

    def test_plain_list_and_nothing(self):
        self.assertEqual([(l['qty'], l['price']) for l in read_text('Anemometer AX-20 2 unit\nKabel sensor 10 pcs')['lines']], [(2, 0), (10, 0)])
        self.assertEqual(read_text('')['lines'], [])

    def test_different_model_is_never_the_same(self):
        self.assertEqual(similarity('Anemometer AX-20', 'Digital Anemometer AX-20 0-60 m/s'), 1.0)
        self.assertEqual(similarity('Anemometer AX20', 'Anemometer AX30'), 0.0)
        self.assertEqual(similarity('kode ANG-001 alat angin', 'Anemometer', 'ANG-001'), 1.0)
