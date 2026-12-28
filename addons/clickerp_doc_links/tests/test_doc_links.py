from lxml import etree

from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_doc_links')
class TestDocLinks(TransactionCase):
    """Nomor dokumen yang tertulis sebagai teks menjadi tautan, sebatas yang boleh dibuka pembacanya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        if 'purchase.order' not in cls.env or 'sale.order' not in cls.env or 'stock.picking' not in cls.env:
            cls.skipTest(cls, 'butuh Penjualan, Pembelian, dan Inventaris')
        cls.Link = cls.env['clickerp.doc.link']
        cls.partner = cls.env['res.partner'].create({'name': 'Rekan Uji'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Uji', 'is_storable': True})
        cls.sale = cls.env['sale.order'].create({'partner_id': cls.partner.id, 'order_line': [(0, 0, {'product_id': cls.product.id, 'product_uom_qty': 2})]})
        cls.sale.action_confirm()
        cls.purchase = cls.env['purchase.order'].create({'partner_id': cls.partner.id, 'origin': cls.sale.name, 'order_line': [(0, 0, {'product_id': cls.product.id, 'product_qty': 2, 'price_unit': 10})]})

    def links(self, text, record=None, field='origin', user=None):
        """[(teks, model, id)] untuk bagian yang menjadi tautan."""
        item = {'text': text, 'model': record._name if record else False, 'id': record.id if record else False, 'field': field}
        answer = self.Link.with_user(user or self.env.user).resolve([item])[0]
        self.assertEqual(''.join(part['text'] for part in answer['parts']), text, 'teksnya tetap utuh')
        return [(p['text'], p['model'], p['id']) for p in answer['parts'] if p.get('id')]

    def locked(self, record, field='origin', user=None):
        return self.Link.with_user(user or self.env.user).resolve([{'text': record[field], 'model': record._name, 'id': record.id, 'field': field}])[0]['locked']

    # ---------------------------------------------------------------- mencocokkan
    def test_exact_number_opens_the_document(self):
        self.assertEqual(self.links(self.purchase.name), [(self.purchase.name, 'purchase.order', self.purchase.id)])
        self.assertEqual(self.links(self.sale.name), [(self.sale.name, 'sale.order', self.sale.id)])

    def test_several_numbers_and_words_in_one_text(self):
        text = f'{self.sale.name}, {self.purchase.name} (sebagian), permintaan lisan'
        self.assertEqual([name for name, _m, _i in self.links(text)], [self.sale.name, self.purchase.name])

    def test_number_with_brackets_or_a_label(self):
        self.assertEqual(self.links(f'Retur dari {self.sale.name}.'), [(self.sale.name, 'sale.order', self.sale.id)])
        self.assertEqual(self.links(f'Pembalikan: ({self.purchase.name})'), [(self.purchase.name, 'purchase.order', self.purchase.id)])

    def test_outside_text_stays_text(self):
        for text in ('PO-10429/2612/34751', 'Isi ulang stok', 'BBM ke Bandung', f'{self.sale.name}X', '2026', ''):
            self.assertFalse(self.links(text), text)

    def test_the_document_never_links_to_itself(self):
        self.assertFalse(self.links(self.purchase.name, self.purchase))

    def test_same_number_in_two_companies_is_not_guessed(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Dua'})
        self.env.user.company_ids |= other
        twin = self.env['purchase.order'].with_company(other).create({'partner_id': self.partner.id, 'company_id': other.id})
        twin.name = self.purchase.name
        Link = self.Link.with_context(allowed_company_ids=[self.env.company.id, other.id])
        part = Link.resolve([{'text': self.purchase.name}])[0]['parts']
        self.assertFalse(any(p.get('id') for p in part))

    # ---------------------------------------------------------------- hak akses
    def test_only_what_the_reader_may_open(self):
        plain = new_test_user(self.env, 'pembaca.tautan@example.com', groups='base.group_user')
        self.assertFalse(self.links(self.purchase.name, user=plain))
        buyer = new_test_user(self.env, 'pembeli.tautan@example.com', groups='purchase.group_purchase_user')
        self.assertEqual(len(self.links(self.purchase.name, user=buyer)), 1)

    def test_lock_does_not_reveal_unreadable_records(self):
        plain = new_test_user(self.env, 'pembaca.kunci@example.com', groups='base.group_user')
        answer = self.Link.with_user(plain).resolve([{'text': 'apa saja 1', 'model': 'purchase.order', 'id': self.purchase.id, 'field': 'origin'}])[0]
        self.assertFalse(answer['locked'])

    def test_unknown_input_is_ignored(self):
        for item in ({'text': None}, {'text': 'A1', 'model': 'tidak.ada', 'id': 1, 'field': 'x'}, {'text': 'A1', 'model': 'purchase.order', 'id': self.purchase.id, 'field': 'bukan_kolom'}):
            self.assertFalse(self.Link.resolve([item])[0]['locked'])

    # ---------------------------------------------------------------- penguncian
    def test_purchase_source_locks_after_confirmation(self):
        self.assertFalse(self.locked(self.purchase), 'draf masih boleh diperbaiki')
        self.purchase.origin = f'{self.sale.name}, PO-LUAR/123'
        self.purchase.button_confirm()
        self.assertTrue(self.locked(self.purchase))

    def test_transfer_made_by_the_system_is_locked(self):
        self.purchase.button_confirm()
        self.assertTrue(self.locked(self.purchase.picking_ids))
        self.assertTrue(self.locked(self.sale.picking_ids))
        self.assertEqual(self.links(self.purchase.picking_ids.origin, self.purchase.picking_ids), [(self.purchase.name, 'purchase.order', self.purchase.id)])

    def test_transfer_made_by_hand_stays_editable(self):
        kind = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).int_type_id
        picking = self.env['stock.picking'].create({'picking_type_id': kind.id, 'origin': 'Pindah rak 7', 'move_ids': [(0, 0, {
            'product_id': self.product.id, 'product_uom_qty': 1, 'location_id': kind.default_location_src_id.id, 'location_dest_id': kind.default_location_dest_id.id})]})
        self.assertFalse(self.locked(picking))

    # ---------------------------------------------------------------- tampilan
    def widget(self, model, field, view_type='form', path=''):
        arch = etree.fromstring(self.env[model].get_view(view_type=view_type)['arch'])
        return {node.get('widget') for node in arch.xpath(f"//field[@name='{field}']") if not node.xpath("ancestor::search")}

    def test_forms_and_lists_use_the_link(self):
        for model, field, kind in (('stock.picking', 'origin', 'form'), ('stock.picking', 'origin', 'list'), ('purchase.order', 'origin', 'form'), ('sale.order', 'origin', 'form'),
                                   ('account.move', 'invoice_origin', 'form'), ('account.payment', 'memo', 'form')):
            self.assertEqual(self.widget(model, field, kind), {'clickerp_doc_links'}, f'{model}.{field} {kind}')

    def test_customer_and_vendor_numbers_are_left_alone(self):
        self.assertNotIn('clickerp_doc_links', self.widget('sale.order', 'client_order_ref'))
        self.assertNotIn('clickerp_doc_links', self.widget('purchase.order', 'partner_ref'))

    def test_every_listed_field_exists_somewhere(self):
        """Daftarnya tidak boleh memuat salah ketik: tiap kolom harus ada bila modelnya terpasang."""
        from odoo.addons.clickerp_doc_links.models.doc_link import LINKED, TARGETS
        for model, fields in LINKED.items():
            for name in fields:
                module = 'clickerp_order_supply' if name == 'supply_for' else False        # ditambahkan modul lain ke model bawaan
                missing = module and not self.env['ir.module.module']._get(module).state == 'installed'
                self.assertTrue(missing or model not in self.env or name in self.env[model]._fields, f'{model}.{name}')
        for model, name in TARGETS:
            self.assertTrue(model not in self.env or self.env[model]._fields[name].store, f'{model}.{name}')
