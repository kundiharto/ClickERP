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
