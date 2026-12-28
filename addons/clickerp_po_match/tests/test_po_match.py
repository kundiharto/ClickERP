import io

from openpyxl import Workbook

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import BinaryBytes

from odoo.addons.clickerp_pi_pricing.tests.common import M
from odoo.addons.clickerp_quotation.tests.test_revision import RevisionCommon


@tagged('post_install', '-at_install')
class TestPoMatch(RevisionCommon):
    def setUp(self):
        super().setUp()
        self.order.write({'order_line': [Command.create({'product_id': self.extra.product_variant_id.id, 'price_unit': 1 * M, 'product_uom_qty': 10})]})
        self.send()

    def start(self, order=None):
        return self.env['clickerp.po.match'].with_user(self.seller).browse((order or self.order).with_user(self.seller).action_match_po()['res_id'])

    def excel(self, rows):
        book, out = Workbook(), io.BytesIO()
        for row in rows:
            book.active.append(row)
        book.save(out)
        return BinaryBytes(out.getvalue(), 'PO Desember.xlsx')

    def paste(self, *rows):
        return '\n'.join('\t'.join(str(c) for c in row) for row in [('Nama Barang', 'Qty', 'Satuan', 'Harga', 'Total'), *rows])

    def content(self):
        return self.order._quote_snapshot_values()

    def test_one_price_and_one_quantity(self):
        before = self.content()
        match = self.start()
        match.write({'po_filename': 'PO Desember.xlsx', 'po_file': self.excel([
            ['PO No', 'PO-7781'], [], ['No', 'Nama Barang', 'Qty', 'Satuan', 'Harga', 'Total'],
            [1, 'Mesin Uji Revisi', 3, 'unit', 20 * M, 60 * M], [2, 'Kabel Uji Revisi', 10, 'pcs', 0.9 * M, 9 * M]])})
        match.action_read()
        self.assertEqual(match.po_number, 'PO-7781')
        self.assertEqual([(f[1].split('] ')[-1], f[2]) for f in match._differences()], [('Mesin Uji Revisi', 'Jumlah'), ('Kabel Uji Revisi', 'Harga satuan')])
        self.assertEqual(match.difference_count, 2)
        self.assertEqual(match.line_ids.mapped('difference'), ['Jumlah', 'Harga satuan'])
        self.assertEqual([n.split('] ')[-1] for n in match.line_ids.quote_line_id.mapped('display_name')], ['Mesin Uji Revisi', 'Kabel Uji Revisi'])
        with self.assertRaisesRegex(UserError, 'Masih ada perbedaan'):
            match.action_match()
        with self.assertRaisesRegex(UserError, 'alasan'):
            match.action_accept()
        match.reason = 'Disetujui lewat telepon'
        match.action_accept()
        self.assertEqual((match.state, self.order.client_order_ref, self.order.state), ('accepted', 'PO-7781', 'sent'))
        self.assertEqual(self.content(), before, 'isi penawaran tidak berubah')
        note = self.order.message_ids[0]
        self.assertIn('Disetujui lewat telepon', note.body)
        self.assertEqual(note.attachment_ids.mapped('name'), ['PO Desember.xlsx'])
        self.assertIn('Harga satuan', match.saved_result)
        with self.assertRaisesRegex(UserError, 'tidak dapat diubah'):
            match.line_ids[0].qty = 2
        with self.assertRaisesRegex(UserError, 'tidak dapat diubah'):
            match.po_number = 'lain'
        self.assertNotEqual(self.start(), match, 'PO berikutnya memakai pemeriksaan baru')

    def test_same_po(self):
        match = self.start()
        match.write({'po_number': 'PO-1', 'po_text': self.paste(('Kabel Uji Revisi', 10, 'pcs', '1.000.000', '10.000.000'), ('Mesin Uji Revisi', 2, 'unit', '20.000.000', '40.000.000'))})
        match.action_read()
        self.assertEqual(match.difference_count, 0)
        self.assertIn('sama dengan', match.result_html)
        self.assertEqual(self.start(), match, 'pemeriksaan yang belum selesai dibuka lagi')
        match.action_match()
        self.assertEqual((match.state, self.order.po_match_state), ('match', 'match'))

    def test_missing_extra_split_and_total(self):
        match = self.start()
        match.po_text = self.paste(('Mesin Uji Revisi', 1, 'unit', 20 * M, 20 * M), ('Mesin Uji Revisi', 1, 'unit', 20 * M, 20 * M), ('Tangga lipat', 1, 'unit', 5 * M, 5 * M))
        match.action_read()
        found = match._differences()
        self.assertEqual(sorted(f[2] for f in found), ['Barang', 'Barang'], 'dua jadwal kirim dijumlahkan; satu tambahan, satu hilang')
        # barisnya sama tetapi totalnya tidak
        match.line_ids.filtered(lambda l: l.name == 'Tangga lipat').write({'quote_line_id': match.version_id.line_ids[1].id, 'qty': 10, 'price': 1 * M})
        self.assertFalse(match._differences())
        match.po_total = 49 * M
        self.assertEqual([f[2] for f in match._differences()], ['Total'])
        match.po_total = match.version_id.amount_untaxed
        self.assertFalse(match._differences())

    def test_units_and_discount(self):
        self.order.with_user(self.seller).action_quote_revise()
        self.order.order_line[1].sudo().write({'product_uom_qty': 24})
        self.send()
        match = self.start()
        match.po_text = self.paste(('Mesin Uji Revisi', 2, 'unit', 20 * M, 40 * M), ('Kabel Uji Revisi', 2, 'lusin', 12 * M, 24 * M))
        match.action_read()
        self.assertFalse(match._differences(), '2 lusin sama dengan 24 unit')
        match.line_ids[1].uom_text = 'kg'
        self.assertEqual([f[2] for f in match._differences()], ['Satuan'])

    def test_revise(self):
        match = self.start()
        match.write({'po_number': 'PO-2', 'po_text': self.paste(('Mesin Uji Revisi', 5, 'unit', 20 * M, 100 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))})
        match.action_read()
        match.action_revise()
        self.assertEqual((match.state, self.order.state, self.order.quote_revision), ('revise', 'draft', 1))
        self.assertEqual(self.order.order_line[0].product_uom_qty, 2, 'jumlah baru diisi sales, bukan diganti otomatis')
        with self.assertRaisesRegex(UserError, 'Kirim penawarannya dulu'):
            self.start()

    def revise_with(self, *rows, **vals):
        match = self.start()
        match.write({'po_number': 'PO-3', 'po_text': self.paste(*rows)})
        match.action_read()
        if vals:
            match.line_ids[0].write(vals)
        return match, match.action_revise_fill()

    def test_fill_from_po(self):
        """Angka yang sudah terbaca tidak diketik ulang. Yang tidak berpasangan tidak disentuh, tetapi disebutkan."""
        match, action = self.revise_with(('Mesin Uji Revisi', 5, 'unit', 19 * M, 95 * M), ('Tangga lipat', 1, 'unit', 5 * M, 5 * M))
        machine, cable = self.order.order_line
        self.assertEqual((match.state, self.order.state, self.order.quote_revision), ('revise', 'draft', 1))
        self.assertEqual((machine.product_uom_qty, machine.price_unit, machine.discount), (5, 19 * M, 0))
        self.assertEqual((cable.product_uom_qty, cable.price_unit), (10, 1 * M), 'baris yang tidak ada di PO tidak disentuh')
        self.assertEqual(len(self.order.order_line), 2, 'barang yang tidak ditawarkan tidak ditambahkan')
        self.assertEqual((action['params']['type'], action['params']['next']['res_id']), ('warning', self.order.id), 'penawarannya langsung terbuka')
        for text in (action['params']['message'], str(self.order.message_ids[0].body)):
            self.assertIn('Tangga lipat', text)
            self.assertIn('Kabel Uji Revisi', text)
        self.assertEqual(self.order.message_ids[0].author_id, self.seller.partner_id)
        self.send()
        self.assertEqual(self.order.state, 'sent', 'harga di atas batas langsung dapat dikirim')

    def test_fill_keeps_the_price_that_is_already_right(self):
        self.order.with_user(self.seller).action_quote_revise()
        self.order.order_line[0].sudo().write({'discount': 10})
        self.send()
        # harga daftar yang berubah sesudah penawaran tidak boleh ikut masuk saat jumlahnya diisi
        self.product.list_price = 25 * M
        _match, action = self.revise_with(('Mesin Uji Revisi', 4, 'unit', 18 * M, 72 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))
        self.assertEqual((self.order.order_line[0].product_uom_qty, self.order.order_line[0].price_unit, self.order.order_line[0].discount), (4, 20 * M, 10))
        self.assertEqual(action['params']['type'], 'success')

    def test_fill_below_the_limit_is_still_held(self):
        """Mengisi dari PO bukan jalan pintas: harga di bawah batas tetap ditahan saat dikirim."""
        self.revise_with(('Mesin Uji Revisi', 2, 'unit', 5 * M, 10 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))
        self.assertEqual(self.order.order_line[0].price_unit, 5 * M)
        order = self.order.with_user(self.seller)
        self.assertIn('Harga di bawah batas', order._quote_hold_message())
        for send in (order.action_quotation_send, order.action_quotation_sent, order.action_confirm):
            with self.assertRaisesRegex(UserError, 'Harga di bawah batas'):
                send()
        self.assertFalse(self.order.order_line.sudo().pi_price_override_id)

    def test_fill_below_the_minimum_order_is_still_held(self):
        if 'sale_moq' not in self.env['product.template']._fields:
            self.skipTest('Kendali Penjualan tidak terpasang')
        self.product.sudo().sale_moq = 2
        self.revise_with(('Mesin Uji Revisi', 1, 'unit', 20 * M, 20 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))
        with self.assertRaisesRegex(UserError, 'minimum'):
            self.order.with_user(self.seller).action_quotation_sent()

    def test_fill_adds_up_split_deliveries_and_units(self):
        self.revise_with(('Kabel Uji Revisi', 2, 'lusin', 10.8 * M, 21.6 * M), ('Kabel Uji Revisi', 6, 'pcs', 0.9 * M, 5.4 * M), ('Mesin Uji Revisi', 2, 'unit', 20 * M, 40 * M))
        cable = self.order.order_line[1]
        self.assertEqual((cable.product_uom_qty, cable.product_uom_id), (30, self.extra.uom_id))
        self.assertAlmostEqual(cable.price_unit, 0.9 * M, places=2)

    def test_fill_leaves_doubtful_numbers_to_people(self):
        """Harga kosong, harga yang berbeda antarbaris, dan satuan yang tidak bisa dibandingkan tidak ditebak."""
        _match, action = self.revise_with(('Kabel Uji Revisi', 4, 'pcs', 0.9 * M, 3.6 * M), ('Kabel Uji Revisi', 4, 'pcs', 0.8 * M, 3.2 * M), ('Mesin Uji Revisi', 3, 'unit', '', ''))
        machine, cable = self.order.order_line
        self.assertEqual((cable.product_uom_qty, cable.price_unit), (8, 1 * M), 'jumlahnya jelas, harganya tidak')
        self.assertEqual((machine.product_uom_qty, machine.price_unit), (3, 20 * M))
        self.assertEqual(action['params']['type'], 'warning')

    def test_fill_skips_unknown_units(self):
        self.revise_with(('Mesin Uji Revisi', 5, 'unit', 19 * M, 95 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M), uom_text='kg')
        self.assertEqual((self.order.order_line[0].product_uom_qty, self.order.order_line[0].price_unit), (2, 20 * M))

    def test_fill_skips_a_price_that_does_not_add_up(self):
        """Harga kotor dengan potongan per baris: harga satuannya bukan harga yang disepakati."""
        self.revise_with(('Mesin Uji Revisi', 3, 'unit', 22 * M, 60 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))
        self.assertEqual((self.order.order_line[0].product_uom_qty, self.order.order_line[0].price_unit), (3, 20 * M))

    def test_fill_does_not_take_a_price_that_includes_tax(self):
        """PO yang menulis harga termasuk PPN bukan permintaan menaikkan harga."""
        self.order.with_user(self.seller).action_quote_revise()
        self.order.order_line[0].sudo().tax_ids = self.env['account.tax'].create({'name': 'PPN Uji 11%', 'amount': 11, 'company_id': self.order.company_id.id})
        self.send()
        _match, action = self.revise_with(('Mesin Uji Revisi', 3, 'unit', 22.2 * M, 66.6 * M), ('Kabel Uji Revisi', 10, 'pcs', 1 * M, 10 * M))
        self.assertEqual((self.order.order_line[0].product_uom_qty, self.order.order_line[0].price_unit), (3, 20 * M))
        self.assertIn('termasuk pajak', action['params']['message'])

    def test_only_sent_quotations_and_their_owner(self):
        match = self.start()
        match.write({'po_number': 'PO-4', 'po_text': self.paste(('Mesin Uji Revisi', 5, 'unit', 19 * M, 95 * M))})
        match.action_read()
        with self.assertRaises(AccessError):
            match.with_user(self.other).action_revise_fill()
        self.order.with_user(self.seller).action_confirm()
        with self.assertRaisesRegex(UserError, 'sudah dikonfirmasi'):
            match.action_revise_fill()
        self.assertEqual(self.order.order_line[0].product_uom_qty, 2)

    def test_type_by_hand(self):
        match = self.start()
        with self.assertRaisesRegex(UserError, 'tempel isinya'):
            match.action_read()
        match.action_type()
        self.assertEqual(match.line_ids.mapped('qty'), [0, 0], 'jumlah tidak diisikan, supaya benar-benar dibaca dari PO')
        self.assertTrue(match.difference_count)

    def test_other_salesman(self):
        with self.assertRaises(AccessError):
            self.order.with_user(self.other).action_match_po()
        match = self.start()
        with self.assertRaises(AccessError):
            match.with_user(self.other).read(['po_number'])
