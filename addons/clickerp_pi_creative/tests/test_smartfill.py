from datetime import date

from odoo.tests import tagged

from .common import CreativeCommon
from ..models.ui_tiers import REQUIRED_AT_DRAFT, UI_TIERS


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestSmartFill(CreativeCommon):

    def sf(self):
        return self.env['pi.creative.smartfill']

    def rich_product(self):
        product = self.make_air_product('Anemometer Isi Cepat', default_code='AN-777')
        spec = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        spec.with_user(self.tech).action_verify()
        self.env['pi.product.application'].create({'product_tmpl_id': product.id, 'name': 'Ukur HVAC', 'industry': 'Manufaktur'})
        return product

    def test_every_value_has_value_source_confidence_and_works_without_ai(self):
        product = self.make_product('Pompa Kimia X', default_code='PX-100')
        parsed = self.sf().parse_text('Tolong buat brosur Pompa Kimia X (PX-100) tenggat 15/01/2027, URGENT, tampilkan harga')
        self.assertEqual(parsed['type'], {'value': 'brochure_catalog', 'source': 'rule', 'confidence': 'high'})
        self.assertEqual(parsed['priority']['value'], '2')
        self.assertEqual(parsed['due_date']['value'], date(2027, 1, 15))
        self.assertTrue(parsed['includes_price']['value'])
        self.assertEqual([p['value'] for p in parsed['products']], [product.id])
        self.assertEqual(parsed['products'][0]['confidence'], 'high')
        self.assertEqual(parsed['products'][0]['source'], 'lookup')
        for key, found in parsed.items():
            for f in (found if isinstance(found, list) else [found]):
                self.assertEqual(set(f), {'value', 'source', 'confidence'}, key)
                self.assertIn(f['source'], ('rule', 'lookup'), 'tanpa AI')

    def test_conflicting_type_and_partial_product_are_low_confidence(self):
        self.make_product('Anemometer Digital Genggam')
        parsed = self.sf().parse_text('Butuh foto dan video untuk Anemometer saja')
        self.assertEqual(parsed['type']['confidence'], 'low')
        parsed = self.sf().parse_text('Brosur untuk genggam digital')
        self.assertTrue(all(p['confidence'] == 'low' for p in parsed.get('products', [])))
        self.assertNotIn('due_date', self.sf().parse_text('tanpa tanggal'))
        self.assertEqual(self.sf().parse_text('Foto 5 Januari 2027')['due_date']['confidence'], 'high')

    def test_request_from_product_carries_over_brief_with_sources(self):
        product = self.rich_product()
        request = self.env['pi.creative.request'].with_user(self.designer).create({'title': 'Dari produk', 'product_ids': [(6, 0, product.ids)]})
        brief = request.brief_id
        self.assertEqual(brief.audience, 'Manufaktur')
        self.assertTrue(brief.claim_ids and brief.claim_ids.verified)
        log = {a.field_label: a for a in brief.autofill_ids}
        self.assertEqual(log['Audiens'].source, 'lookup')
        self.assertEqual(log['Audiens'].confidence, 'medium')
        self.assertEqual(log['Klaim'].confidence, 'high')

    def test_derive_never_overwrites_manual_input(self):
        product = self.rich_product()
        request = self.make_request(product, user=self.designer)           # brief diisi manual lalu siap
        brief = request.brief_id.with_user(self.designer).action_new_revision()
        draft = self.env['pi.creative.brief'].browse(brief['res_id'])
        draft.with_user(self.designer).write({'audience': 'Ketikan saya'})
        draft.with_user(self.designer).action_derive_from_products()
        self.assertEqual(draft.audience, 'Ketikan saya')

    def test_paste_wizard_creates_request_and_marks_low_confidence(self):
        product = self.make_product('Detektor Gas Q', default_code='DG-Q1')
        wiz = self.env['pi.creative.paste.wizard'].with_user(self.sales).create({'text': 'Video demo Detektor Gas Q DG-Q1 segera\nuntuk pameran'})
        wiz.action_analyze()
        self.assertEqual(wiz.type, 'video')
        self.assertEqual(wiz.priority, '2')
        self.assertEqual(wiz.product_ids, product)
        self.assertTrue(wiz.low_count, 'pesan utama tebakan berkeyakinan rendah disorot')
        wiz.title = 'Judul saya sendiri'
        action = wiz.action_create()
        request = self.env['pi.creative.request'].browse(action['res_id'])
        self.assertEqual(request.title, 'Judul saya sendiri')
        self.assertEqual(request.product_ids, product)
        self.assertIn('pameran', request.brief_id.references)
        labels = request.brief_id.autofill_ids.mapped('field_label')
        self.assertNotIn('Judul', labels, 'nilai yang diubah manual tidak diklaim sebagai otomatis')
        self.assertIn('Jenis Materi', labels)

    def test_paste_without_product_asks_for_manual_choice(self):
        wiz = self.env['pi.creative.paste.wizard'].with_user(self.sales).create({'text': 'Buat poster acara'})
        wiz.action_analyze()
        self.assertTrue(wiz.finding_ids.filtered(lambda f: f.label == 'Produk' and f.confidence == 'low'))

    def test_duplicate_and_modify_copies_brief_not_state(self):
        product = self.make_product()
        request = self.make_request(product)
        self.approve_request_flow(request)
        action = request.with_user(self.designer).action_duplicate()
        new = self.env['pi.creative.request'].browse(action['res_id'])
        self.assertEqual(new.state, 'new')
        self.assertFalse(new.asset_ids)
        self.assertEqual(new.product_ids, product)
        self.assertEqual(new.brief_id.key_message, request.brief_id.key_message)
        self.assertEqual(new.brief_id.state, 'draft')

    def test_new_request_from_product_button_prefills(self):
        product = self.make_product('Produk Tombol')
        ctx = product.with_user(self.sales).action_pi_new_creative_request()['context']
        self.assertEqual(ctx['default_product_ids'], [(6, 0, product.ids)])

    def test_draft_requires_at_most_five_fields_and_tiers_are_valid(self):
        for model, tiers in UI_TIERS.items():
            fields_ = self.env[model]._fields
            for tier, names in tiers.items():
                for name in names:
                    self.assertIn(name, fields_, f'{model}.{name} ({tier})')
            required = [n for n, f in fields_.items() if f.required and f.store and not f.default and n not in ('id', 'create_date', 'write_date')
                        and f.type != 'many2one_reference' and n not in ('request_id', 'brief_id')]
            self.assertLessEqual(len(required), 5, f'{model}: {required}')
            self.assertEqual(sorted(set(required) - {'name'}), sorted(REQUIRED_AT_DRAFT[model]), model)

    def test_excel_row_relative_dates_and_long_text(self):
        product = self.make_product('Sensor Suhu Z', default_code='SZ-9')
        parsed = self.sf().parse_text('Katalog\tSZ-9\tSensor Suhu Z\tbesok')
        self.assertEqual([p['value'] for p in parsed['products']], [product.id])
        today = self.env['pi.creative.smartfill']._parse_date('besok')['value']
        self.assertEqual(parsed['due_date']['value'], today)
        self.assertEqual(parsed['due_date']['confidence'], 'medium')
        self.assertLessEqual(len(self.sf().parse_text('x' * 20000)['references']['value']), 5000)
