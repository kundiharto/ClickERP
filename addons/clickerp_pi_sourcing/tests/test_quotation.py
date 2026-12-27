import json
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestQuotation(SourcingCommon):

    def test_verify_syncs_supplierinfo_and_withdraw_closes_it(self):
        product = self.make_product('Detektor Gas H2S')
        quotation = self.make_quotation(product=product, price=100.0, days=60, verify=True)
        line = quotation.line_ids
        self.assertEqual(quotation.state, 'valid')
        self.assertEqual(quotation.effective_state, 'valid')
        info = line.supplierinfo_id
        self.assertTrue(info)
        self.assertEqual((info.price, info.partner_id, info.product_tmpl_id), (100.0, self.supplier, product))
        self.assertEqual(info.date_end, self.today + timedelta(days=60))
        seller = product.product_variant_id._get_filtered_sellers(partner_id=self.supplier, quantity=1.0, date=self.today, uom_id=product.uom_id)
        self.assertEqual(seller, info, 'Odoo Pembelian memakai harga dari kutipan yang berlaku')
        quotation.withdraw_reason = 'Pemasok membatalkan harga'
        quotation.action_withdraw()
        self.assertEqual(quotation.state, 'withdrawn')
        self.assertFalse(info.exists(), 'harga beli Odoo ditutup saat kutipan ditarik')
        validity = self.env['pi.validity'].search([('target_model', '=', 'pi.supplier.quotation'), ('target_id', '=', quotation.id)])
        self.assertTrue(validity.revoked_at)

    def test_withdraw_needs_reason(self):
        quotation = self.make_quotation(verify=True)
        with self.assertRaisesRegex(UserError, 'Alasan Penarikan'):
            quotation.action_withdraw()

    def test_one_product_many_suppliers_with_different_validity(self):
        product = self.make_product('Anemometer Multi')
        self.make_quotation(partner=self.supplier, product=product, price=100.0, days=5, verify=True)
        self.make_quotation(partner=self.supplier2, product=product, price=90.0, days=40, verify=True)
        infos = self.env['product.supplierinfo'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(len(infos), 2)
        later = self.today + timedelta(days=10)
        seller = product.product_variant_id._get_filtered_sellers(quantity=1.0, date=later, uom_id=product.uom_id)
        self.assertEqual(seller.partner_id, self.supplier2, 'kutipan pemasok pertama sudah habis; yang kedua masih berlaku')
        lines = self.env['pi.supplier.quotation.line'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(len(lines.quotation_id), 2)

    def test_tiered_prices_are_separate_lines(self):
        product = self.make_product('Sensor Bertingkat')
        quotation = self.make_quotation(product=product, verify=True, lines=[
            {'product_tmpl_id': product.id, 'min_qty': 1.0, 'unit_price': 100.0}, {'product_tmpl_id': product.id, 'min_qty': 10.0, 'unit_price': 80.0}])
        self.assertEqual(len(quotation.line_ids.supplierinfo_id), 2)
        sellers = product.product_variant_id._get_filtered_sellers(partner_id=self.supplier, quantity=12.0, date=self.today, uom_id=product.uom_id)
        self.assertEqual(min(sellers.mapped('price')), 80.0)

    def test_effective_state_boundaries(self):
        quotation = self.make_quotation(days=60, verify=True)
        until = quotation.valid_until
        self.assertEqual(quotation._effective_state_at(until - timedelta(seconds=1)), 'expiring')
        self.assertEqual(quotation._effective_state_at(until), 'expired', 'batas akhir eksklusif')
        self.assertEqual(quotation._effective_state_at(quotation.valid_from - timedelta(seconds=1)), 'verified')
        self.assertEqual(quotation._effective_state_at(until - timedelta(days=45)), 'valid')
        self.assertFalse(quotation._is_usable(until))

    def test_expiry_via_cron_updates_state_and_event(self):
        quotation = self.make_quotation(days=10, verify=True)
        internal(quotation).write({'valid_from_date': self.today - timedelta(days=20), 'valid_until_date': self.today - timedelta(days=1)})
        quotation._sync_validity()
        self.env['pi.validity']._cron_tick()
        self.assertEqual(quotation.state, 'expired')
        self.assertTrue(self.env['clickerp.domain.event'].search([('code', '=', 'pi.supplier.quotation.expired'), ('res_id', '=', quotation.id)]))
        self.assertFalse(quotation._is_usable())

    def test_revision_supersedes_and_flags_cost_basis(self):
        quotation = self.make_quotation(price=100.0, verify=True)
        analysis = self.make_analysis(quotation=quotation)
        revision_action = quotation.with_user(self.buyer).action_revise()
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(revision_action['res_id'])
        self.assertEqual((revision.state, revision.revision_no, revision.supersedes_id), ('received', 2, quotation))
        self.assertEqual(quotation.state, 'valid', 'kutipan lama tetap berlaku sampai revisi diverifikasi')
        revision.line_ids.unit_price = 120.0
        revision.action_verify()
        self.assertEqual(quotation.state, 'superseded')
        self.assertFalse(quotation.line_ids.supplierinfo_id)
        self.assertTrue(revision.line_ids.supplierinfo_id)
        self.process_events()
        self.assertTrue(analysis.basis_changed, 'perubahan harga kutipan memicu pi.cost.changed')

    def test_unchanged_price_revision_does_not_flag_cost(self):
        quotation = self.make_quotation(price=100.0, verify=True)
        analysis = self.make_analysis(quotation=quotation)
        revision = self.env['pi.supplier.quotation'].with_user(self.buyer).browse(quotation.with_user(self.buyer).action_revise()['res_id'])
        revision.action_verify()
        self.process_events()
        self.assertFalse(analysis.basis_changed)

    def test_verified_quotation_is_locked(self):
        quotation = self.make_quotation(verify=True)
        buyer = quotation.with_user(self.buyer)
        with self.assertRaisesRegex(UserError, 'terkunci'):
            buyer.valid_until_date = self.today + timedelta(days=99)
        with self.assertRaisesRegex(UserError, 'terkunci'):
            buyer.line_ids.unit_price = 1.0
        with self.assertRaisesRegex(UserError, 'terkunci'):
            self.env['pi.supplier.quotation.line'].with_user(self.buyer).create({'quotation_id': quotation.id, 'unit_price': 5.0})
        with self.assertRaises(UserError):
            buyer.unlink()
        with self.assertRaises(AccessError):
            buyer.write({'state': 'received'})
        info = quotation.line_ids.supplierinfo_id
        with self.assertRaisesRegex(UserError, 'bersumber dari kutipan'):
            info.with_user(self.buyer).price = 1.0

    def test_verify_rules(self):
        buyer_q = self.make_quotation()
        with self.assertRaisesRegex(UserError, 'produk'):
            q = self.make_quotation(lines=[{'unit_price': 10.0, 'description_supplier': 'Tanpa produk'}])
            q.action_verify()
        with self.assertRaisesRegex(UserError, 'harga lebih dari nol'):
            self.make_quotation(price=0.0).action_verify()
        with self.assertRaisesRegex(UserError, 'minimal satu baris'):
            self.env['pi.supplier.quotation'].with_user(self.buyer).create({
                'partner_id': self.supplier.id, 'valid_until_date': self.today + timedelta(days=5), 'currency_id': self.fcy.id}).action_verify()
        with self.assertRaises(AccessError):
            buyer_q.with_user(self.sales).action_verify()
        with self.assertRaises(AccessError):
            buyer_q.with_user(self.tech).action_verify()

    def test_supplier_gate_is_off_by_default_and_enforced_when_on(self):
        quotation = self.make_quotation()
        self.assertTrue(quotation.warning_text, 'pemasok belum disetujui → peringatan')
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi_sourcing.require_approved_supplier', '1')
        with self.assertRaisesRegex(UserError, 'belum disetujui'):
            quotation.action_verify()
        profile = self.env['pi.supplier.profile'].create({'partner_id': self.supplier.id})
        internal(profile).write({'state': 'approved'})
        quotation.invalidate_recordset()
        quotation.action_verify()
        self.assertEqual(quotation.state, 'valid')

    def test_ai_extraction_is_draft_until_checked(self):
        product = self.make_product('Detektor Gas H2S', default_code='H2S-100')
        quotation = self.make_quotation(lines=[], product=product)
        answer = {'lines': [{'deskripsi': 'Detektor H2S portabel', 'kode': 'H2S-100', 'jumlah_minimal': 1, 'harga': 705, 'lead_time_hari': 21,
                             'garansi_bulan': 24, 'moq': 2}]}
        wizard = self.env['pi.quotation.extract'].with_user(self.buyer).create({'quotation_id': quotation.id, 'source_text': 'Harga H2S-100 USD 705'})
        with patch.object(type(self.env['clickerp.ai.service']), 'ask_json', return_value=answer):
            wizard.action_extract()
        line = quotation.line_ids
        self.assertTrue(line.ai_suggested)
        self.assertFalse(line.ai_checked)
        self.assertEqual((line.product_tmpl_id, line.unit_price, line.warranty_months), (product, 705.0, 24))
        self.assertEqual(quotation.ai_pending_count, 1)
        with self.assertRaisesRegex(UserError, 'belum diperiksa'):
            quotation.with_user(self.buyer).action_verify()
        line.with_user(self.buyer).ai_checked = True
        quotation.with_user(self.buyer).action_verify()
        self.assertEqual(quotation.state, 'valid')

    def test_purchase_order_warns_when_quotation_expired(self):
        product = self.make_product('Detektor PO')
        quotation = self.make_quotation(product=product, days=10, verify=True)
        internal(quotation).write({'valid_from_date': self.today - timedelta(days=30), 'valid_until_date': self.today - timedelta(days=2)})
        quotation._sync_validity()
        quotation._sync_state()
        order = self.env['purchase.order'].create({
            'partner_id': self.supplier.id,
            'order_line': [(0, 0, {'product_id': product.product_variant_id.id, 'product_qty': 1.0, 'price_unit': 100.0})]})
        order.button_confirm()
        self.assertEqual(order.state, 'purchase', 'DK-05: kutipan kedaluwarsa hanya peringatan, tidak memblokir')
        self.assertIn('Peringatan Product Intelligence', ' '.join(order.message_ids.mapped('body')))

    def test_purchase_order_warns_below_moq(self):
        product = self.make_product('Sensor MOQ')
        line = {'product_tmpl_id': product.id, 'min_qty': 1.0, 'unit_price': 100.0, 'moq': 10.0, 'description_supplier': 'S-10'}
        quotation = self.make_quotation(product=product, days=10, verify=True, lines=[line])
        variant = product.product_variant_id.id
        order = self.env['purchase.order'].create({'partner_id': self.supplier.id, 'order_line': [
            (0, 0, {'product_id': variant, 'product_qty': qty, 'price_unit': 100.0}) for qty in (4, 3)]})
        self.assertIn('dipesan 7', order.moq_note, 'baris barang yang sama dijumlahkan')
        self.assertIn('10', order.moq_note)
        order.order_line[0].product_qty = 7
        self.assertFalse(order.moq_note)
        order.order_line[0].product_qty = 4
        order.partner_id = self.supplier2
        self.assertFalse(order.moq_note, 'MOQ pemasok lain tidak berlaku')
        order.partner_id = self.supplier
        order.button_confirm()
        self.assertEqual(order.state, 'purchase', 'hanya peringatan')
        self.assertFalse(order.moq_note)
        self.assertIn('minimal pesan', ' '.join(order.message_ids.mapped('body')))
        internal(quotation).write({'valid_from_date': self.today - timedelta(days=30), 'valid_until_date': self.today - timedelta(days=2)})
        quotation._sync_validity()
        late = self.env['purchase.order'].create({'partner_id': self.supplier.id, 'order_line': [(0, 0, {'product_id': variant, 'product_qty': 1, 'price_unit': 100.0})]})
        self.assertFalse(late.moq_note, 'kutipan yang sudah habis masanya tidak dipakai')


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestQuotationSmartFill(SourcingCommon):

    def test_duplicate_modify_creates_independent_received_quotation(self):
        quotation = self.make_quotation(price=100.0, days=60, verify=True, supplier_reference='REF-1')
        action = quotation.with_user(self.buyer).action_duplicate_modify()
        new = self.env['pi.supplier.quotation'].browse(action['res_id'])
        self.assertNotEqual(new, quotation)
        self.assertEqual(new.state, 'received')
        self.assertFalse(new.supplier_reference)                       # bukan revisi: nomor pemasok kosong
        self.assertFalse(new.supersedes_id)
        self.assertEqual(new.partner_id, quotation.partner_id)
        self.assertEqual(len(new.line_ids), 1)
        self.assertEqual(new.valid_from_date, self.today)
        self.assertEqual((new.valid_until_date - new.valid_from_date).days, 60)
        meta = new._zf_meta()
        self.assertEqual(meta['valid_until_date']['confidence'], 'low')  # perlu dicek → disorot
        quotation.invalidate_recordset()
        self.assertEqual(quotation.state, 'valid', 'kutipan lama tidak berubah')
        self.assertFalse(new.line_ids.supplierinfo_id)                  # belum menulis harga beli sebelum diverifikasi
        with self.assertRaises(AccessError):
            quotation.with_user(self.sales).action_duplicate_modify()

    def test_preset_per_supplier_applies_terms(self):
        term = self.env['account.payment.term'].create({'name': 'Net 14 Uji'})
        self.env['clickerp.smartfill.preset'].create({'name': 'Syarat pemasok', 'res_model': 'pi.supplier.quotation', 'scope_kind': 'partner', 'shared': True,
                                                      'partner_id': self.supplier.id, 'values_json': '{"payment_term_id": %d}' % term.id})
        quotation = self.make_quotation(verify=False)
        quotation.with_user(self.buyer).action_zf_apply_preset()
        self.assertEqual(quotation.payment_term_id, term)
        other = self.make_quotation(partner=self.supplier2)
        with self.assertRaises(UserError):
            other.with_user(self.buyer).action_zf_apply_preset()        # tak ada preset untuk pemasok ini → pesan jelas

    def test_carry_over_terms_from_last_quotation(self):
        term = self.env['account.payment.term'].create({'name': 'Net 30 Uji'})
        self.make_quotation(payment_term_id=term.id)
        form = self.env['pi.supplier.quotation'].new({'partner_id': self.supplier.id})
        form._onchange_partner_carry_over()
        self.assertEqual(form.payment_term_id, term)
        self.assertEqual(json.loads(form.zf_meta)['payment_term_id']['confidence'], 'medium')
