"""Rekomendasi operasional: prospek, permintaan harga, penagihan, pengiriman, stok, tagihan pemasok, dan tiket. Memakai peran sungguhan, data fiktif, tanpa jaringan."""
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time

from odoo import fields
from odoo.addons.clickerp_insights.lib import registry
from odoo.addons.clickerp_roles.models.insight_catalog import days_since
from odoo.addons.clickerp_roles.models.insight_setup import DONE
from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_insights_adapter import AdapterCase

TAGS = ('post_install', '-at_install', 'clickerp_roles', 'insight_operation')


class OperationCase(AdapterCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.accountant = cls.person('Akuntan Insight', 'role_accountant')
        cls.warehouse_head = cls.person('Manajer Gudang Insight', 'role_production_manager')
        cls.agent = cls.person('Agen Insight', 'role_service')
        cls.service_head = cls.person('Kepala Layanan Insight', 'role_service_manager')
        cls.team = {cls.sales, cls.head, cls.supply, cls.supply_head, cls.accountant, cls.warehouse_head, cls.agent, cls.service_head}
        cls.partner.email = 'pembeli@example.com'
        cls.vendor.email = 'pemasok@example.com'
        cls.goods = cls.env['product.product'].create({'name': 'Barang Insight', 'is_storable': True, 'invoice_policy': 'order', 'list_price': 100000, 'seller_ids': [(0, 0, {'partner_id': cls.vendor.id, 'price': 60000})]})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.Run = cls.env['clickerp.insight.action.run']

    def evaluate(self, code, record):
        self.env.flush_all()
        self.Engine._evaluate(self.rule(code), record.sudo())
        return self.rows(code, record)

    def who(self, code, record):
        """Penerima dari orang-orang uji ini saja; pengguna lain di database tidak dihitung."""
        return self.evaluate(code, record).user_id.filtered(lambda u: u in self.team)

    def mine(self, code, record, user):
        row = self.evaluate(code, record).filtered(lambda r: r.user_id == user)
        self.assertEqual(len(row), 1, f'{code} untuk {user.name}')
        return row

    def press(self, row, code=None, values=None, confirmed=False, key=None):
        return self.Run.with_user(row.user_id).execute(row.id, code or row.action_id.code, values, key=key, confirmed=confirmed)

    def back(self, record, **delta):
        self.env.flush_all()
        self.env.cr.execute(f'UPDATE {record._table} SET create_date = %s WHERE id = %s', [fields.Datetime.now() - timedelta(**delta), record.id])
        self.env.invalidate_all()

    def lead(self, **vals):
        return self.env['crm.lead'].with_user(self.sales).create({'name': 'Kebutuhan alat ukur', 'type': 'lead', 'partner_id': self.partner.id, 'user_id': self.sales.id, **vals})

    def order(self, product=None, qty=2, **vals):
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [(0, 0, {'product_id': (product or self.goods).id, 'product_uom_qty': qty, 'price_unit': 100000})], **vals})
        order.sudo().action_confirm()
        return order

    def stock(self, qty):
        self.env['stock.quant'].sudo()._update_available_quantity(self.goods, self.warehouse.lot_stock_id, qty)

    def bill(self, due=2, purchase=None, qty=2):
        """Tagihan pemasok yang sudah diposting."""
        line = {'product_id': self.product.id, 'quantity': qty, 'price_unit': 50000, 'tax_ids': [(5, 0, 0)], **({'purchase_line_id': purchase.order_line[:1].id} if purchase else {})}
        move = self.env['account.move'].with_user(self.accountant).create({'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': self.env.company._clickerp_local_day() - timedelta(days=30), 'invoice_line_ids': [(0, 0, line)]})
        move.invoice_payment_term_id = False
        move.invoice_date_due = self.env.company._clickerp_local_day() + timedelta(days=due)
        move.sudo().action_post()
        return move

    def ticket(self, **vals):
        team = self.env['clickerp.helpdesk.team'].sudo().create({'name': 'Layanan Insight', 'company_id': self.company.id})
        return self.env['clickerp.helpdesk.ticket'].sudo().create({'name': 'Alat tidak menyala', 'team_id': team.id, 'partner_id': self.partner.id, 'user_id': False, **vals})


@tagged(*TAGS)
class TestLeads(OperationCase):

    def test_untouched(self):
        lead = self.lead()
        self.assertFalse(self.evaluate('lead_untouched', lead), 'baru masuk')
        self.back(lead, days=3)
        row = self.mine('lead_untouched', lead, self.sales)
        self.assertEqual(self.who('lead_untouched', lead), self.sales)
        self.assertEqual((row.action_id.code, row.title), ('message', 'Kebutuhan alat ukur belum tercatat dihubungi'))
        lead.activity_schedule('mail.mail_activity_data_todo', user_id=self.sales.id, summary='Telepon')
        self.assertFalse(self.evaluate('lead_untouched', lead), 'sudah dijadwalkan')
        lead.activity_ids.action_feedback(feedback='Sudah ditelepon')
        self.assertFalse(lead.activity_ids)
        self.assertFalse(self.evaluate('lead_untouched', lead), 'telepon yang dicatat sebagai aktivitas dihitung')

    def test_message_needs_a_contact(self):
        lead = self.lead(partner_id=False, contact_name='Budi')
        channel = {c.code: c for c in self.Run.with_user(self.sales)._message_channels(lead)}['email']
        self.assertIn('Isi kontaknya', channel.blocked)
        lead.partner_id = self.partner
        channel = {c.code: c for c in self.Run.with_user(self.sales)._message_channels(lead)}['email']
        self.assertFalse(channel.blocked)
        self.assertEqual(channel.open(lead)['context']['default_partner_ids'], self.partner.ids)

    def test_still(self):
        lead = self.lead(type='opportunity')
        lead.sudo().date_last_stage_update = fields.Datetime.now() - timedelta(days=20)
        self.back(lead, days=30)
        self.assertFalse(self.evaluate('lead_still', lead), 'belum pernah dihubungi: cukup satu saran, yaitu menghubunginya')
        self.assertTrue(self.evaluate('lead_untouched', lead))
        lead.activity_schedule('mail.mail_activity_data_todo', user_id=self.sales.id).action_feedback(feedback='Sudah ditelepon')
        self.assertFalse(self.evaluate('lead_untouched', lead))
        row = self.mine('lead_still', lead, self.sales)
        self.assertIn('20 hari', row.title)
        self.assertTrue(self.press(row, 'activity', {'summary': 'Temui pelanggan', 'date': fields.Date.to_string(self.env.company._clickerp_local_day())})['ok'])
        self.assertEqual((row.state, row.active), ('resolved', False), 'punya langkah berikutnya')
        lead.sudo().action_set_won()
        self.assertNotIn(lead, self.env['crm.lead'].sudo().search(registry.SUBJECTS['crm.lead'].base))


@tagged(*TAGS)
class TestSupplierMail(OperationCase):

    def rfq(self, days=6):
        order = self.purchase()
        order.sudo().write({'state': 'sent'})
        self.aged(order, days)
        return order

    def test_quiet_supplier(self):
        order = self.rfq(days=2)
        self.assertFalse(self.evaluate('rfq_no_reply', order))
        self.aged(order, 6)
        row = self.mine('rfq_no_reply', order, self.supply)
        self.assertIn('6 hari', row.body)
        result = self.press(row, values={'channel': 'email'})
        opened = result['open']
        self.assertEqual((result['state'], opened['res_model']), ('confirm', 'mail.compose.message'))
        self.assertTrue(opened['context']['mark_rfq_as_sent'], 'email permintaan harga yang resmi')
        self.assertEqual(opened['context']['default_template_id'], self.env.ref('purchase.email_template_edi_purchase').id)
        self.assertEqual(row.run_ids.state, 'confirm', 'membuka draf belum berarti pemasok dihubungi')

    def test_supplier_already_answered(self):
        """Pemasok yang sudah membalas tidak ditagih lagi; giliran kita yang memproses."""
        order = self.rfq()
        self.assertTrue(self.evaluate('rfq_no_reply', order))
        reply = order.sudo().message_post(body='Harga terlampir', author_id=self.vendor.id, message_type='email')
        reply.date = fields.Datetime.now() - timedelta(days=5, hours=1)
        self.assertFalse(self.evaluate('rfq_no_reply', order))

    def test_vendor_email_is_named(self):
        self.vendor.email = False
        channel = {c.code: c for c in self.Run.with_user(self.supply)._message_channels(self.rfq())}['email']
        self.assertEqual(channel.blocked, 'Email pemasok belum diisi.')

    def test_late_goods_can_message_the_supplier(self):
        order = self.late_purchase()
        row = self.mine('po_late', order, self.supply)
        self.assertEqual(row.action_id.code, 'message')
        opened = self.press(row, values={'channel': 'email'})['open']
        self.assertEqual(opened['context']['default_partner_ids'], self.vendor.ids)
        self.assertNotIn('mark_rfq_as_sent', opened['context'])


@tagged(*TAGS)
class TestBilling(OperationCase):

    def test_old_rules_stay_on_quotations(self):
        """Pesanan terkonfirmasi tidak boleh ikut dinilai aturan penawaran, walau aturannya tidak menyaring tahap."""
        late = self.env['account.move'].sudo().create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': '2020-01-01', 'invoice_date_due': '2020-02-01', 'invoice_line_ids': [(0, 0, {'name': 'Lama', 'quantity': 1, 'price_unit': 1000})]})
        late.action_post()
        quote = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id, 'user_id': self.sales.id, 'order_line': [(0, 0, {'product_id': self.goods.id})]})
        self.assertTrue(self.evaluate('quote_overdue_customer', quote))
        order = self.order()
        self.assertFalse(self.evaluate('quote_overdue_customer', order))
        quote.sudo().action_confirm()
        self.assertFalse(self.evaluate('quote_overdue_customer', quote), 'selesai begitu menjadi pesanan')

    def test_to_invoice(self):
        order = self.order()
        self.assertFalse(self.evaluate('order_to_invoice', order), 'baru dikonfirmasi')
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=4)
        self.assertEqual(self.who('order_to_invoice', order), self.sales)
        row = self.mine('order_to_invoice', order, self.sales)
        self.assertIn('4 hari', row.body)
        self.assertEqual(self.env['clickerp.insight.workspace']._type(row), 'Pesanan Penjualan')
        result = self.press(row)
        run = row.run_ids
        self.assertEqual((result['open']['res_model'], run.state, row.active), ('sale.advance.payment.inv', 'confirm', True), 'membuka layar belum berarti fakturnya dibuat')
        again = self.press(row)
        self.assertEqual((again['run'], len(row.run_ids)), (run.id, 1), 'layar yang sama dilanjutkan')
        wizard = self.env['sale.advance.payment.inv'].with_user(self.sales).with_context(**result['open']['context']).create({'advance_payment_method': 'delivered'})
        wizard.create_invoices()
        self.env['clickerp.insight.workspace'].with_user(self.sales).get_detail(row.id)
        self.assertEqual((run.state, row.state), ('done', 'resolved'))
        self.assertTrue(row.acted_at)
        self.assertEqual(len(order.invoice_ids), 1)

    def test_screen_closed_without_saving(self):
        order = self.order()
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=4)
        row = self.mine('order_to_invoice', order, self.sales)
        self.press(row)
        order.sudo().date_order = fields.Datetime.now()
        self.evaluate('order_to_invoice', order)
        self.assertEqual((row.run_ids.state, row.state, bool(row.acted_at)), ('expired', 'resolved', False), 'tidak pernah disebut berhasil')

    def invoice(self, order, user=None, **vals):
        wizard = self.env['sale.advance.payment.inv'].with_user(user or self.sales).with_context(active_model='sale.order', active_id=order.id, active_ids=order.ids).create({'advance_payment_method': 'delivered', **vals})
        wizard.create_invoices()
        self.env.flush_all()
        return order.sudo().invoice_ids.sorted('id')[-1:]

    def old_order(self, **vals):
        order = self.order(**vals)
        order.sudo().order_line.tax_ids = [(5, 0, 0)]
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=4)
        return order

    def test_down_payment_then_again(self):
        """Menekan lagi sesudah uang muka dibuat tidak boleh galat, dan nilainya sudah dikurangi uang muka."""
        order = self.old_order()
        row = self.mine('order_to_invoice', order, self.sales)
        self.assertIn('200.000', row.body)
        self.press(row, key='satu')
        down = self.invoice(order, advance_payment_method='percentage', amount=50)
        down.action_post()
        self.assertEqual(order.invoice_status, 'to invoice')
        again = self.press(row, key='dua')
        self.assertEqual((again['state'], again['open'], row.run_ids.mapped('state')), ('done', False, ['done']))
        third = self.press(row, key='tiga')
        self.assertEqual((third['state'], len(row.run_ids)), ('confirm', 2), 'layar baru untuk sisanya')
        order.sudo().invoice_ids.invalidate_recordset()
        self.assertEqual(self.Engine._facts(order.sudo(), ['uninvoiced'])[order.id]['uninvoiced'], 100000)

    def test_someone_else_did_it(self):
        order = self.old_order()
        row = self.mine('order_to_invoice', order, self.sales)
        self.press(row)
        self.invoice(order, user=self.head)
        self.evaluate('order_to_invoice', order)
        self.assertEqual((row.state, row.run_ids.state, bool(row.acted_at)), ('resolved', 'expired', False), 'selesai, tetapi bukan karena dia')

    def test_returned_goods_are_not_billable(self):
        order = self.old_order()
        self.invoice(order).action_post()
        order.sudo().order_line.product_uom_qty = 1
        self.assertEqual(order.sudo().order_line.qty_to_invoice, -1)
        self.assertFalse(self.evaluate('order_to_invoice', order), 'yang diperlukan nota kredit')

    def test_service_billed_by_result(self):
        work = self.env['product.product'].create({'name': 'Jasa Insight', 'type': 'service', 'invoice_policy': 'delivery'})
        order = self.old_order(product=work)
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=60)
        order.sudo().order_line.qty_delivered = 2
        self.env.flush_all()
        self.assertEqual(order.invoice_status, 'to invoice')
        self.assertFalse(self.evaluate('order_to_invoice', order), 'baru selesai hari ini, bukan sejak 60 hari lalu')

    def test_approval_with_an_old_invoice(self):
        """Faktur yang sudah ada sebelum disetujui tidak boleh terbaca sebagai hasilnya."""
        self.env.ref('clickerp_insights.action_workflow').sudo().needs_approval = True
        order = self.old_order()
        self.invoice(order, advance_payment_method='percentage', amount=50).action_post()
        row = self.mine('order_to_invoice', order, self.sales)
        self.press(row)
        row.run_ids._decided(True, self.head)
        self.evaluate('order_to_invoice', order)
        self.assertEqual((row.run_ids.state, row.active, bool(row.acted_at)), ('confirm', True, False))
        self.assertTrue(self.press(row)['open'])
        self.invoice(order)
        self.env['clickerp.insight.workspace'].with_user(self.sales).get_detail(row.id)
        self.assertEqual((row.run_ids.state, row.state), ('done', 'resolved'))

    def test_screen_that_needs_approval(self):
        """Penyetuju tidak membuat faktur apa pun; pemohon melanjutkan layarnya sendiri."""
        self.env.ref('clickerp_insights.action_workflow').sudo().needs_approval = True
        order = self.order()
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=4)
        row = self.mine('order_to_invoice', order, self.sales)
        self.assertEqual(self.press(row)['state'], 'waiting')
        row.run_ids._decided(True, self.head)
        self.assertEqual((row.run_ids.state, len(order.invoice_ids)), ('confirm', 0))
        result = self.press(row)
        self.assertEqual((result['open']['res_model'], len(row.run_ids)), ('sale.advance.payment.inv', 1))

    def test_waits_for_delivery(self):
        """Barang yang ditagih menurut pengiriman dihitung sejak dikirim, bukan sejak dipesan."""
        self.goods.invoice_policy = 'delivery'
        self.stock(5)
        order = self.order()
        order.sudo().date_order = fields.Datetime.now() - timedelta(days=9)
        self.assertFalse(self.evaluate('order_to_invoice', order), 'belum dikirim')
        picking = order.sudo().picking_ids
        picking.action_assign()
        picking.move_ids.write({'quantity': 2, 'picked': True})
        picking.button_validate()
        self.assertEqual((order.invoice_status, picking.state), ('to invoice', 'done'))
        self.assertFalse(self.evaluate('order_to_invoice', order), 'baru dikirim hari ini')
        picking.move_ids.date = fields.Datetime.now() - timedelta(days=3)
        self.assertIn('3 hari', self.mine('order_to_invoice', order, self.sales).body)

    def test_mixed_scopes_are_refused(self):
        rule = self.env['clickerp.insight.rule'].with_user(self.director).create({
            'name': 'Campuran', 'subject': 'account.move', 'title': '{name}', 'conditions': {'match': 'all', 'groups': [{'match': 'all', 'negate': False, 'items': [{'fact': 'held', 'op': 'yes'}]}]},
            'audience_ids': [(0, 0, {'kind': 'owner', 'guidance': 'Periksa', 'action_id': self.env.ref('clickerp_insights.action_open').id})]})
        rule.with_user(self.director)._check_definition()
        registry.add_scope('account.move', 'uji', label='Lingkup Uji', base=[])
        self.addCleanup(registry.SCOPES.pop, ('account.move', 'uji'))
        registry.add_fact('account.move', 'uji', 'Uji', 'text', path='name', scope='uji')
        self.addCleanup(registry.FACTS['account.move'].pop, 'uji')
        rule.title = '{name} {uji}'
        with self.assertRaisesRegex(UserError, 'mencampur data'):
            rule._check_definition()


@tagged(*TAGS)
class TestWarehouse(OperationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.buyer = cls.person('Pembeli Murni Insight', 'role_supply')
        cls.team.add(cls.buyer)
        for user in (cls.supply, cls.supply_head):  # merangkap Pembelian dan Gudang
            user.group_ids += cls.env.ref('clickerp_roles.role_warehouse')

    def picking(self, days=-1, qty=2):
        picking = self.order(qty=qty).sudo().picking_ids
        picking.scheduled_date = fields.Datetime.now() + timedelta(days=days)
        return picking

    def test_late(self):
        picking = self.picking(days=2)
        self.assertFalse(self.evaluate('delivery_late', picking))
        picking.scheduled_date = fields.Datetime.now() - timedelta(days=2)
        self.assertEqual(self.who('delivery_late', picking), self.supply | self.supply_head | self.warehouse_head | self.sales, 'gudang dan penjualnya, bukan bagian lain')
        seller, keeper = self.mine('delivery_late', picking, self.sales), self.mine('delivery_late', picking, self.supply)
        self.assertEqual((seller.action_id.code, keeper.action_id.code), ('message', 'open'))
        opened = self.press(seller, values={'channel': 'email'})['open']
        self.assertEqual(opened['context']['default_partner_ids'], self.partner.ids)
        self.assertNotIn('button_validate', [w for m, w in registry.WORKFLOWS if m == 'stock.picking'], 'jumlah barang harus dilihat orang dulu')

    def test_returns_to_suppliers_are_not_deliveries(self):
        picking = self.picking(days=-2)
        self.assertTrue(self.evaluate('delivery_late', picking))
        picking.location_dest_id = self.env['stock.location'].search([('usage', '=', 'supplier')], limit=1)
        self.assertFalse(self.evaluate('delivery_late', picking))

    def test_early_morning_schedule(self):
        """Pukul 06.00 WIB masih tanggal kemarin menurut jam server."""
        self.company.sudo().tz = 'Asia/Jakarta'
        picking = self.picking()
        picking.scheduled_date = '2027-03-09 23:00:00'
        self.assertEqual(self.Engine._facts(picking, ['scheduled'])[picking.id]['scheduled'], '2027-03-10')

    def test_group_recipients_stop_at_their_quota(self):
        """Orang yang jatahnya penuh tidak diperiksa lagi, dan penggantinya tidak dicari ulang untuk setiap dokumen."""
        rule = self.rule('delivery_late')
        pickings = self.env['stock.picking'].union(*(self.picking(days=-2) for _i in range(8)))
        self.env.flush_all()
        Engine, asked = type(self.Engine), []
        origin = Engine._stand_ins
        with patch.object(Engine, '_stand_ins', lambda engine, user: asked.append(user.id) or origin(engine, user)):
            self.Engine._evaluate(rule, pickings)
        self.assertEqual(len(asked), len(set(asked)))
        self.assertEqual(self.env['clickerp.insight'].sudo().search_count([('rule_id', '=', rule.id), ('user_id', '=', self.supply.id)]), rule.max_per_user)

    def test_short(self):
        picking = self.picking(days=2, qty=4)
        self.assertEqual(self.who('delivery_short', picking), self.supply | self.supply_head | self.warehouse_head)
        row = self.mine('delivery_short', picking, self.supply)
        self.assertIn('Barang Insight (kurang 4', row.body)
        self.stock(1)
        result = self.press(row)
        self.assertEqual((result['ok'], result['state'], row.active), (False, 'failed', True), 'stoknya masih kurang, jadi bukan keberhasilan')
        self.assertIn('kurang 3', result['message'])
        self.assertIn('kurang 3', row.body, 'isinya ikut diperbarui')
        self.stock(10)
        result = self.press(row, key='lagi')
        self.assertEqual((result['ok'], picking.state, row.state), (True, 'assigned', 'resolved'))
        self.assertEqual(picking.move_ids.quantity, 4)
        self.assertFalse(self.evaluate('delivery_short', picking))

    def reorder(self, **vals):
        """Titik pesan ulang manual yang sudah di bawah batas."""
        buy = self.env['stock.rule'].search([('action', '=', 'buy'), ('company_id', '=', self.company.id)], limit=1).route_id
        return self.env['stock.warehouse.orderpoint'].create({'product_id': self.goods.id, 'location_id': self.warehouse.lot_stock_id.id, 'warehouse_id': self.warehouse.id, 'trigger': 'manual', 'product_min_qty': 5, 'product_max_qty': 20, 'route_id': buy.id, **vals})

    def drafts(self):
        return self.env['purchase.order.line'].sudo().search([('product_id', '=', self.goods.id), ('order_id.state', '=', 'draft')])

    def test_reorder(self):
        point = self.reorder()
        self.assertEqual(self.who('stock_reorder', point), self.supply | self.supply_head | self.warehouse_head | self.buyer, 'pembeli murni ikut, karena ia yang memesan')
        staff, head = self.mine('stock_reorder', point, self.supply), self.mine('stock_reorder', point, self.warehouse_head)
        self.assertEqual((staff.action_id.code, head.action_id.code, head.res_name), ('workflow', 'workflow', 'Barang Insight'))
        asked = self.press(head, key='a')
        self.assertEqual((asked['state'], bool(self.drafts())), ('ask', False))
        self.assertIn('20', asked['message'])
        self.assertIn('PT Pemasok Insight', asked['message'])
        done = self.press(head, key='a', confirmed=True)
        self.assertTrue(done['ok'], done)
        self.assertEqual((self.drafts().product_qty, self.drafts().order_id.state), (20, 'draft'))
        self.assertIn(self.drafts().order_id.name, head.run_ids[:1].result, 'riwayatnya menyebut pesanan yang dibuat')
        self.assertEqual(head.audience, self.env.ref('stock.group_stock_manager').full_name)
        again = self.press(head, key='b', confirmed=True)
        self.assertEqual((len(self.drafts()), self.drafts().product_qty), (1, 20), f'klik kedua tidak menambah pesanan: {again}')
        self.assertFalse(self.evaluate('stock_reorder', point))

    def test_purchasing_orders_from_its_own_card(self):
        point = self.reorder()
        row = self.mine('stock_reorder', point, self.supply)
        done = self.press(row, key='beli', confirmed=True)
        self.assertTrue(done['ok'], done)
        line = self.drafts()
        self.assertEqual((line.product_qty, line.order_id.state, line.order_id.user_id, line.partner_id), (20, 'draft', self.supply, self.vendor))
        self.assertIn(line.order_id.name, row.run_ids[:1].result)
        self.assertFalse(self.evaluate('stock_reorder', point))

    def test_purchasing_card_when_the_company_keeps_it_with_the_warehouse(self):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_roles.buyer_reorder', '0')
        row = self.mine('stock_reorder', self.reorder(), self.supply)
        result = self.press(row, confirmed=True)
        self.assertFalse(result['ok'])
        self.assertFalse(self.drafts())

    def test_reorder_point_cleaned_up_by_the_system(self):
        """Titik buatan sistem dihapus sesudah dipesan. Itu bukan "dokumennya dihapus"."""
        point = self.reorder()
        self.env.cr.execute('UPDATE stock_warehouse_orderpoint SET create_uid = 1 WHERE id = %s', [point.id])
        self.env.invalidate_all()
        row = self.mine('stock_reorder', point, self.warehouse_head)
        self.assertTrue(self.press(row, confirmed=True)['ok'])
        self.assertFalse(point.exists())
        self.assertEqual((row.state, row.close_reason), ('resolved', 'Sudah ditindaklanjuti'))

    def test_reorder_without_supplier(self):
        point = self.reorder()
        self.goods.sudo().seller_ids.unlink()
        row = self.mine('stock_reorder', point, self.warehouse_head)
        result = self.press(row, confirmed=True)
        self.assertEqual((result['ok'], result['state']), (False, 'blocked'))
        self.assertIn('Pemasok barang ini belum diisi', result['message'])

    def test_automatic_points_are_left_alone(self):
        self.assertFalse(self.evaluate('stock_reorder', self.reorder(trigger='auto')))


@tagged(*TAGS)
class TestBills(OperationCase):

    def test_due(self):
        self.company.sudo().match_policy = 'flag'
        self.assertFalse(self.evaluate('bill_due', self.bill(due=20)))
        bill = self.bill(due=2)
        self.assertEqual(self.who('bill_due', bill), self.accountant)
        row = self.mine('bill_due', bill, self.accountant)
        self.assertGreater(row.amount, 0, 'nilai tagihan tidak negatif di daftar')
        result = self.press(row)
        run = row.run_ids
        self.assertEqual((result['open']['res_model'], run.state), ('account.payment.register', 'confirm'))
        self.assertEqual(bill.payment_state, 'not_paid', 'tidak ada uang yang berpindah dari Insights')
        self.env['account.payment.register'].with_user(self.accountant).with_context(**result['open']['context']).create({})._create_payments()
        self.env['clickerp.insight.workspace'].with_user(self.accountant).get_detail(row.id)
        self.assertEqual((run.state, row.state), ('done', 'resolved'))

    def test_first_instalment(self):
        """Cicilan pertama yang jatuh tempo, walau cicilan terakhirnya masih lama."""
        bill = self.bill(due=40)
        self.assertFalse(self.evaluate('bill_due', bill))
        bill.sudo().button_draft()
        term = self.env['account.payment.term'].sudo().create({'name': 'Dua kali', 'line_ids': [(0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 31}), (0, 0, {'value': 'percent', 'value_amount': 50, 'nb_days': 90})]})
        bill.sudo().invoice_payment_term_id = term
        bill.sudo().action_post()
        self.assertGreater(bill.invoice_date_due, self.env.company._clickerp_local_day() + timedelta(days=30))
        self.assertTrue(self.evaluate('bill_due', bill))

    def test_context_names_the_right_document(self):
        self.assertEqual((registry.label_of(self.bill()), registry.label_of(self.order())), ('Tagihan Pemasok', 'Pesanan Penjualan'))

    def test_overdue_bill_never_opens_customer_reminder(self):
        channels = {c.code: c for c in self.Run.with_user(self.accountant)._message_channels(self.bill(due=-3))}
        self.assertEqual(channels['email'].open.__name__, '_open_mail')

    def test_held(self):
        self.company.sudo().match_policy = 'hold'
        order = self.purchase()
        order.sudo().button_confirm()
        bill = self.bill(due=2, purchase=order, qty=9)
        self.assertTrue(bill.match_hold)
        self.assertFalse(self.evaluate('bill_due', bill), 'yang ditahan tidak disuruh dibayar')
        self.assertEqual(self.who('bill_held', bill), self.supply, 'pembeli pesanannya')
        row = self.mine('bill_held', bill, self.supply)
        self.assertNotIn('?', row.body)
        self.assertTrue(self.press(row, 'activity', {'summary': 'Cocokkan jumlah', 'date': fields.Date.to_string(self.env.company._clickerp_local_day())})['ok'])
        ready = registry.WORKFLOWS[('account.move', 'action_register_payment')].ready
        self.assertIn('ditahan', ready(bill))

    def test_customer_rules_ignore_bills(self):
        self.assertFalse(self.evaluate('invoice_overdue', self.bill(due=-9)))


@tagged(*TAGS)
class TestTickets(OperationCase):

    def test_unassigned(self):
        ticket = self.ticket()
        self.assertFalse(self.evaluate('ticket_unassigned', ticket))
        self.back(ticket, days=2)
        self.assertEqual(self.who('ticket_unassigned', ticket), self.service_head)
        row = self.mine('ticket_unassigned', ticket, self.service_head)
        self.assertTrue(self.press(row, values={'user_id': self.agent.id})['ok'])
        self.assertEqual((ticket.user_id, row.state), (self.agent, 'resolved'))

    def test_days_follow_the_company_clock(self):
        """Umur dihitung dari pergantian tanggal di jam perusahaan, bukan pukul 07.00 WIB."""
        self.company.sudo().tz = 'Asia/Jakarta'
        ticket, line = self.promised(self.agent)
        with freeze_time('2035-03-05 18:30:00'):       # 6 Maret 01.30 WIB
            for moment, days in (('2035-03-05 17:30:00', 0), ('2035-03-05 16:30:00', 1), ('2035-03-04 16:30:00', 2)):
                self.assertEqual(days_since(ticket, fields.Datetime.to_datetime(moment)), days, moment)
            line.deadline = '2035-03-07 16:00:00'      # 7 Maret 23.00 WIB, besok
            self.assertEqual(self.who('ticket_due', ticket), self.agent)

    def test_target(self):
        ticket, line = self.promised(self.agent)
        for days, expected in ((5, False), (1, True)):
            line.deadline = fields.Datetime.now() + timedelta(days=days)
            self.assertEqual(self.who('ticket_due', ticket), self.agent if expected else self.env['res.users'], days)
        line.deadline = fields.Datetime.now() - timedelta(days=1)
        row = self.mine('ticket_due', ticket, self.agent)
        self.assertEqual(row.priority, 'urgent')
        line._cron_fail_overdue()
        self.assertEqual((line.status, ticket.sla_failed, ticket.sla_deadline), ('failed', True, False))
        row = self.mine('ticket_due', ticket, self.agent)
        self.assertEqual(row.priority, 'urgent', 'tidak turun begitu targetnya terlewat')
        self.assertNotIn('tidak ada data', row.title)
        line.reached_on = fields.Datetime.now()
        self.assertFalse(self.evaluate('ticket_due', ticket), 'tahapnya sudah tercapai, walau terlambat')

    def promised(self, user):
        """Tiket dengan satu target layanan."""
        ticket = self.ticket(user_id=user.id)
        stage = self.env['clickerp.helpdesk.stage'].sudo().search([], limit=1)
        sla = self.env['clickerp.helpdesk.sla'].sudo().create({'name': 'Target uji', 'team_id': ticket.team_id.id, 'stage_id': stage.id, 'time_hours': 8})
        ticket.sla_ids.unlink()
        return ticket, self.env['clickerp.helpdesk.ticket.sla'].sudo().create({'ticket_id': ticket.id, 'sla_id': sla.id, 'deadline': fields.Datetime.now() + timedelta(days=5)})


@tagged(*TAGS)
class TestSummaries(OperationCase):

    def summary(self, user, domain, code='helpdesk_unassigned', model='clickerp.helpdesk.ticket'):
        return self.env['clickerp.insight'].sudo().create({'user_id': user.id, 'code': code, 'title': 'Ringkasan uji', 'severity': 'warning', 'res_model': model, 'domain': domain, 'count': 2,
                                                           'rule_id': self.rule(code).id, 'domain_id': self.rule(code).domain_id.id, 'priority': 'normal', 'rank': 29})

    def shown(self, row):
        user = row.user_id
        self.env['ir.config_parameter'].sudo().set_str(f'clickerp_insights.last_refresh.{user.id}', fields.Datetime.to_string(fields.Datetime.now()))
        feed = [i['id'] for i in self.env['clickerp.insight'].with_user(user).get_feed()['items']]
        page = [i['id'] for i in self.env['clickerp.insight.workspace'].with_user(user).get_page('inbox', {'search': 'Ringkasan uji'})['items']]
        self.assertEqual(row.id in feed, row.id in page, 'lampu dan daftar sejalan')
        return row.id in feed

    def test_hidden_only_when_every_document_is_listed(self):
        one, two = self.ticket(), self.ticket(name='Tombol macet')
        row = self.summary(self.service_head, [('id', 'in', [one.id, two.id])])
        self.assertTrue(self.shown(row))
        self.back(one, days=2)
        self.evaluate('ticket_unassigned', one)
        self.assertTrue(self.shown(row), 'satu dokumen belum tampil sendiri')
        self.back(two, days=2)
        mine = self.evaluate('ticket_unassigned', two).filtered(lambda r: r.user_id == self.service_head)
        self.assertFalse(self.shown(row))
        self.assertTrue(row.active, 'barisnya tetap ada untuk Analitik')
        mine.with_user(self.service_head).snooze(3)
        self.assertFalse(self.shown(row), 'yang Anda tunda tidak muncul lagi lewat ringkasannya')
        mine.with_user(self.service_head).ignore('Bukan urusan kami')
        self.assertTrue(self.shown(row), 'yang diabaikan tidak lagi mewakili dokumennya')

    def test_other_reasons_do_not_hide(self):
        """Rekomendasi lain pada dokumen yang sama bukan pengganti ringkasannya."""
        ticket, line = TestTickets.promised(self, self.service_head)
        line.deadline = fields.Datetime.now()
        self.assertTrue(self.evaluate('ticket_due', ticket))
        self.assertTrue(self.shown(self.summary(self.service_head, [('id', '=', ticket.id)])))

    def test_covers_name_real_rules(self):
        known = set(self.env['clickerp.insight.rule'].sudo().search([]).mapped('code'))
        for code, rules in registry.COVERS.items():
            self.assertLessEqual({code, *rules}, known)


@tagged(*TAGS)
class TestRevision(OperationCase):

    def old(self):
        """Keadaan sebelum pembaruan: versi pertama tanpa pesan ke pemasok."""
        rule = self.rule('po_late')
        rule.sudo().audience_ids[0].write({'action_id': self.env.ref('clickerp_insights.action_activity').id, 'alternative_ids': [(6, 0, self.env.ref('clickerp_insights.action_open').ids)]})
        self.env.cr.execute('UPDATE clickerp_insight_rule SET current_version_id = NULL WHERE id = %s', [rule.id])
        self.env.cr.execute('UPDATE clickerp_insight SET version_id = NULL WHERE rule_id = %s', [rule.id])
        self.env.cr.execute('DELETE FROM clickerp_insight_rule_version WHERE rule_id = %s', [rule.id])
        self.env.invalidate_all()
        rule.action_activate()
        params = self.env['ir.config_parameter'].sudo()
        params.set_str(DONE, ','.join(k for k in params.get_str(DONE).split(',') if k != 'po_late@2'))
        return rule

    def test_untouched_rule_is_updated_once(self):
        rule = self.old()
        self.assertEqual(len(rule.version_ids), 1)
        self.env['clickerp.insight.rule']._install_defaults()
        self.assertEqual((rule.audience_ids[0].action_id.code, len(rule.version_ids), rule.has_changes, rule.state), ('message', 2, False, 'active'))
        rule.with_user(self.director).audience_ids[0].action_id = self.env.ref('clickerp_insights.action_activity')
        self.env['clickerp.insight.rule']._install_defaults()
        self.assertEqual(rule.audience_ids[0].action_id.code, 'activity', 'tidak dipasang dua kali')

    def test_changed_rule_is_left_alone(self):
        rule = self.old()
        rule.with_user(self.director).impact = 'Versi kami sendiri'
        self.env['clickerp.insight.rule']._install_defaults()
        self.assertEqual((rule.audience_ids[0].action_id.code, len(rule.version_ids)), ('activity', 1))
