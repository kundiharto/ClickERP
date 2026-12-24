"""ZF-018: parser kutipan pemasok berbasis aturan (tanpa AI) dengan keyakinan per nilai."""
from datetime import timedelta

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import SourcingCommon

TEKS = """PT Sumber Alat Jaya
No. Penawaran: SAJ/2027/015
Berlaku s/d 31 Januari 2027
Franco gudang kami, FOB Jakarta
Lead time 2 minggu
Garansi 1 tahun

1. Anemometer Testo 425 (P/N: 0560 4251) @ Rp 2.350.000, MOQ 5
2. Lux meter LX-10 USD 120.50 / unit, lead time 10 hari, garansi 6 bulan
3. Sarung sensor 75.000
Terima kasih"""


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestQuotationParse(SourcingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.ref('base.IDR').active = True

    def parse(self, text):
        return self.env['clickerp.smartfill.service'].parse_text('pi.quotation', text)

    def rows(self, text):
        return {r['cells']['description_supplier']['value']: r['cells'] for r in self.parse(text)['rows']}

    def test_price_below_one_is_not_multiplied(self):
        cells = self.parse('Baut M3 USD 0.125 / pcs')['rows'][0]['cells']
        self.assertEqual((cells['unit_price']['value'], cells['currency_code']['value']), (0.125, 'USD'))

    def test_header_values(self):
        fields_ = self.parse(TEKS)['fields']
        self.assertEqual(fields_['supplier_reference']['value'], 'SAJ/2027/015')
        self.assertEqual(fields_['valid_until_date']['value'], '2027-01-31')
        self.assertEqual(fields_['incoterm_id']['value'], self.env.ref('account.incoterm_FOB').id)
        self.assertNotIn('currency_id', fields_, 'dua mata uang dalam satu teks tidak ditebak')

    def test_free_text_rows(self):
        rows = self.rows(TEKS)
        self.assertEqual(len(rows), 3, rows.keys())
        testo = rows['Anemometer Testo 425']
        self.assertEqual(testo['supplier_sku']['value'], '0560 4251')
        self.assertEqual(testo['unit_price'], {'value': 2350000.0, 'source': 'rule', 'confidence': 'high'})
        self.assertEqual(testo['moq']['value'], 5.0)
        self.assertEqual(testo['lead_time_days']['value'], 14, 'lead time umum berlaku untuk baris tanpa angka sendiri')
        self.assertEqual(testo['warranty_months']['value'], 12)
        lux = rows['Lux meter LX-10']
        self.assertEqual((lux['unit_price']['value'], lux['lead_time_days']['value'], lux['warranty_months']['value']), (120.5, 10, 6))
        self.assertEqual(rows['Sarung sensor']['unit_price']['confidence'], 'low', 'angka tanpa penanda mata uang harus dicek')

    def test_table_with_header(self):
        rows = self.rows('Nama Barang\tKode\tQty\tHarga Satuan\tMOQ\tGaransi\n'
                         'Pompa air\tPA-1\t10\t1.500.000\t2\t24 bulan')
        cells = rows['Pompa air']
        self.assertEqual((cells['supplier_sku']['value'], cells['unit_price']['value'], cells['moq']['value'],
                          cells['warranty_months']['value']), ('PA-1', 1500000.0, 2.0, 24))
        self.assertNotIn('min_qty', cells, 'jumlah yang diminta bukan tingkat harga')

    def test_relative_validity_and_currency(self):
        fields_ = self.parse('Penawaran berlaku 30 hari\nValve 2" Rp 90.000')['fields']
        self.assertEqual(fields_['valid_until_date']['value'], str(self.today + timedelta(days=30)))
        self.assertEqual(fields_['valid_until_date']['confidence'], 'medium')
        self.assertEqual(fields_['currency_id']['value'], self.env.ref('base.IDR').id)

    def test_apply_creates_rows_once_and_matches_product(self):
        product = self.make_product('Anemometer Testo 425', pi_part_number='0560 4251')
        quotation = self.env['pi.supplier.quotation'].with_user(self.buyer).create(
            {'partner_id': self.supplier.id, 'valid_until_date': self.today + timedelta(days=30), 'currency_id': self.env.ref('base.IDR').id})
        parsed = self.parse('Anemometer Testo 425 (P/N: 0560 4251) @ Rp 2.350.000\nSarung sensor 75.000')
        payload = {'rows': parsed['rows'], 'source_text': 'teks asli'}
        out = quotation.smartfill_apply('pi.quotation', payload)
        self.assertEqual(out['created'], 2)
        line = quotation.line_ids.filtered(lambda l: l.supplier_sku == '0560 4251')
        self.assertEqual(line.product_tmpl_id, product)
        self.assertEqual(line.min_qty, 1.0)
        self.assertFalse(line.ai_suggested)
        other = quotation.line_ids - line
        self.assertEqual(other.zf_low_count, 1)
        self.assertEqual(quotation.smartfill_apply('pi.quotation', payload)['created'], 0, 'tempel ulang tidak menggandakan')
        self.assertEqual(len(quotation.line_ids), 2)
        other.unit_price = 80000.0
        self.assertFalse(other.zf_low_count, 'diubah manual → sorotan hilang')

    def test_apply_refuses_other_currency_and_verified_quotation(self):
        quotation = self.make_quotation(verify=False)
        rows = self.parse('Valve Rp 90.000')['rows']
        with self.assertRaisesRegex(UserError, 'mata uang'):
            quotation.smartfill_apply('pi.quotation', {'rows': rows})
        verified = self.make_quotation(partner=self.supplier2, verify=True)
        with self.assertRaises(UserError):
            verified.smartfill_apply('pi.quotation', {'rows': self.parse('Valve 90.000')['rows']})

    def test_ai_extraction_does_not_duplicate(self):
        quotation = self.make_quotation(verify=False)
        answer = {'lines': [{'deskripsi': 'Filter udara', 'harga': 12.0}]}
        with self.patch_ai(answer):
            for _i in range(2):
                self.env['pi.quotation.extract'].with_user(self.buyer).create(
                    {'quotation_id': quotation.id, 'source_text': 'Filter udara 12'}).action_extract()
        self.assertEqual(len(quotation.line_ids.filtered('ai_suggested')), 1)

    def patch_ai(self, answer):
        from unittest.mock import patch
        return patch.object(type(self.env['clickerp.ai.service']), 'ask_json', lambda *a, **k: answer)
