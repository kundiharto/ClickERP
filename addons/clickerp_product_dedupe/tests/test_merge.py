import base64
import io
from unittest.mock import patch

from PIL import Image

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


class MergeCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))
        cls.manager = new_test_user(cls.env, 'gabung_manajer', 'base.group_user,clickerp_product_dedupe.group_product_dedupe_manager')
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Gabung'})
        cls.vendor = cls.env['res.partner'].create({'name': 'PT Pemasok Gabung'})
        cls.has_stock = 'stock.quant' in cls.env
        cls.category = cls.env['product.category'].create({'name': 'Kategori Gabung'})
        cls.a, cls.b = cls.make('Kvartalator A'), cls.make('Kvartalator B')

    @classmethod
    def make(cls, name, **vals):
        stock = {'is_storable': True} if cls.has_stock else {}
        return cls.env['product.template'].create({'name': name, 'type': 'consu', 'categ_id': cls.category.id, 'list_price': 100_000, **stock, **vals})

    def merge(self, winner=None, loser=None):
        winner, loser = winner or self.a, loser or self.b
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create(
            {'kind': 'product', 'product_a_id': winner.id, 'product_b_id': loser.id, 'keep': 'a'})
        self.assertFalse(wizard.blocker)
        wizard.action_merge()
        self.assertEqual((loser.active, loser.merged_into_id, winner.active), (False, winner, True))
        return self.env['clickerp.merge.log'].search([('loser_ref', '=', loser.id), ('kind', '=', 'product')])

    def order(self, product, price=90_000):
        return self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [
            Command.create({'product_id': product.product_variant_id.id, 'product_uom_qty': 2, 'price_unit': price, 'name': 'Tulisan sales'})]})

    def stock_in(self, product, qty, cost, lot=None):
        variant = product.product_variant_id
        if cost is not None and variant.cost_method == 'standard':
            variant.standard_price = cost
        location = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id
        move = self.env['stock.move'].create({
            'product_id': variant.id, 'product_uom_qty': qty, 'uom_id': variant.uom_id.id, 'price_unit': cost, 'company_id': self.env.company.id,
            'location_id': self.env.ref('stock.stock_location_suppliers').id, 'location_dest_id': location.id})
        move._action_confirm()
        move._action_assign()
        move.move_line_ids = [Command.clear(), Command.create({
            'product_id': variant.id, 'uom_id': variant.uom_id.id, 'quantity': qty, 'location_id': move.location_id.id, 'location_dest_id': location.id,
            'lot_id': lot and lot.id})]
        move.picked = True
        if variant.cost_method != 'standard':
            move.value_manual = qty * cost
        move._action_done()
        if variant.cost_method != 'standard':
            move.value_manual = qty * cost
        return location

    def value(self, *products):
        variants = self.env['product.product'].with_context(active_test=False).browse([p.with_context(active_test=False).product_variant_ids.id for p in products])
        variants.invalidate_recordset()
        return sum(variants.mapped('total_value'))


@tagged('post_install', '-at_install')
class TestProductMerge(MergeCommon):

    def test_drafts_move_and_history_stays(self):
        draft, sent = self.order(self.b), self.order(self.b)
        sent.state = 'sent'
        cancelled = self.order(self.b)
        cancelled._action_cancel()
        invoice = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_line_ids': [
            Command.create({'product_id': self.b.product_variant_id.id, 'price_unit': 50_000, 'name': 'Faktur lama'})]})
        invoice.action_post()
        log = self.merge()
        for order in (draft, sent):
            line = order.order_line
            self.assertEqual((line.product_id.product_tmpl_id, line.price_unit, line.name), (self.a, 90_000, 'Tulisan sales'))
        self.assertEqual(cancelled.order_line.product_id.product_tmpl_id, self.b)
        self.assertEqual(invoice.invoice_line_ids.product_id.product_tmpl_id, self.b, 'pembukuan tidak berubah')
        self.assertIn(draft.name, log.moved)
        self.assertEqual(log.user_id, self.manager)

    def test_supplier_price_list_and_documents(self):
        Info = self.env['product.supplierinfo']
        own = Info.create({'product_tmpl_id': self.a.id, 'partner_id': self.vendor.id, 'price': 10, 'sequence': 5})
        old = Info.create({'product_tmpl_id': self.b.id, 'partner_id': self.vendor.id, 'price': 8, 'sequence': 1})
        pricelists = self.env['product.pricelist'].create([{'name': 'Daftar Sama'}, {'name': 'Daftar Baru'}])
        item = {'applied_on': '1_product', 'compute_price': 'fixed'}
        kept = self.env['product.pricelist.item'].create({**item, 'pricelist_id': pricelists[0].id, 'product_tmpl_id': self.a.id, 'fixed_price': 70_000})
        clash, free = self.env['product.pricelist.item'].create([
            {**item, 'pricelist_id': pricelists[0].id, 'product_tmpl_id': self.b.id, 'fixed_price': 1_000},
            {**item, 'pricelist_id': pricelists[1].id, 'product_tmpl_id': self.b.id, 'fixed_price': 60_000}])
        document = self.env['product.document'].create({'name': 'Brosur', 'res_model': 'product.template', 'res_id': self.b.id, 'raw': b'x'})
        tag = self.env['product.tag'].create({'name': 'Label Gabung'})
        self.b.write({'product_tag_ids': [(4, tag.id)], 'default_code': 'KV-B', 'barcode': '8991234567005', 'pi_part_number': 'KVB-9911'})
        log = self.merge()
        self.assertEqual((own | old).product_tmpl_id, self.a)
        self.assertGreater(old.sequence, own.sequence, 'pemasok yang sudah dipakai tetap didahulukan')
        self.assertEqual((kept.product_tmpl_id, clash.product_tmpl_id, free.product_tmpl_id), (self.a, self.b, self.a))
        self.assertEqual(pricelists[0]._get_product_price(self.a.product_variant_id, 1), 70_000)
        self.assertEqual(document.res_id, self.a.id)
        self.assertIn(tag, self.a.product_tag_ids)
        self.assertEqual((self.a.default_code, self.a.barcode, self.a.pi_part_number), ('KV-B', '8991234567005', 'KVB-9911'))
        self.assertFalse(self.b.barcode)
        self.assertTrue(log.filled and log.kept)
        # Kode lama kini diwakili produk penggantinya, dan produk pengganti boleh disunting seperti biasa.
        self.assertEqual(self.env['product.template']._pi_duplicates({'pi_part_number': 'KVB-9911'}), self.a)
        self.assertFalse(self.env['product.template']._pi_duplicates({'pi_part_number': 'KVB-9911'}, self.a.ids))

    def test_blockers(self):
        service = self.env['clickerp.product.merge']
        unit = self.env.ref('uom.product_uom_dozen')
        cases = [(self.make('Kvartalator Lusin', uom_id=unit.id), 'berbeda'), (self.make('Kvartalator Jasa', type='service', **({'is_storable': False} if self.has_stock else {})), 'berbeda')]
        blocked = self.make('Kvartalator Blokir')
        blocked.write({'pi_blocked': True, 'pi_block_reason': 'Penarikan pabrik'})
        cases.append((blocked, 'diblokir'))
        if 'loyalty.program' in self.env:
            program = self.env['loyalty.program'].create({'name': 'Promo Kvartal', 'program_type': 'promotion', 'reward_ids': [
                Command.create({'reward_type': 'discount', 'discount': 10})]})
            promo = program.reward_ids.discount_line_product_id.product_tmpl_id
            cases.append((promo, 'program promosi'))
            twin = self.make(promo.name)
            self.env['product.duplicate.pair']._scan()
            self.assertFalse(self.env['product.duplicate.pair'].search([('a_id', '=', promo.id), ('b_id', '=', twin.id)]), 'produk potongan promo bukan duplikat')
        for product, text in cases:
            self.assertIn(text, ' '.join(service._blockers(self.a, product)))
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create({'kind': 'product', 'product_a_id': self.a.id, 'product_b_id': blocked.id, 'keep': 'a'})
        with self.assertRaises(UserError):
            wizard.action_merge()
        self.assertTrue(blocked.active)

    def test_running_order_blocks(self):
        if not self.has_stock or 'sale_stock' not in self.env.registry._init_modules:
            self.skipTest('butuh modul persediaan penjualan')
        order = self.order(self.b)
        self.env['stock.move'].create({'product_id': self.b.product_variant_id.id, 'product_uom_qty': 1, 'uom_id': self.b.uom_id.id, 'origin': order.name,
                                       'location_id': self.env.ref('stock.stock_location_suppliers').id,
                                       'location_dest_id': self.env.ref('stock.stock_location_customers').id})._action_confirm()
        self.assertIn('masih dipakai dokumen yang berjalan', ' '.join(self.env['clickerp.product.merge']._blockers(self.a, self.b)))
        self.assertFalse([b for b in self.env['clickerp.product.merge']._blockers(self.b, self.a) if 'berjalan' in b], 'hanya yang akan diarsipkan yang diperiksa')

    def check_stock(self, method):
        if not self.has_stock or 'total_value' not in self.env['product.product']._fields:
            self.skipTest('butuh modul penilaian persediaan')
        self.category.property_cost_method = method
        location = self.stock_in(self.a, 10, 1_000)
        self.stock_in(self.b, 4, 3_000)
        before = self.value(self.a, self.b)
        self.assertAlmostEqual(before, 22_000)
        old_moves = self.b.product_variant_id.stock_move_ids
        old_value = old_moves.mapped('value')
        log = self.merge()
        self.assertEqual((self.a.product_variant_id.qty_available, self.b.with_context(active_test=False).product_variant_ids.qty_available), (14, 0))
        self.assertAlmostEqual(self.value(self.a), 22_000)
        self.assertAlmostEqual(self.value(self.b), 0)
        self.assertEqual(old_moves.mapped('value'), old_value, 'riwayat lama tidak berubah')
        self.assertEqual(old_moves.product_id.product_tmpl_id, self.b)
        self.assertIn(location.display_name, log.stock)
        self.assertNotIn('22', log.stock, 'nilai hanya di kolom yang dibatasi')
        body = ' '.join(self.a.message_ids.mapped('body'))
        self.assertIn('digabung ke data ini', body)
        self.assertNotIn('22.000', body)
        self.assertNotIn('22,000', body)
        return log

    def test_stock_standard(self):
        self.check_stock('standard')
        self.assertAlmostEqual(self.a.standard_price, 22_000 / 14, 2)

    def test_stock_average(self):
        self.check_stock('average')
        self.assertAlmostEqual(self.a.standard_price, 22_000 / 14, 2)

    def test_stock_fifo(self):
        self.check_stock('fifo')

    def test_stock_with_perpetual_books(self):
        if 'property_valuation' not in self.category._fields or not self.has_stock:
            self.skipTest('butuh modul penilaian persediaan')
        account = self.env['account.account'].create({'name': 'Selisih Uji', 'code': 'KVX1', 'account_type': 'expense'})
        self.category.property_valuation = 'real_time'
        loss = self.b.property_stock_inventory
        loss.valuation_account_id = account
        self.env.flush_all()
        self.check_stock('average')
        lines = self.env['account.move.line'].search([('account_id', '=', account.id)])
        self.assertTrue(lines)
        self.assertAlmostEqual(sum(lines.mapped('balance')), 0, 2, 'keluar dan masuk saling menutup')

    def test_lots_follow(self):
        if not self.has_stock:
            self.skipTest('butuh modul persediaan')
        (self.a | self.b).tracking = 'lot'
        lot = self.env['stock.lot'].create({'name': 'LOT-KV-1', 'product_id': self.b.product_variant_id.id})
        self.stock_in(self.b, 3, 2_000, lot)
        self.merge()
        quant = self.env['stock.quant'].search([('product_id', '=', self.a.product_variant_id.id), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)])
        self.assertEqual((quant.lot_id.name, quant.quantity), ('LOT-KV-1', 3))
        self.assertNotEqual(quant.lot_id, lot)

    def test_changed_value_cancels_everything(self):
        if not self.has_stock or 'total_value' not in self.env['product.product']._fields:
            self.skipTest('butuh modul penilaian persediaan')
        self.stock_in(self.b, 4, 3_000)
        draft = self.order(self.b)
        service = type(self.env['clickerp.product.merge'])
        wizard = self.env['clickerp.merge.wizard'].with_user(self.manager).create({'kind': 'product', 'product_a_id': self.a.id, 'product_b_id': self.b.id, 'keep': 'a'})
        with patch.object(service, '_stock_value', side_effect=[12_000, 9_000]), self.assertRaisesRegex(UserError, 'nilai persediaan'), self.cr.savepoint():
            wizard.action_merge()
        self.env.invalidate_all()
        self.assertEqual((self.b.active, self.b.product_variant_id.qty_available, draft.order_line.product_id), (True, 4, self.b.product_variant_id))

    def test_reactivated_product_is_free_again(self):
        self.merge()
        self.b.action_unarchive()
        self.assertFalse(self.b.merged_into_id)

    def test_gallery_follows(self):
        if not hasattr(self.env['product.template'], '_publish_photos'):
            self.skipTest('butuh Studio Kreatif')
        Doc, kind = self.env['clickerp.documents.document'], self.env.ref('clickerp_pi_creative.asset_type_photo')

        def photo(product, color):
            out = io.BytesIO()
            Image.new('RGB', (60, 40), color).save(out, 'JPEG')
            asset = Doc.create({'name': f'{color}.jpg', 'folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id, 'datas': base64.b64encode(out.getvalue()).decode(),
                                'pi_asset_type_id': kind.id, 'pi_product_ids': [(6, 0, product.ids)]})
            asset._creative_mark_approved(self.env.user)
            return asset
        first, second, third = photo(self.b, 'red'), photo(self.b, 'green'), photo(self.a, 'blue')
        self.b.sudo().action_pi_gallery_sort([second.id, first.id])
        self.assertEqual((self.a.pi_photo_asset_id, self.b.pi_photo_asset_id), (third, first))
        self.merge()
        self.assertEqual(self.a._publish_photos().document_id.ids, [third.id, first.id, second.id], 'miliknya sendiri di depan, lalu galeri produk lama menurut urutannya')
        self.assertEqual((first | second).mapped('pi_creative_state'), ['approved', 'approved'])
        self.assertEqual(self.a.pi_photo_asset_id, third)

        bare, full = self.make('Zeta Polos'), self.make('Zeta Berfoto')
        shown = photo(full, 'black')
        self.merge(bare, full)
        self.assertTrue(bare.image_1920)
        self.assertEqual((bare.pi_photo_asset_id, bare.pi_photo_version_id), (shown, shown.pi_approved_version_id), 'asal fotonya ikut, jadi versi barunya tetap menggantikannya')
