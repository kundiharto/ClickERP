import base64
import json

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_smartfill.models import parsers
from odoo.addons.clickerp_smartfill.models.service import PROFILES


@tagged('post_install', '-at_install', 'clickerp_smartfill')
class TestParsers(TransactionCase):

    def rows(self, text):
        return {r['name']['value']: r for r in parsers.parse_request_lines(text)}

    def test_contract_shape(self):
        res = parsers.hasil(5, 'rule', 'high')
        self.assertEqual(set(res), {'value', 'source', 'confidence'})
        with self.assertRaises(ValueError):
            parsers.hasil(1, 'guess', 'high')
        with self.assertRaises(ValueError):
            parsers.hasil(1, 'rule', 'sure')

    def test_whatsapp_lines(self):
        rows = self.rows("Selamat siang pak,\nMohon penawaran:\n1. Anemometer 0-60 m/s IP65 x 5 pcs\n- Pompa air 2 unit\n3 set Kabel NYYHY 3x2.5\nTerima kasih")
        self.assertIn('Anemometer 0-60 m/s IP65', rows)
        a = rows['Anemometer 0-60 m/s IP65']
        self.assertEqual((a['qty']['value'], a['qty']['confidence'], a['uom_text']['value']), (5.0, 'high', 'pcs'))
        self.assertEqual(rows['Pompa air']['qty']['value'], 2.0)
        self.assertNotIn('Selamat siang pak,', rows)

    def test_size_is_not_quantity(self):
        """Ukuran barang (20 liter) bukan jumlah bila baris yang sama sudah menyebut jumlah barangnya."""
        for text, name, qty, uom in (
                ('2 unit Dehumidifier 20 liter', 'Dehumidifier 20 liter', 2, 'unit'), ('Dehumidifier 2 unit 20 liter', 'Dehumidifier 20 liter', 2, 'unit'),
                ('Dehumidifier 20 liter 2 unit', 'Dehumidifier 20 liter', 2, 'unit'), ('2x Dehumidifier 20 liter', 'Dehumidifier 20 liter', 2, None),
                ('1. 3 set kabel 50 m', 'kabel 50 m', 3, 'set'), ('Oli hidrolik 20 liter', 'Oli hidrolik', 20, 'liter'), ('20 liter oli', 'oli', 20, 'liter')):
            row = parsers.parse_request_lines(text)[0]
            self.assertEqual((row['name']['value'], row['qty']['value'], (row['uom_text'] or {}).get('value')), (name, qty, uom), text)
        guess = parsers.parse_request_lines('2 Dehumidifier 20 liter')[0]       # angka di depan tanpa satuan: usulkan, minta dicek
        self.assertEqual((guess['name']['value'], guess['qty']['value'], guess['qty']['confidence']), ('Dehumidifier 20 liter', 2, 'low'))

    def test_intro_sentence_ending_with_colon_is_not_a_need(self):
        rows = self.rows("mau tanya:\n1. Anemometer digital 5 unit\nSpesifikasi 0-30 m/s:\n3. Lux meter")
        self.assertNotIn('mau tanya', rows)
        self.assertIn('Lux meter', rows)

    def test_number_formats(self):
        self.assertEqual(parsers.to_number('1.500'), 1500.0)
        self.assertEqual(parsers.to_number('2,5'), 2.5)
        self.assertEqual(parsers.to_number('1.500,75'), 1500.75)
        self.assertEqual(parsers.to_number('1,500.75'), 1500.75)
        self.assertEqual(parsers.to_number('1.500.000'), 1500000.0)

    def test_number_starting_with_zero_is_a_decimal(self):
        for text, value in (('0.125', 0.125), ('0,125', 0.125), ('0.001', 0.001), ('0,050', 0.05), ('0,5', 0.5), ('-0,125', -0.125)):
            self.assertEqual(parsers.to_number(text), value, text)
        self.assertEqual(parsers.to_number('-1.500'), -1500.0)      # tanda minus tidak mengubah cara membacanya
        self.assertEqual(self.rows('Pasir silika 0,125 ton')['Pasir silika']['qty']['value'], 0.125)

    def test_missing_qty_is_low_confidence(self):
        rows = self.rows('Genset 50 kVA silent')
        row = rows['Genset 50 kVA silent']
        self.assertEqual(row['qty']['confidence'], 'low')   # jumlah ditebak 1 → harus disorot
        self.assertEqual(row['qty']['value'], 1.0)

    def test_excel_rows_with_header(self):
        rows = self.rows('Nama Barang\tQty\tSatuan\nBearing 6204\t10\tpcs\nOli SAE 40\t2\tliter')
        self.assertEqual(rows['Bearing 6204']['qty']['value'], 10.0)
        self.assertEqual(rows['Bearing 6204']['qty']['confidence'], 'high')
        self.assertEqual(rows['Oli SAE 40']['uom_text']['value'], 'liter')

    def test_contact(self):
        out = parsers.parse_contact('Dari: Budi <budi@majujaya.co.id>\nPT Maju Jaya Abadi\nWA 0812-3456-7890')
        self.assertEqual(out['email_from']['value'], 'budi@majujaya.co.id')
        self.assertEqual(out['phone']['value'], '+6281234567890')
        self.assertEqual(out['customer_name']['value'], 'PT Maju Jaya Abadi')
        self.assertEqual(out['customer_name']['confidence'], 'medium')


@tagged('post_install', '-at_install', 'clickerp_smartfill')
class TestService(TransactionCase):

    def setUp(self):
        super().setUp()
        self.svc = self.env['clickerp.smartfill.service']

    def test_parse_text_works_without_ai(self):
        res = self.svc.parse_text('request_lines', 'Pompa air 2 unit\nGenset 50 kVA')
        self.assertFalse(res['ai_used'])
        self.assertEqual(res['summary']['rows'], 2)
        self.assertEqual(res['summary']['low'], 1)
        for row in res['rows']:
            for cell in row['cells'].values():
                self.assertIn(cell['source'], ('rule', 'lookup', 'ai'))
                self.assertIn(cell['confidence'], ('high', 'medium', 'low'))

    def test_ai_is_never_called_without_switch(self):
        self.assertFalse(self.svc.capabilities()['ai_enabled'])
        res = self.svc.parse_text('request_lines', '', use_ai=True)   # use_ai diminta tapi AI tak aktif
        self.assertFalse(res['ai_used'])
        self.assertTrue(res['warnings'])

    def test_ai_fallback_is_low_confidence_and_optional(self):
        from unittest.mock import patch  # noqa: PLC0415
        self.env['ir.config_parameter'].sudo().set_bool('clickerp_smartfill.ai_fallback', True)
        ai = type(self.env['clickerp.ai.service'])
        data = {'fields': {'customer_name': 'PT Tebakan'}, 'rows': [{'name': 'Barang aneh', 'qty': 4, 'uom': 'pcs'}]}
        with patch.object(ai, 'ask_json', return_value=data):
            res = self.svc.parse_text('request_lines', '???', use_ai=True)
        self.assertTrue(res['ai_used'])
        self.assertEqual({c['confidence'] for r in res['rows'] for c in r['cells'].values()}, {'low'})
        self.assertEqual({c['source'] for r in res['rows'] for c in r['cells'].values()}, {'ai'})
        self.assertEqual(res['fields']['customer_name']['source'], 'ai')
        # AI tidak dipanggil bila aturan sudah menemukan sesuatu
        with patch.object(ai, 'ask_json', side_effect=AssertionError('AI tidak boleh dipanggil')):
            res = self.svc.parse_text('request_lines', 'Pompa air 2 unit', use_ai=True)
        self.assertFalse(res['ai_used'])
        # penyedia belum dikonfigurasi → tetap jalan, hanya peringatan
        with patch.object(ai, 'ask_json', side_effect=UserError('AI belum dikonfigurasi')):
            res = self.svc.parse_text('request_lines', '???', use_ai=True)
        self.assertFalse(res['ai_used'])
        self.assertTrue(res['warnings'])

    def test_unknown_profile_has_helpful_error(self):
        with self.assertRaises(UserError):
            self.svc.parse_text('tidak.ada', 'x')

    def test_lookup_uom_in_indonesian(self):
        """Nama satuan diterjemahkan; 'pcs' dan 'buah' tetap harus ketemu."""
        self.env['res.lang']._activate_lang('id_ID')
        self.env.ref('uom.product_uom_unit').update_field_translations('name', {'en_US': 'Units', 'id_ID': 'Buah Satuan'})
        svc = self.svc.with_context(lang='id_ID')
        for text in ('pcs', 'buah', 'unit'):
            res = svc.lookup_uom(text)
            self.assertTrue(res, text)
            self.assertEqual(res['value'], self.env.ref('uom.product_uom_unit').id, text)

    def test_lookup_uom(self):
        res = self.svc.lookup_uom('pcs')
        self.assertTrue(res)
        self.assertEqual(res['source'], 'lookup')
        self.assertIsNone(self.svc.lookup_uom('xyzzy'))

    def test_files_text_and_image(self):
        txt = base64.b64encode(b'Kompresor 1 unit\nSelang 10 m').decode()
        img = base64.b64encode(b'\x89PNG...').decode()
        res = self.svc.parse_files('request_lines', [{'name': 'a.txt', 'mimetype': 'text/plain', 'data': txt},
                                                     {'name': 'foto.png', 'mimetype': 'image/png', 'data': img}])
        self.assertEqual(res['summary']['rows'], 2)
        self.assertEqual(len(res['unreadable']), 1)    # gambar: dilampirkan, tak dibaca otomatis

    def test_quick_create_partner_goes_through_dedupe_gate(self):
        first = self.svc.quick_create_partner({'name': 'PT Gerbang Uji Satu', 'email': 'gerbang@uji.test'})
        self.assertEqual(first['status'], 'created')
        again = self.svc.quick_create_partner({'name': 'PT Gerbang Uji Satu', 'email': 'gerbang@uji.test'})
        self.assertEqual(again['status'], 'duplicates')            # tidak dibuat diam-diam
        self.assertTrue(again['candidates'])
        with self.assertRaises(UserError):
            self.svc.quick_create_partner({'name': ' '})

    def test_profiles_registered(self):
        self.assertIn('request_lines', PROFILES)
        self.assertIn('contact', PROFILES)


@tagged('post_install', '-at_install', 'clickerp_smartfill')
class TestPresetAndMixin(TransactionCase):
    """Dipakai lewat model nyata yang memasang mixin: pi.inquiry bila terpasang, kalau tidak dilewati."""

    def setUp(self):
        super().setUp()
        if 'pi.inquiry' not in self.env:
            self.skipTest('pi.inquiry tidak terpasang')
        self.Preset = self.env['clickerp.smartfill.preset']

    def _inquiry(self, **kw):
        vals = {'origin': 'customer', 'customer_name': 'PT Preset Uji Satu'}
        vals.update(kw)
        return self.env['pi.inquiry'].create(vals)

    def test_preset_rejects_fields_not_allowed(self):
        with self.assertRaises(ValidationError):
            self.Preset.create({'name': 'x', 'res_model': 'pi.inquiry', 'values_json': json.dumps({'state': 'won'})})
        with self.assertRaises(ValidationError):
            self.Preset.create({'name': 'x', 'res_model': 'res.partner', 'values_json': '{}'})   # model tak mengizinkan preset

    def test_apply_preset_fills_only_empty(self):
        self.Preset.create({'name': 'p', 'res_model': 'pi.inquiry', 'shared': True, 'values_json': json.dumps({'priority': '2', 'location': 'Gudang Utama'})})
        inq = self._inquiry(location='Jakarta')
        inq.action_zf_apply_preset()
        self.assertEqual(inq.priority, '2')
        self.assertEqual(inq.location, 'Jakarta')              # isian manual tidak ditimpa
        self.assertEqual(inq._zf_meta()['priority']['source'], 'rule')

    def test_partner_preset_beats_global(self):
        partner = self.env['res.partner'].create({'name': 'Mitra Preset Uji'})
        self.Preset.create({'name': 'g', 'res_model': 'pi.inquiry', 'shared': True, 'values_json': json.dumps({'priority': '1'})})
        self.Preset.create({'name': 'm', 'res_model': 'pi.inquiry', 'shared': True, 'scope_kind': 'partner', 'partner_id': partner.id,
                            'values_json': json.dumps({'priority': '2'})})
        got = self.Preset.resolve('pi.inquiry', {'partner_id': partner.id})
        self.assertEqual(got['priority']['value'], '2')
        self.assertEqual(self.Preset.resolve('pi.inquiry', {})['priority']['value'], '1')

    def test_manual_edit_clears_auto_mark(self):
        inq = self._inquiry()
        inq.zf_apply_results({'location': self.env['clickerp.smartfill.service'].result('Surabaya', 'ai', 'low')})
        self.assertEqual(inq._zf_meta()['location']['confidence'], 'low')
        self.assertEqual(inq.zf_low_count, 1)
        inq.write({'location': 'Bandung'})                     # pengguna menimpa sendiri → sorotan hilang
        self.assertNotIn('location', inq._zf_meta())

    def test_no_silent_overwrite_and_explicit_overwrite(self):
        inq = self._inquiry(location='Jakarta')
        out = inq.zf_apply_results({'location': self.env['clickerp.smartfill.service'].result('Surabaya')})
        self.assertEqual(inq.location, 'Jakarta')
        self.assertEqual(out['conflicts'][0]['field'], 'location')
        inq.zf_apply_results({'location': self.env['clickerp.smartfill.service'].result('Surabaya')}, overwrite=['location'])
        self.assertEqual(inq.location, 'Surabaya')

    def test_check_stage_is_opt_in_and_helpful(self):
        inq = self._inquiry()
        type(inq)._zf_required_on_stage = {'submit': ['location']}
        try:
            inq.write({'priority': '1'})                      # draf tetap bebas
            with self.assertRaises(UserError) as cm:
                inq.zf_check_stage('submit')
            self.assertIn('Lokasi', str(cm.exception))
            inq.location = 'X'
            self.assertTrue(inq.zf_check_stage('submit'))
        finally:
            type(inq)._zf_required_on_stage = {}
