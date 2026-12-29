from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from .common import StageCase


@tagged('post_install', '-at_install', 'clickerp_payment_stage')
class TestStage(StageCase):

    def test_01_half_now_half_when_ready(self):
        """Alur lengkap: DP ditagih dan dibayar, barang datang, pelunasan ditagih, lunas, lalu dikirim."""
        order = self.staged()
        stages = order.pay_stage_ids
        self.assertEqual(stages.mapped('amount'), [100000, 100000])
        self.assertEqual(self.states(order), ['to_bill', 'waiting'])
        task = self.tasks(order)
        self.assertEqual((len(task), task.user_ids), (1, self.accountant))
        self.assertIn('50%', task.name)
        deposit = self.bill_stage(order)
        self.assertEqual((deposit.amount_total, deposit.invoice_payment_term_id.id), (100000, False))
        self.env['sale.order']._cron_sync_stages()
        self.assertEqual((self.states(order), task.state), (['billed', 'waiting'], '1_done'), 'tugasnya selesai begitu fakturnya terbit')
        self.pay(deposit)
        self.assertEqual(self.states(order), ['paid', 'waiting'])
        with self.assertRaisesRegex(UserError, 'Belum ada tahap'):
            order.with_user(self.accountant).action_bill_stage()
        self.receive(self.buy({self.cable: 2}))
        order.picking_ids.action_assign()
        self.sync()
        self.assertEqual(self.states(order), ['paid', 'to_bill'])
        final = self.bill_stage(order)
        self.assertEqual(final.amount_total, 100000, 'uang mukanya sudah dipotong')
        self.assertEqual(final.invoice_date_due, order.pay_stage_ids[-1].due_date)
        self.assertEqual(self.states(order), ['paid', 'billed'])
        self.assertEqual(order.invoice_status, 'invoiced')
        self.assertTrue(order.picking_ids.stage_note)
        self.pay(final)
        self.assertEqual(self.states(order), ['paid', 'paid'])
        self.assertIn('boleh dikirim', ' '.join(order.picking_ids.message_ids.mapped('body')))
        self.ship(order)
        self.assertEqual(order.delivery_status, 'full')

    def test_02_amounts_follow_the_order_and_never_drift(self):
        order = self.staged(self.term('Sepertiga', (33.33, 'order', 0), (33.33, 'ready', 0), (33.34, 'delivered', 0)), qty=1)
        order.order_line.price_unit = 100001
        self.assertEqual(sum(order.pay_stage_ids.mapped('amount')), order.amount_total)

    def test_03_goods_delivered_by_quantity_policy(self):
        """Barang yang ditagih menurut jumlah terkirim tetap bisa ditagih sebelum berangkat."""
        self.cable.invoice_policy = 'delivery'
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        self.pay(self.bill_stage(order))
        final = self.bill_stage(order)
        self.assertEqual(final.amount_total, 100000)
        self.pay(final)
        self.assertEqual(self.states(order), ['paid', 'paid'])

    def test_04_one_payment_can_cover_several_stages(self):
        order = self.staged()
        invoice = order._create_invoices()
        self.assertFalse(invoice.invoice_payment_term_id)
        invoice.action_post()
        self.assertEqual(self.states(order), ['billed', 'billed'])
        self.pay(invoice)
        self.assertEqual(self.states(order), ['paid', 'paid'])

    def test_05_no_double_billing(self):
        order = self.staged()
        order.with_user(self.accountant).action_bill_stage()
        with self.assertRaisesRegex(UserError, 'faktur draf'):
            order.with_user(self.accountant).action_bill_stage()
        with self.assertRaises(AccessError):
            order.with_user(self.sales).action_bill_stage()

    # ------------------------------------------------------------------ arti barang siap
    def test_10_partly_ready_is_not_ready(self):
        self.have(self.cable, 1)
        order = self.staged()
        self.sync()
        self.assertEqual(self.states(order)[1], 'waiting')
        self.have(self.cable, 1)
        order.picking_ids.action_assign()
        self.sync()
        self.assertEqual(self.states(order)[1], 'to_bill')

    def test_11_goods_outside_the_sellable_place_do_not_count(self):
        place = self.env['stock.location'].create({'name': 'Penerimaan Uji', 'usage': 'internal', 'location_id': self.stock.id, 'sale_ready': False})
        self.env['stock.quant'].sudo()._update_available_quantity(self.cable, place, 5)
        order = self.staged()
        order.picking_ids.action_assign()
        self.sync()
        self.assertEqual((self.states(order)[1], order.order_line.supply_state), ('waiting', 'open'))

    def test_12_packed_rule(self):
        self.control.stage_ready_rule = 'packed'
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        self.assertEqual(self.states(order)[1], 'waiting')
        order.picking_ids.move_line_ids.result_package_id = self.env['stock.package'].create({'name': 'Koli Uji'})
        self.sync()
        self.assertEqual(self.states(order)[1], 'to_bill')

    def test_13_quality_rule(self):
        self.control.stage_ready_rule = 'checked'
        order = self.staged()
        check = self.env['clickerp.quality.check'].sudo().create({'product_id': self.cable.id, 'picking_id': order.picking_ids.id, 'required': True, 'title': 'Cek Uji'})
        self.have(self.cable, 2)
        order.picking_ids.action_assign()
        self.sync()
        self.assertEqual(self.states(order)[1], 'waiting')
        check.quality_state = 'pass'
        self.env['sale.order']._cron_sync_stages()
        self.assertEqual(self.states(order)[1], 'to_bill')

    def test_14_service_is_marked_by_a_person(self):
        service = self.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'list_price': 100000, 'invoice_policy': 'order'})
        order = self.staged(product=service)
        self.sync()
        stage = order.pay_stage_ids[-1]
        self.assertEqual(stage.state, 'waiting')
        with self.assertRaises(AccessError):
            stage.with_user(self.sales).action_mark_reached()
        stage.with_user(self.head).action_mark_reached()
        self.assertEqual((stage.state, stage.reached_uid), ('to_bill', self.head))

    # ------------------------------------------------------------------ pengiriman
    def test_20_delivery_waits_for_the_balance(self):
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        picking = order.picking_ids
        self.assertTrue(picking.stage_note)
        self.assertNotIn('100', picking.stage_note.replace(order.name, ''), 'Gudang tidak melihat nilainya')
        self.assertFalse(picking.stage_held, 'bawaannya hanya peringatan')
        self.control.stage_hold_delivery = True
        picking.invalidate_recordset()
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, 'pembayaran pelanggan belum diterima'):
            picking.with_user(self.keeper).button_validate()
        wizard = self.env['clickerp.delivery.without.dp'].with_user(self.keeper).create({'picking_id': picking.id, 'reason': 'Izin direktur'})
        self.assertIn(order.name, wizard.dp_note)
        wizard.action_confirm()
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, 'done')
        self.assertIn('Izin direktur', ' '.join(order.message_ids.mapped('body')))

    def test_21_before_shipping_always_holds(self):
        self.have(self.cable, 2)
        order = self.staged(self.term('Lunas dulu', (100, 'ship', 0)))
        self.sync()
        self.assertTrue(order.picking_ids.stage_held)
        self.pay(self.bill_stage(order))
        self.env.invalidate_all()
        self.assertFalse(order.picking_ids.stage_held or order.picking_ids.stage_note)

    def test_22_ordinary_terms_are_untouched(self):
        self.have(self.cable, 2)
        order = self.staged(self.env.ref('account.account_payment_term_30days'))
        self.sync()
        self.assertFalse(order.pay_stage_ids or order.pay_stage_plan or order.picking_ids.stage_note or self.tasks(order))
        self.assertEqual(order._create_invoices().invoice_payment_term_id, order.payment_term_id)

    def test_23_after_delivery_and_after_handover(self):
        self.have(self.cable, 2)
        order = self.staged(self.term('Proyek', (50, 'order', 0), (40, 'delivered', 14), (10, 'handover', 0)))
        self.sync()
        self.assertFalse(order.picking_ids.stage_note, 'tahap setelah terkirim tidak menahan pengiriman')
        self.ship(order)
        self.assertEqual(self.states(order), ['to_bill', 'to_bill', 'waiting'])
        stage = order.pay_stage_ids[1]
        self.assertEqual((stage.due_date - self.company._clickerp_local_day(stage.reached_at)).days, 14)
        order.install_project_id = self.env['project.project'].create({'name': 'Instalasi Uji', 'install_handover_date': '2026-12-01 03:00:00'})
        self.env['sale.order']._cron_sync_stages()
        self.assertEqual(self.states(order)[2], 'to_bill')

    def test_24_full_deposit_still_holds_a_strict_term(self):
        self.have(self.cable, 2)
        order = self.staged(self.term('DP 30 lunas kirim', (30, 'order', 0), (70, 'ship', 0)), confirm=False)
        order.prepayment_percent = 1.0
        order.action_confirm()
        self.sync()
        self.assertEqual(order.pay_stage_ids.mapped('event'), ['order'])
        self.assertTrue(order.picking_ids.stage_held)
        self.pay(self.bill_stage(order))
        self.env.invalidate_all()
        self.assertFalse(order.picking_ids.stage_held)

    def test_25_returned_goods_are_not_billed_again(self):
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        self.pay(self.bill_stage(order))
        final = self.bill_stage(order)
        self.pay(final)
        self.ship(order)
        refund = final._reverse_moves([{'invoice_date': final.invoice_date}])
        refund.invoice_line_ids.filtered(lambda l: l.price_subtotal < 0).unlink()
        refund.invoice_line_ids.quantity = 1
        refund.action_post()
        self.env['sale.order']._cron_sync_stages()
        self.assertEqual(self.states(order), ['paid', 'paid'])

    def test_26_delivery_fee_is_not_waited_for(self):
        self.have(self.cable, 2)
        fee = self.env['product.product'].create({'name': 'Ongkos Kirim Uji', 'type': 'service', 'list_price': 10000})
        order = self.staged(self.term('Setelah kirim', (50, 'order', 0), (50, 'delivered', 14)), confirm=False)
        order.order_line = [Command.create({'product_id': fee.id, 'product_uom_qty': 1, 'price_unit': 10000, 'tax_ids': [Command.clear()]})]
        order.action_confirm()
        self.sync()
        self.ship(order)
        self.assertEqual(self.states(order)[1], 'to_bill')

    def test_27_confirmed_again_after_cancelling(self):
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        self.assertEqual(self.states(order), ['to_bill', 'to_bill'])
        order._action_cancel()
        self.env['stock.quant'].sudo()._update_available_quantity(self.cable, self.stock, -2)
        order.action_draft()
        self.tasks(order).write({'state': '1_canceled'})
        order.action_confirm()
        self.assertEqual(self.states(order), ['to_bill', 'waiting'], 'barangnya sudah tidak ada')
        self.assertFalse(order.stage_told_at)
        self.assertEqual(len(self.tasks(order).filtered(lambda t: t.state not in ('1_done', '1_canceled'))), 1)

    def test_28_amounts_include_tax(self):
        tax = self.env['account.tax'].create({'name': 'PPN Uji 11', 'amount': 11, 'price_include_override': 'tax_excluded'})
        self.have(self.cable, 2)
        order = self.staged(confirm=False)
        order.order_line.tax_ids = tax
        order.action_confirm()
        self.sync()
        first = self.bill_stage(order)
        self.assertEqual((order.amount_total, first.amount_total), (222000, 111000))
        self.pay(first)
        second = self.bill_stage(order)
        self.assertEqual(second.amount_total, 111000)
        self.pay(second)
        self.assertEqual(self.states(order), ['paid', 'paid'])

    # ------------------------------------------------------------------ terkunci
    def test_30_locked_for_everyone(self):
        order = self.staged()
        stage = order.pay_stage_ids[0]
        for user in (self.sales, self.head, self.accountant):
            for change in (lambda s: s.write({'share': 0.1}), lambda s: s.write({'reached_at': False}), lambda s: s.unlink()):
                with self.assertRaises(AccessError), self.cr.savepoint():
                    change(stage.with_user(user))
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.env['clickerp.sale.stage'].with_user(user).create({'order_id': order.id, 'event': 'ready', 'share': 1})

    def test_31_new_term_rebuilds_but_keeps_what_happened(self):
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        when = order.pay_stage_ids[1].reached_at
        order.payment_term_id = self.term('Baru', (30, 'order', 0), (70, 'ready', 0))
        self.assertEqual([round(s.share, 2) for s in order.pay_stage_ids], [0.3, 0.7])
        self.assertEqual(order.pay_stage_ids[1].reached_at, when)
        order.payment_term_id = self.env.ref('account.account_payment_term_30days')
        self.assertFalse(order.pay_stage_ids)

    def test_32_approver_sets_a_staged_term(self):
        """Sales minta 30 hari, penyetuju memberi DP 40% dan lunas saat barang siap; itulah yang terkunci saat dikonfirmasi."""
        self.control.write({'payment_term_id': self.env.ref('account.account_payment_term_immediate').id})
        chief = self.person('Penyetuju Termin Uji', 'role_sales')
        self.control.approver_ids = chief
        order = self.staged(self.env.ref('account.account_payment_term_30days'), confirm=False)
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.sales).browse(order.with_user(self.sales).action_request_exception()['res_id'])
        wizard.reason_note = 'Pelanggan lama'
        wizard.action_submit()
        request = order.exception_ids.with_user(chief)
        with Form(request) as form:
            form.ok_term_id = self.term('Lunas saat siap', (100, 'ready', 0))
            form.ok_dp_percent = 0.4
        request.action_approve()
        order.with_user(self.sales).action_confirm()
        self.assertEqual([(s.event, round(s.share, 2)) for s in order.pay_stage_ids], [('order', 0.4), ('ready', 0.6)])
        with self.assertRaisesRegex(UserError, 'Ajukan Termin'), self.cr.savepoint():
            order.with_user(self.sales).write({'payment_term_id': self.env.ref('account.account_payment_term_30days').id, 'prepayment_percent': 0})

    def test_35_looser_stages_need_approval(self):
        """DP dan harinya sama, tetapi yang lunas sebelum barang berangkat lebih sedikit."""
        strict, soft = self.term('DP 30 kirim', (30, 'order', 0), (70, 'ship', 0)), self.term('DP 30 siap', (30, 'order', 0), (70, 'ready', 0))
        three, two = self.term('50 40 10', (50, 'order', 0), (40, 'ready', 0), (10, 'handover', 0)), self.term('50 50', (50, 'order', 0), (50, 'handover', 0))
        for standard, asked in ((strict, soft), (three, two)):
            self.control.payment_term_id = standard
            order = self.staged(asked, confirm=False)
            self.assertIn('Perlu persetujuan', order.control_note or '', asked.name)
            order.payment_term_id = standard
            self.assertFalse(order.control_note)

    def test_33_cancelled_and_copied(self):
        order = self.staged()
        self.assertFalse(order.copy().pay_stage_ids)
        order._action_cancel()
        self.assertEqual(self.states(order), [False, False])

    def test_34_forms_open_for_everyone(self):
        self.have(self.cable, 2)
        order = self.staged()
        self.sync()
        for user in (self.sales, self.head, self.accountant):
            Form(order.with_user(user))
        Form(order.picking_ids.with_user(self.keeper))
        html = self.env['ir.qweb']._render('sale.sale_order_portal_content', {'sale_order': order, 'report_type': 'html', 'is_html_empty': lambda v: not v})
        self.assertIn('Jadwal pembayaran', str(html))
