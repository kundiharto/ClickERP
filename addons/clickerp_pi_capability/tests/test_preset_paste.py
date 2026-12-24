from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import CapabilityCommon

TEXT = """Suhu: -20 s/d 60 °C; akurasi ±0,5 °C; resolusi 0,1
Kelembaban udara\t0–100 %RH
Pressure gauge reading: 0-10 bar, kelas 1,6
Kadar gosip: 1-10 poin
Suhu: 0-5 bar"""


@tagged('post_install', '-at_install')
class TestPresetAndPaste(CapabilityCommon):

    def test_preset_prepares_empty_rows_once(self):
        product = self.make_product('Moisture Meter', categ_id=self.category('material_moisture_meter').id).with_user(self.buyer)
        product.action_pi_prepare_capabilities()
        self.assertEqual(product.pi_capability_ids.mapped('parameter_id.code'), ['moisture_content', 'temperature', 'relative_humidity', 'dew_point'])
        self.assertEqual(product.pi_capability_ids[0].unit_id.symbol, '%MC')
        self.assertFalse(any(product.pi_capability_ids.mapped('range_filled')))
        with self.assertRaises(UserError):
            product.action_pi_prepare_capabilities()

    def test_preset_uses_secondary_categories_and_explains_when_empty(self):
        product = self.make_product('Alat Dua Kategori', categ_id=self.category('tachometer').id,
                                    pi_secondary_categ_ids=[(6, 0, self.category('stopwatch_timer').ids)]).with_user(self.buyer)
        product.action_pi_prepare_capabilities()
        self.assertEqual(set(product.pi_capability_ids.mapped('parameter_id.code')), {'rotation_speed', 'linear_speed', 'time'})
        with self.assertRaisesRegex(UserError, 'preset'):
            self.make_product('Tanpa Preset', categ_id=self.category('microscope').id).with_user(self.buyer).action_pi_prepare_capabilities()

    def test_presets_are_seeded_once(self):
        Preset = self.env['pi.capability.preset']
        before = Preset.search_count([])
        self.assertGreater(before, 200)
        report = self.env['pi.catalog.seed']._run()
        self.assertEqual((Preset.search_count([]), report['Preset kemampuan']['created']), (before, 0))
        self.assertEqual(Preset.search([('category_id', '=', self.category('pressure_gauge').id)]).unit_id.symbol, 'bar')
        self.assertEqual(Preset.search([('category_id', '=', self.category('rockwell_hardness_tester').id)]).kind, 'testing')

    def test_removed_preset_stays_removed(self):
        """Preset yang dihapus Admin Produk tidak muncul lagi selama kategorinya masih punya preset lain."""
        presets = self.env['pi.capability.preset'].search([('category_id', '=', self.category('thermohygrometer').id)])
        presets[0].unlink()
        self.env['pi.catalog.seed']._run()
        self.assertEqual(self.env['pi.capability.preset'].search_count([('category_id', '=', self.category('thermohygrometer').id)]), len(presets) - 1)

    def paste(self, product, text=TEXT, user=None, edit=None):
        user = user or self.buyer
        rows = self.env['clickerp.smartfill.service'].with_user(user).parse_text('pi.product.capabilities', text)['rows']
        payload = [{'raw': r['raw'], 'cells': r['cells']} for r in rows if not r['skip']]
        if edit:
            edit(payload)
        return rows, product.with_user(user).smartfill_apply('pi.product.capabilities', {'rows': payload, 'source_text': text})

    def test_paste_reads_what_it_knows_and_explains_the_rest(self):
        product = self.make_product()
        rows, out = self.paste(product)
        self.assertEqual([r['skip'] for r in rows], [False, False, False, True, True])
        self.assertIn('belum ada di master', rows[3]['cells']['value']['note'])
        self.assertIn('satuan', rows[4]['cells']['value']['note'].lower())
        self.assertEqual(out['created'], 3)
        temperature = product.pi_capability_ids.filtered(lambda r: r.parameter_id.code == 'temperature')
        self.assertEqual((temperature.range_text, temperature.accuracy_text, temperature.resolution), ('-20–60 °C', '±0,5 °C', 0.1))
        self.assertEqual((temperature.data_source, temperature.tech_status, temperature.maker_ids.ids), ('rule_regex', 'draft', []))

    def test_paste_preview_shows_resolution_and_unread_lines(self):
        product = self.make_product()
        rows, out = self.paste(product, 'SPESIFIKASI\nSuhu: 0-50 °C; akurasi ±0,5 °C; resolusi 0,1\nWarna casing: hitam')
        self.assertEqual([r['skip'] for r in rows], [False, True])
        self.assertIn('resolusi 0,1 °C', rows[0]['cells']['value']['value'])
        self.assertIn('Tidak ada rentang', rows[1]['cells']['value']['note'])
        self.assertEqual(out['created'], 1)

    def test_paste_twice_adds_nothing(self):
        product = self.make_product()
        self.paste(product)
        self.assertEqual(self.paste(product)[1]['created'], 0)
        self.assertEqual(len(product.pi_capability_ids), 3)

    def test_paste_fills_prepared_rows_but_never_filled_ones(self):
        product = self.make_product(categ_id=self.category('thermohygrometer').id)
        product.with_user(self.buyer).action_pi_prepare_capabilities()
        self.paste(product, 'Suhu: 0-50 °C')
        self.assertEqual(len(product.pi_capability_ids), 2)
        self.paste(product, 'Suhu: 0-70 °C')
        self.assertEqual(sorted(product.pi_capability_ids.filtered('range_filled').mapped('range_max')), [50.0, 70.0])

    def test_browser_cannot_smuggle_numbers_as_system_data(self):
        """Server membaca ulang barisnya sendiri; angka kiriman peramban diabaikan."""
        product = self.make_product()

        def edit(payload):
            payload[0]['cells']['value']['parsed'] = {'low': 0, 'high': 9999}
        self.paste(product, 'Suhu: 0-50 °C', edit=edit)
        self.assertEqual(product.pi_capability_ids.range_max, 50)

    def test_sales_cannot_paste(self):
        with self.assertRaises(AccessError):
            self.paste(self.make_product(), user=self.sales)

    def test_spec_profile_still_works(self):
        product = self.make_product()
        with self.assertRaises(UserError):
            product.with_user(self.buyer).smartfill_apply('profil.asing', {'rows': []})
