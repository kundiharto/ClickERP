import json
from unittest.mock import patch

from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from .common import M, PricingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_pricing')
class TestInquiryPricing(PricingCommon):

    def test_price_filled_automatically(self):
        product = self.make_product()
        self.sheet(product)
        line = self.line(product, qty=2)
        self.assertEqual((line.selected_unit_price, line.price_source, line.pricing_status), (13.7 * M, 'recommended', 'ready'))
        self.assertEqual(line._zf_meta()['selected_unit_price'], {'source': 'rule', 'confidence': 'high'})
        self.assertEqual(len(line.sudo().latest_recommendation_id), 1)
        before = line.sudo().latest_recommendation_id
        line.action_recalculate_price()
        self.assertEqual(line.sudo().latest_recommendation_id, before)   # hasil sama, log tidak bertambah
        self.sheet(product, cost=12 * M)   # biaya baru → baris terbuka ikut
        self.assertEqual(line.selected_unit_price, 16_400_000)
        self.assertEqual(before.search_count([('line_id', '=', line.id)]), 2)

    def test_payment_term_comes_from_customer_and_reprices(self):
        product = self.make_product()
        self.sheet(product)
        self.partner.property_payment_term_id = self.term45
        line = self.line(product)
        self.assertEqual(line.inquiry_id.payment_term_id, self.term45)
        credit = line.selected_unit_price
        line.inquiry_id.payment_term_id = self.env.ref('account.account_payment_term_immediate')
        self.assertLess(line.selected_unit_price, credit)

    def test_manual_price_is_never_overwritten(self):
        product = self.make_product()
        self.sheet(product)
        line = self.line(product)
        line.selected_unit_price = 15 * M
        self.assertEqual(line.price_source, 'manual')
        self.assertNotIn('selected_unit_price', line._zf_meta())
        line.qty = 7
        line.inquiry_id.payment_term_id = self.term45
        self.sheet(product, cost=11 * M)
        line.action_recalculate_price()
        self.assertEqual((line.selected_unit_price, line.price_source), (15 * M, 'manual'))
        line.selected_unit_price = 0   # dikosongkan → kembali otomatis
        self.assertEqual(line.price_source, 'recommended')
        self.assertGreater(line.selected_unit_price, 0)

    def test_apply_each_anchor(self):
        product = self.make_product()
        self.sheet(product)
        line = self.line(product)
        for kind, price in (('floor', 12.1 * M), ('list', 15.1 * M), ('recommended', 13.7 * M)):
            data = line.apply_price(kind)
            self.assertEqual((line.price_source, line.selected_unit_price), (kind, price))
            self.assertEqual(data['selected']['source'], kind)
        line.apply_price('manual', 14.2 * M)
        self.assertEqual((line.price_source, line.selected_unit_price), ('manual', 14.2 * M))
        with self.assertRaises(UserError):
            line.apply_price('manual', 0)
        with self.assertRaises(AccessError):
            line.with_user(self.buyer).apply_price('floor')

    def test_choice_saved_through_the_form(self):
        product = self.make_product()
        self.sheet(product)
        line = self.line(product)
        line.write({'selected_unit_price': 12.1 * M, 'price_choice': 'floor:12100000'})
        self.assertEqual(line.price_source, 'floor')
        line.write({'selected_unit_price': 12.5 * M, 'price_choice': 'floor:12100000'})   # diketik ulang setelah memilih
        self.assertEqual(line.price_source, 'manual')

    def test_list_column_does_not_drop_typed_price(self):
        """Klien web membuang nilai field yang readonly di daftar, walau diketik di form baris (ditemukan di peramban)."""
        arch = etree.fromstring(self.env['pi.inquiry'].with_user(self.sales).get_view(view_type='form')['arch'])
        for name in ('selected_unit_price', 'price_choice', 'pricing_addon_ids'):
            node = arch.xpath(f"//field[@name='line_ids']//list/field[@name='{name}']")[0]
            self.assertIn(node.get('readonly', 'False'), ('False', '0'), name)

    def test_draft_always_saves(self):
        """Tanpa produk, tanpa biaya, di bawah lantai, atau saat mesin gagal: draf tetap tersimpan."""
        self.assertEqual(self.inquiry({}).line_ids.pricing_status, 'none')
        product = self.make_product()
        self.assertEqual(self.line(product).pricing_status, 'pending_sourcing')
        self.sheet(product)
        self.assertEqual(self.line(product, selected_unit_price=1 * M).pricing_status, 'below_floor_pending_approval')
        with patch.object(type(self.Service), '_calculate', side_effect=RuntimeError('uji')), self.assertLogs(level='ERROR'):
            line = self.line(product)
        self.assertEqual(line.pricing_status, 'config_error')
        self.assertTrue(line.pricing_note)

    def test_no_new_required_fields(self):
        for model in ('pi.inquiry', 'pi.inquiry.line'):
            own = [n for n, f in self.env[model]._fields.items() if f.required and 'clickerp_pi_pricing' in (f._modules or ())
                   and 'clickerp_pi_inquiry' not in f._modules]
            self.assertEqual(own, [])

    def test_form_opens_for_each_role(self):
        product = self.make_product()
        self.sheet(product)
        inquiry = self.line(product).inquiry_id
        users = self.sales | self.buyer | self.admin_product
        users.group_ids += self.env.ref('sales_team.group_sale_salesman')   # peran nyata punya akses baca Penjualan
        for user in users:
            self.assertEqual(Form(inquiry.with_user(user)).name, inquiry.name)
        with Form(self.env['pi.inquiry'].with_user(self.sales)) as form:
            form.partner_id = self.partner
            with form.line_ids.new() as row:
                row.name = 'Anemometer'
                row.product_tmpl_id = product
        self.assertEqual(form.record.line_ids.pricing_status, 'ready')

    def test_log_is_immutable(self):
        product = self.make_product()
        self.sheet(product)
        log = self.line(product).sudo().latest_recommendation_id
        for action in (lambda: log.write({'floor_price': 1}), log.unlink, lambda: log.create({'status': 'ok'}),
                       lambda: log.with_context(pi_internal=True).write({'selected_price': 1})):
            with self.assertRaises(AccessError):
                action()

    # ------------------------------------------------------------------ biaya tidak bocor
    def test_payload_masks_cost_for_sales(self):
        """Mencari angka biaya dalam bentuk mentah DAN bentuk yang ditampilkan (pemisah ribuan)."""
        product = self.make_product()
        self.sheet(product, cost=7_654_321.0, freight_insurance=123_457.0, source_ref='INV-RAHASIA-77')
        self.env['pi.pricing.rule'].create({'name': 'Pelanggan lama', 'delta_margin_pct': -1.75})
        line = self.line(product, qty=3)
        self.assertFalse(self.sales.has_group('clickerp_pi_core.group_pi_cost'))
        payloads = {'panel': line.pricing_panel(), 'pratinjau': self.Service.with_user(self.sales).preview([{'line_id': line.id,
                    'product_tmpl_id': product.id, 'qty': 3}])[0]}
        cost = self.Service.with_user(self.finance).preview([{'product_tmpl_id': product.id, 'qty': 3}])[0]
        secrets = ['7654321', '7,654,321', '7.654.321', '123457', '123,457', '123.457', '7777778', '7,777,778', '7.777.778', 'INV-RAHASIA-77', '1.75', '1,75']
        secrets += [a['net_profit_display'].replace('\xa0', ' ') for a in cost['anchors']]
        for name, payload in payloads.items():
            text = json.dumps(payload, ensure_ascii=False).replace('\xa0', ' ')
            for secret in secrets:
                self.assertNotIn(secret, text, name)
            for key in ('margin_pct', 'net_profit', 'delta_pct', 'base_rate', '"ref"'):
                self.assertNotIn(key, text, name)
            self.assertEqual(payload['factors'], [])
        self.assertTrue(cost['factors'])
        self.assertIn('margin_pct', cost['anchors'][0])

    def test_cost_fields_blocked_in_orm(self):
        product = self.make_product()
        self.sheet(product)
        log = self.line(product).latest_recommendation_id.with_user(self.sales)
        self.assertTrue(log.floor_price)
        for name in ('unit_cost', 'direct_cost', 'recommended_margin_pct', 'floor_net_profit', 'cost_snapshot', 'modifiers_snapshot', 'effective_margin_pct'):
            with self.assertRaises(AccessError, msg=name):
                log.read([name])
        with self.assertRaises(AccessError):
            self.Service.with_user(self.tech).preview([{'product_tmpl_id': product.id}])

    # ------------------------------------------------------------------ sourcing & konfirmasi ulang
    def test_reconfirm_and_sourcing_tasks(self):
        product = self.make_product()
        line = self.line(product)
        data = line.request_cost_reconfirm()
        self.assertEqual(data['status'], 'pending_sourcing')
        tasks = self.env['project.task'].search([('pi_origin_model', '=', 'product.template'), ('pi_origin_id', '=', product.id)])
        self.assertEqual(tasks.pi_task_code, 'pi.pricing.sourcing')
        self.assertIn(self.buyer, tasks.user_ids)
        line.request_cost_reconfirm()   # tidak menggandakan tugas
        self.assertEqual(len(tasks.search([('pi_origin_id', '=', product.id), ('pi_origin_model', '=', 'product.template')])), 1)
        self.sheet(product)
        with self.assertRaises(UserError):
            line.request_cost_reconfirm()

    # ------------------------------------------------------------------ konversi
    def test_quote_uses_selected_price_and_term(self):
        product = self.ready_product()
        self.sheet(product)
        line = self.line(product, qty=2)
        line.inquiry_id.payment_term_id = self.term45
        line.selected_unit_price = 15 * M
        order = self.quote(line.inquiry_id)
        self.assertEqual((order.order_line.price_unit, order.payment_term_id), (15 * M, self.term45))
        self.assertLessEqual(order.validity_date, line.sudo().latest_recommendation_id.valid_until)
        with self.assertRaises(UserError):
            line.apply_price('floor')

    def test_conversion_blocked_without_cost_unless_priced(self):
        product = self.ready_product()
        version = self.env['pi.offer.version'].search([('product_tmpl_id', '=', product.id)])
        self.env.cr.execute('UPDATE pi_offer_version SET purchase_cost = 0 WHERE id = %s', version.ids)
        version.invalidate_recordset()
        line = self.line(product)
        self.assertEqual(line.pricing_status, 'pending_sourcing')
        with self.assertRaisesRegex(UserError, 'Kebutuhan'):
            self.quote(line.inquiry_id)
        line.apply_price('approved')
        self.assertEqual((line.price_source, line.selected_unit_price), ('approved', 5 * M))
        self.assertEqual(self.quote(line.inquiry_id).order_line.price_unit, 5 * M)

    def test_approved_offer_price_is_the_floor(self):
        """Keputusan pemilik: harga versi penawaran yang disetujui menjadi batas, walau lantai mesin lebih rendah."""
        product = self.ready_product(approved=20 * M)
        self.sheet(product)
        line = self.line(product)
        self.assertEqual(line.selected_unit_price, 20 * M)
        line.selected_unit_price = 19 * M
        self.assertEqual(line.pricing_status, 'below_floor_pending_approval')
        with self.assertRaisesRegex(UserError, 'Kebutuhan'):
            self.quote(line.inquiry_id)
