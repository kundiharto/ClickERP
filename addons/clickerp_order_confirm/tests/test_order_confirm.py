import base64
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.clickerp_wa_hub.tests.common import WaCase

SIGN = base64.b64encode(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='))


class ConfirmSetup:

    @classmethod
    def setup_confirm(cls):
        env = cls.env
        cls.company = env.company
        env['clickerp.sale.control'].search([]).unlink()
        cls.control = env['clickerp.sale.control'].create({'company_id': cls.company.id, 'confirm_mode': 'all'})
        cls.keu = new_test_user(env, 'ko_keuangan', 'account.group_account_invoice', name='Kania Keuangan', email='keuangan@contoh.test', tz='Asia/Jakarta')
        cls.control.confirm_handler_ids = cls.keu
        cls.tiki = env['clickerp.expedition'].create({'name': 'Kirim Cepat Uji'})
        cls.partner.write({'email': 'toko@contoh.test', 'street': 'Jl. Uji 1', 'city': 'Kota Contoh'})
        cls.ongkir = env['product.product'].create({'name': 'Biaya Kirim', 'type': 'service', 'list_price': 50, 'taxes_id': [(5, 0, 0)]})

    def order(self, send=True, user=None, **vals):
        order = self._order(user or self.sales_a, expedition_id=self.tiki.id, **vals)
        if send:
            order.action_quotation_sent()
        return order

    def request(self, order, user=None):
        order.with_user(user or self.sales_a).action_order_confirm_request()
        return order.order_confirm_id

    def wizard(self, order, user=None, **vals):
        user = user or self.keu
        action = order.with_user(user).action_order_confirm_send()
        wizard = self.env['clickerp.order.confirm.send'].with_user(user).browse(action['res_id'])
        if vals:
            wizard.write(vals)
        return wizard

    def through(self, order, channel='self'):
        """Sampai menunggu jawaban pelanggan."""
        self.request(order)
        self.wizard(order, channel=channel).action_send()
        return order.order_confirm_id


@tagged('post_install', '-at_install', 'clickerp_order_confirm')
class TestOrderConfirm(ConfirmSetup, WaCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_confirm()

    # ------------------------------------------------------------------ gerbang
    def test_off_by_default_changes_nothing(self):
        self.control.unlink()
        self.assertEqual(self.env['clickerp.sale.control'].new({}).confirm_mode, 'off')
        order = self.order(send=False)
        self.assertFalse(order.order_confirm_hold)
        order.with_user(self.sales_a).action_confirm()
        self.assertEqual(order.state, 'sale')

    def test_cannot_confirm_before_the_customer_agrees(self):
        order = self.order()
        self.assertTrue(order.order_confirm_hold)
        for user in (self.sales_a, self.keu, self.manager, self.env.ref('base.user_admin')):
            with self.assertRaisesRegex(UserError, 'Minta Penagihan'):
                order.with_user(user).action_confirm()
        self.request(order)
        with self.assertRaisesRegex(UserError, 'belum dikirim'):
            order.with_user(self.sales_a).action_confirm()
        self.wizard(order, channel='self').action_send()
        with self.assertRaisesRegex(UserError, 'belum menjawab'):
            order.with_user(self.sales_a).action_confirm()
        order.with_user(self.keu).action_order_confirm_yes()
        self.assertEqual((order.order_confirm_state, order.state, order.order_confirm_hold), ('confirmed', 'sent', False))
        self.assertEqual(order.order_confirm_id.answered_by, self.keu)
        order.with_user(self.keu).action_confirm()   # Keuangan murni, tanpa hak Penjualan
        self.assertEqual((order.state, order.order_confirm_state), ('sale', 'confirmed'))

    def test_confirming_many_at_once_names_the_blocked_one(self):
        free, held = self.order(client_order_ref='PO-1'), self.order()
        self.control.confirm_skip_with_po = True
        with self.assertRaisesRegex(UserError, held.name):
            (free | held).with_user(self.sales_a).action_confirm()
        free.with_user(self.sales_a).action_confirm()
        self.assertEqual(free.state, 'sale')

    def test_which_orders_need_it(self):
        order = self.order()   # 2 x 1000
        self.control.write({'confirm_mode': 'above', 'confirm_min_amount': order.amount_total})
        order.invalidate_recordset()
        self.assertFalse(order.order_confirm_hold)
        self.control.confirm_min_amount = order.amount_total - 1
        order.invalidate_recordset()
        self.assertTrue(order.order_confirm_hold)
        self.partner.order_confirm_exempt = True
        order.invalidate_recordset()
        self.assertFalse(order.order_confirm_hold)

    def test_foreign_currency_limit_uses_company_currency(self):
        other = self.env['res.currency'].create({'name': 'XUJ', 'symbol': 'X'})
        pricelist = self.env['product.pricelist'].create({'name': 'Uji asing', 'currency_id': other.id})
        self.env['res.currency.rate'].create({'currency_id': other.id, 'company_id': self.company.id, 'name': '2020-01-01', 'rate': 0.001})
        order = self.order(pricelist_id=pricelist.id, order_line=[Command.create({'product_id': self.product.id, 'product_uom_qty': 1, 'price_unit': 10})])
        self.control.write({'confirm_mode': 'above', 'confirm_min_amount': 5000})   # 10 asing = 10.000
        self.assertEqual(order.currency_id, other)
        self.assertTrue(order.order_confirm_hold)

    def test_system_and_automatic_orders_are_not_held(self):
        order = self.order()
        order.sudo().action_confirm()
        self.assertEqual(order.state, 'sale')

    # ------------------------------------------------------------------ minta penagihan
    def test_request_from_a_draft_locks_it_and_tasks_the_handler(self):
        order = self.order(send=False)
        record = self.request(order)
        self.assertEqual((order.state, record.state, record.user_id, record.amount_total), ('sent', 'requested', self.sales_a, order.amount_total))
        self.assertEqual(order.activity_ids.user_id, self.keu)
        with self.assertRaises(UserError):
            order.with_user(self.sales_a).order_line.product_uom_qty = 9
        with self.assertRaisesRegex(UserError, 'sudah diminta'):
            order.with_user(self.sales_a).action_order_confirm_request()

    def test_without_chosen_handlers_all_of_finance_works(self):
        self.control.confirm_handler_ids = False
        self.assertTrue(self.order().with_user(self.keu).order_confirm_handler)
        self.assertFalse(self.order().with_user(self.sales_a).order_confirm_handler)
        order = self.order()
        self.request(order)
        self.assertIn(self.keu, order.activity_ids.user_id)

    def test_only_handlers_send_and_answer(self):
        order = self.order()
        self.request(order)
        for user in (self.sales_a, self.manager, self.finance):
            with self.assertRaises(AccessError):
                order.with_user(user).action_order_confirm_send()
        self.wizard(order, channel='self').action_send()
        for method in ('action_order_confirm_yes', 'action_order_confirm_no'):
            with self.assertRaises(AccessError):
                getattr(order.with_user(self.sales_a), method)()
        with self.assertRaises(AccessError):
            order.with_user(self.sales_a)._order_confirm_revision('x')

    def test_sales_who_is_also_handler_sends_in_one_go(self):
        self.control.confirm_handler_ids = self.sales_a
        action = self.order(send=False).with_user(self.sales_a).action_order_confirm_request()
        self.assertEqual(action['res_model'], 'clickerp.order.confirm.send')

    def test_records_cannot_be_forged(self):
        order = self.order()
        Confirmation = self.env['clickerp.order.confirmation']
        with self.assertRaises(AccessError):
            Confirmation.with_user(self.sales_a).create({'order_id': order.id, 'company_id': self.company.id, 'currency_id': order.currency_id.id, 'state': 'confirmed'})
        record = self.request(order)
        for user in (self.sales_a, self.keu, self.manager):
            with self.assertRaises(AccessError):
                record.with_user(user).write({'state': 'confirmed'})
        with self.assertRaises(AccessError):
            record.unlink()

    # ------------------------------------------------------------------ isi pesan
    def test_message_carries_everything_that_used_to_be_retyped(self):
        order = self.order()
        order.action_draft()
        order.write({'order_line': [Command.create({'product_id': self.ongkir.id, 'product_uom_qty': 1})]})
        order.order_line[0].quote_stock_status = 'Indent 45 hari'
        body = None
        self.request(order)
        body = self.wizard(order).body
        for text in (order.name, 'Mesin Kopi (2 ', 'Indent 45 hari', 'Kirim Cepat Uji', 'Jl. Uji 1', 'Kota Contoh', 'sudah termasuk biaya kirim', 'non-PPN', 'Kania Keuangan', '*YA*', '*TIDAK*', self.partner.name):
            self.assertIn(text, body)
        self.assertNotIn('- Biaya Kirim', body)
        self.assertNotIn('{{', body.replace('{{tautan}}', ''))

    def test_message_does_not_claim_shipping_or_tax_wrongly(self):
        tax = self.env['account.tax'].create({'name': 'Pajak uji', 'amount': 10, 'type_tax_use': 'sale'})
        order = self.order(order_line=[Command.create({'product_id': self.product.id, 'product_uom_qty': 1, 'tax_ids': [Command.set(tax.ids)]})])
        self.request(order)
        wizard = self.wizard(order)
        self.assertIn('sudah termasuk pajak', wizard.body)
        self.assertNotIn('biaya kirim', wizard.body)
        self.assertIn('Tidak ada baris biaya kirim', wizard.checks)

    def test_missing_data_is_pointed_out_but_does_not_block(self):
        order = self.order()
        order.action_draft()
        order.expedition_id = False
        self.partner.write({'street': False, 'city': False, 'phone': False})
        self.request(order)
        wizard = self.wizard(order)
        for text in ('Ekspedisi belum dipilih', 'Alamat pengiriman belum lengkap', 'telepon penerima kosong'):
            self.assertIn(text, wizard.checks)
        self.assertNotIn('{{', wizard.body.replace('{{tautan}}', ''))

    def test_expedition_follows_the_last_order_of_the_customer(self):
        self.order()
        self.assertEqual(self._order(self.sales_a).expedition_id, self.tiki)
        self.tiki.active = False
        self.assertFalse(self._order(self.sales_a).expedition_id)

    # ------------------------------------------------------------------ jalur kirim
    def _map_keu(self):
        self._map(self.keu)
        self._allow(self.keu, self.inbox_finance, is_default_for_user=True)

    def test_whatsapp_from_the_finance_number_for_another_persons_order(self):
        self._map_keu()
        order = self.order()
        self.request(order)
        wizard = self.wizard(order)
        self.assertFalse(wizard.wa_problem)
        self.assertEqual((wizard.channel, wizard.inbox_id), ('whatsapp', self.inbox_finance))
        before = len(order.message_ids.filtered(lambda m: self.partner in m.partner_ids))
        wizard.action_send()
        record = order.order_confirm_id
        self.assertEqual((record.state, record.channel, record.wa_log_id.sent_via_inbox_id), ('sent', 'whatsapp', self.inbox_finance))
        self._work()
        self.assertEqual(len(self.omni.sends), 1)
        self.assertIn(order.name, self.omni.sends[0]['body']['text'])
        self.assertEqual(len(order.message_ids.filtered(lambda m: self.partner in m.partner_ids)), before)   # tidak ikut mengirim email

    def test_right_to_whatsapp_ends_with_the_confirmation(self):
        self._map_keu()
        order = self.order()
        self.assertFalse(self._evaluate(self.keu, order, self.inbox_finance, 'transactional')['allowed'])
        self.request(order)
        self.assertTrue(self._evaluate(self.keu, order, self.inbox_finance, 'transactional')['allowed'])
        self.wizard(order, channel='self').action_send()
        order.with_user(self.keu).action_order_confirm_yes()
        self.assertFalse(self._evaluate(self.keu, order, self.inbox_finance, 'transactional')['allowed'])

    def test_email_reaches_the_customer(self):
        order = self.order()
        self.request(order)
        wizard = self.wizard(order, channel='email')
        self.assertTrue(wizard.wa_problem)   # belum dipasangkan dengan nomor mana pun
        wizard.action_send()
        record = order.order_confirm_id
        self.assertEqual((record.state, record.channel), ('sent', 'email'))
        message = record.mail_message_id
        self.assertEqual((message.partner_ids, message.author_id), (self.partner, self.keu.partner_id))
        self.assertIn(order.name, message.subject)
        self.assertIn('<strong>YA</strong>', message.body)
        self.assertNotIn('{{', message.body)
        self.assertNotIn('*', message.body)

    def test_customer_text_is_escaped_in_email(self):
        self.partner.street = 'Jl. <img src=x onerror=alert(1)>'
        order = self.order()
        self.request(order)
        self.wizard(order, channel='email').action_send()
        self.assertNotIn('<img', order.order_confirm_id.mail_message_id.body)

    def test_both_channels_at_once(self):
        self._map_keu()
        order = self.order()
        self.request(order)
        self.wizard(order, channel='both').action_send()
        record = order.order_confirm_id
        self.assertEqual(record.channel, 'both')
        self.assertTrue(record.wa_log_id and record.mail_message_id)

    def test_a_channel_that_cannot_work_is_replaced(self):
        order = self.order()
        self.request(order)
        self.assertEqual(self.wizard(order).channel, 'email')      # WhatsApp belum siap
        self.partner.email = False
        self.assertEqual(self.wizard(order).channel, 'self')       # dua-duanya belum siap
        with self.assertRaisesRegex(UserError, 'Alamat email'):
            self.wizard(order, channel='email').action_send()
        with self.assertRaisesRegex(UserError, 'WhatsApp belum dapat dikirim'):
            self.wizard(order, channel='whatsapp').action_send()
        self.assertEqual(order.order_confirm_state, 'requested')
        self.control.confirm_channel = 'both'
        self.partner.email = 'toko@contoh.test'
        self.assertEqual(self.wizard(order).channel, 'email')

    def test_trial_mode_is_never_counted_as_sent(self):
        self._map_keu()
        self.bind_sale.dispatch_mode = 'dry_run'
        order = self.order()
        self.request(order)
        action = self.wizard(order, channel='whatsapp').action_send()
        self.assertEqual((action['params']['type'], order.order_confirm_state), ('warning', 'requested'))
        self.wizard(order, channel='both').action_send()
        self.assertEqual((order.order_confirm_state, order.order_confirm_id.channel), ('sent', 'email'))
        record = order.order_confirm_id
        self.wizard(order, channel='whatsapp').action_send()   # kiriman uji coba tidak menggugurkan yang sungguh terkirim
        self.assertEqual((order.order_confirm_id, record.state), (record, 'sent'))

    def test_failed_whatsapp_is_shown_on_the_order(self):
        self._map_keu()
        order = self.order()
        self.through(order, 'whatsapp')
        order.order_confirm_id.wa_log_id._apply_status('failed', error='x', message='Nomor tidak terdaftar')
        order.invalidate_recordset()
        self.assertIn('Nomor tidak terdaftar', order.order_confirm_problem)

    def test_portal_link_follows_the_public_address(self):
        order = self.order()
        self.request(order)
        self.assertIn('{{tautan}}', self.wizard(order).body)
        self.wizard(order, channel='email').action_send()
        self.assertIn('https://erp.uji.test/my/orders/%s' % order.id, order.order_confirm_id.mail_message_id.body)
        self.assertNotIn('access_token', order.order_confirm_id.body)
        with patch.dict('os.environ', {'PUBLIC_BASE_URL': ''}):
            wizard = self.wizard(order)
            self.assertFalse(wizard.link_available)
            self.assertNotIn('tautan', wizard.body)

    def test_whatsapp_carries_the_same_portal_link(self):
        self._map_keu()
        order = self.order(require_signature=True)
        self.request(order)
        self.wizard(order, channel='both').action_send()
        self._work()
        sent = self.omni.sends[0]['body']['text']
        self.assertIn('Anda juga dapat menyetujuinya di sini: https://erp.uji.test/wa/l/', sent)
        self.assertNotIn('{{', sent)
        self.assertIn('https://erp.uji.test/my/orders/%s' % order.id, order.order_confirm_id.mail_message_id.body)

    def test_whatsapp_without_public_address_has_no_link(self):
        self._map_keu()
        order = self.order(require_signature=True)
        self.request(order)
        with patch.dict('os.environ', {'PUBLIC_BASE_URL': ''}):
            self.wizard(order, channel='whatsapp').action_send()
            self._work()
        sent = self.omni.sends[0]['body']['text']
        self.assertNotIn('http', sent)
        self.assertNotIn('di sini', sent)
        self.assertIn('*YA*', sent)

    def test_stock_that_ran_out_since_sending_is_pointed_out(self):
        goods = self.env['product.product'].create({'name': 'Barang Stok Uji', 'is_storable': True, 'list_price': 1000})
        stock = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1).lot_stock_id
        self.env['stock.quant']._update_available_quantity(goods, stock, 5)
        order = self.order(order_line=[Command.create({'product_id': goods.id, 'product_uom_qty': 2})])
        self.assertNotIn('Stok berubah', '\n'.join(order._order_confirm_checks()))
        self.env['stock.quant']._update_available_quantity(goods, stock, -5)
        self.env.invalidate_all()
        checks = '\n'.join(order._order_confirm_checks())
        self.assertIn('Stok berubah', checks)
        self.assertIn('Barang Stok Uji', checks)

    # ------------------------------------------------------------------ jawaban
    def test_reply_wakes_the_handler_without_deciding(self):
        self._map_keu()
        order = self.order()
        record = self.through(order, 'whatsapp')
        record.wa_log_id._note_reply(fields.Datetime.now(), 'Ya, tapi jumlahnya salah.')
        self.assertEqual((record.state, bool(record.replied_at)), ('sent', True))
        self.assertEqual((order.activity_ids.user_id, order.activity_ids.date_deadline), (self.keu, fields.Date.context_today(order)))

    def test_email_reply_wakes_the_handler_but_colleagues_do_not(self):
        order = self.order()
        record = self.through(order, 'email')
        order.message_post(body='catatan', message_type='email', author_id=self.sales_a.partner_id.id)
        self.assertFalse(record.replied_at)
        order.message_post(body='YA', message_type='email', author_id=self.partner.id)
        self.assertTrue(record.replied_at)

    def test_reminder_when_nobody_answers(self):
        self.control.confirm_remind_days = 2
        order = self.order()
        self.through(order)
        self.assertEqual(order.activity_ids.date_deadline, fields.Date.context_today(order.with_user(self.keu)) + timedelta(days=2))
        self.control.confirm_remind_days = 0
        other = self.order()
        self.through(other)
        self.assertFalse(other.activity_ids)

    def test_no_returns_it_to_sales_and_revision_starts_over(self):
        order = self.order()
        first = self.through(order)
        answer = self.env['clickerp.order.confirm.answer'].with_user(self.keu).browse(order.with_user(self.keu).action_order_confirm_no()['res_id'])
        with self.assertRaisesRegex(UserError, 'Tulis'):
            answer.action_save()
        answer.note = 'Jumlahnya 3 unit'
        answer.action_save()
        self.assertEqual((order.order_confirm_state, order.order_confirm_note, order.activity_ids.user_id), ('revision', 'Jumlahnya 3 unit', self.sales_a))
        with self.assertRaises(UserError):
            order.with_user(self.sales_a).action_confirm()
        order.with_user(self.sales_a).action_quote_revise()
        order.with_user(self.sales_a).order_line.product_uom_qty = 3
        self.request(order)
        second = order.order_confirm_id
        self.assertNotEqual(first, second)
        self.assertEqual((first.state, second.state, second.revision), ('revision', 'requested', 1))

    def test_one_click_less_when_wanted(self):
        self.control.confirm_auto = True
        order = self.order()
        self.through(order)
        order.with_user(self.keu).action_order_confirm_yes()
        self.assertEqual(order.state, 'sale')

    def test_bypass_only_by_named_people_with_a_reason(self):
        order = self.order()
        with self.assertRaises(AccessError):
            order.with_user(self.sales_a)._order_confirm_bypass('buru-buru')
        self.control.confirm_bypass_ids = self.manager
        wizard = self.env['clickerp.order.confirm.answer'].with_user(self.manager).browse(order.with_user(self.manager).action_order_confirm_bypass()['res_id'])
        with self.assertRaisesRegex(UserError, 'alasannya'):
            wizard.action_save()
        wizard.note = 'Sudah tanda tangan kontrak'
        wizard.action_save()
        self.assertEqual((order.state, order.order_confirm_state, order.order_confirm_id.answered_by), ('sale', 'bypassed', self.manager))

    # ------------------------------------------------------------------ isi berubah
    def test_changing_the_address_after_yes_asks_again(self):
        order = self.order()
        first = self.through(order)
        order.with_user(self.keu).action_order_confirm_yes()
        other = self.env['res.partner'].create({'name': 'Gudang Dua', 'parent_id': self.partner.id, 'type': 'delivery', 'street': 'Jl. Uji 2'})
        order.with_user(self.sales_a).partner_shipping_id = other
        self.assertEqual((first.state, order.order_confirm_state), ('void', 'requested'))
        self.assertTrue(order.order_confirm_hold)
        self.assertEqual(order.activity_ids.user_id, self.keu)

    def test_yes_for_an_outdated_message_is_refused(self):
        order = self.order()
        self.through(order)
        order.sudo().order_line.product_uom_qty = 5   # pilihan pelanggan di portal berjalan sebagai sistem
        with self.assertRaisesRegex(UserError, 'Kirim Ulang'):
            order.with_user(self.keu).action_order_confirm_yes()
        self.wizard(order, channel='self').action_send()
        order.with_user(self.keu).action_order_confirm_yes()
        self.assertFalse(order.order_confirm_hold)

    def test_unrelated_changes_keep_the_answer(self):
        order = self.order()
        record = self.through(order)
        order.with_user(self.keu).action_order_confirm_yes()
        order.with_user(self.sales_a).write({'client_order_ref': 'ABC', 'expedition_id': self.tiki.id})
        self.assertEqual(record.state, 'confirmed')

    def test_revising_or_cancelling_voids_it(self):
        order, other = self.order(), self.order()
        first, second = self.through(order), self.through(other)
        order.with_user(self.sales_a).action_quote_revise()
        other.with_user(self.sales_a).action_cancel()
        self.assertEqual((first.state, second.state), ('void', 'void'))
        self.assertFalse((order | other).activity_ids)

    def test_switching_it_off_midway_lets_orders_through(self):
        order = self.order()
        record = self.request(order)
        self.control.confirm_mode = 'off'
        order.invalidate_recordset()
        order.with_user(self.sales_a).action_confirm()
        self.assertEqual((order.state, record.state, len(order.activity_ids)), ('sale', 'void', 0))

    # ------------------------------------------------------------------ pengaturan
    def test_who_may_change_the_rules(self):
        boss = new_test_user(self.env, 'ko_penyetuju', 'clickerp_sale_control.group_terms_approver')
        self.control.with_user(boss).confirm_auto = True
        for name in ('confirm_handler_ids', 'confirm_bypass_ids'):
            with self.assertRaises(AccessError):
                self.control.with_user(boss).write({name: [Command.link(boss.id)]})
        with self.assertRaises(AccessError):
            self.control.with_user(self.manager).confirm_mode = 'off'
        with self.assertRaises(AccessError):
            self.partner.with_user(self.manager).order_confirm_exempt = True
        self.partner.with_user(boss).order_confirm_exempt = True

    def test_other_companies_have_their_own_rule(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Uji'})
        self.env.user.company_ids |= other
        order = self.env['sale.order'].with_company(other).create({'partner_id': self.partner.id, 'company_id': other.id})
        self.assertFalse(order.order_confirm_hold)


@tagged('post_install', '-at_install', 'clickerp_order_confirm')
class TestOrderConfirmPortal(ConfirmSetup, WaCase, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_confirm()

    def _sign(self, order):
        url = f'/my/orders/{order.id}/accept?access_token={order._portal_ensure_token()}&quote_version={order.quote_revision}'
        return self.make_jsonrpc_request(url, {'name': 'Pembeli Uji', 'signature': SIGN.decode()})

    def _page(self, order):
        return self.url_open(f'/my/orders/{order.id}?access_token={order._portal_ensure_token()}').text

    def test_customer_signs_only_after_the_check_and_that_is_the_answer(self):
        order = self.order(require_signature=True)
        self.assertNotIn('modalaccept"', self._page(order).replace('id="modalaccept"', ''))
        self.assertIn('setelah kami memeriksanya', self._page(order))
        self.assertIn('error', self._sign(order))
        self.assertEqual(order.state, 'sent')
        self.through(order)
        self.assertNotIn('setelah kami memeriksanya', self._page(order))
        self.assertNotIn('error', self._sign(order))
        order.invalidate_recordset()
        self.assertEqual((order.state, order.order_confirm_state, order.order_confirm_id.answered_via), ('sale', 'confirmed', 'portal'))
        self.assertFalse(order.activity_ids)

    def test_signing_any_time_when_allowed(self):
        self.control.confirm_portal = 'always'
        order = self.order(require_signature=True)
        self.assertNotIn('error', self._sign(order))
        order.invalidate_recordset()
        self.assertEqual((order.state, order.order_confirm_id.answered_via), ('sale', 'portal'))


@tagged('post_install', '-at_install', 'clickerp_order_confirm')
class TestExpeditionInWarehouse(ConfirmSetup, WaCase):
    """Gudang melihat ekspedisi pilihan pelanggan tanpa bertanya, dan resinya terbaca sales."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_confirm()
        cls.control.confirm_mode = 'off'
        cls.gudang = new_test_user(cls.env, 'ko_gudang', 'base.group_user,stock.group_stock_user', email='gudang@contoh.test')
        cls.goods = cls.env['product.product'].create({'name': 'Barang Kirim Uji', 'type': 'consu', 'is_storable': True})
        cls.env['stock.quant']._update_available_quantity(cls.goods, cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1).lot_stock_id, 5)

    def shipped(self):
        order = self.order(order_line=[Command.create({'product_id': self.goods.id, 'product_uom_qty': 1, 'price_unit': 10})])
        order.with_user(self.sales_a).action_confirm()
        return order, order.picking_ids.with_user(self.gudang)

    def test_expedition_reaches_the_delivery(self):
        order, picking = self.shipped()
        self.assertEqual(picking.expedition_id.name, 'Kirim Cepat Uji')
        self.assertIn('expedition_id', picking.get_view(view_type='form')['arch'])
        html = self.env['ir.actions.report'].with_user(self.gudang)._render_qweb_html('stock.report_deliveryslip', picking.ids)[0].decode()
        self.assertIn('Kirim Cepat Uji', html)

    def test_waybill_number_is_read_by_sales(self):
        order, picking = self.shipped()
        picking.move_ids.quantity = 1
        picking.button_validate()
        picking.expedition_ref = 'JP-0099'
        self.assertEqual(order.with_user(self.sales_a).expedition_ref, 'JP-0099', 'boleh diisi sesudah barang berangkat')

    def test_print_button_gives_the_delivery_slip(self):
        self.company.external_report_layout_id = self.env.ref('web.external_layout_standard')
        _order, picking = self.shipped()
        self.assertEqual(picking.do_print_picking()['report_name'], 'stock.report_deliveryslip')
        receipt = self.env['stock.picking'].create({'picking_type_id': self.env['stock.picking.type'].search([('code', '=', 'incoming'), ('company_id', '=', self.company.id)], limit=1).id})
        self.assertEqual(receipt.do_print_picking()['report_name'], 'stock.report_picking')

    def test_the_courier_list_is_kept_by_managers(self):
        Courier = self.env['clickerp.expedition']
        for user in (self.sales_a, self.keu):
            with self.assertRaises(AccessError):
                Courier.with_user(user).create({'name': 'Kurir Karangan'})
        self.assertTrue(Courier.with_user(self.manager).create({'name': 'Kurir Resmi Uji'}))

    def test_known_couriers_get_their_code(self):
        guess = self.env['clickerp.expedition']._guess
        for name, expected in {
                'JNE - Oke': ('courier', 'jne', 'OKE'), 'JNE - COD': ('courier', 'jne', False), 'Lion Parcel': ('courier', 'lion', False), 'TIKI': ('courier', 'tiki', False), 'JNT - CARGO': ('courier', 'jnt', 'CARGO'), 'Sicepat Ekspres': ('courier', 'sicepat', False), 'UPS Express': ('courier', 'ups', False),
                'POS INDONESIA': ('courier', 'pos', False), 'KAI-LOGISTIK': ('courier', 'kai', False), 'Antaraja': ('courier', 'anteraja', False), 'Cargo (Sea Freight)': ('cargo', False, False), 'pick up': ('pickup', False, False),
                'COD': ('other', False, False), 'Postur Uji': ('courier', False, False)}.items():
            self.assertEqual(guess(name), expected, name)
        mine = self.env['clickerp.expedition'].create({'name': 'JNE - Uji', 'code': 'jne_khusus'})
        self.assertEqual((mine.code, mine.service), ('jne_khusus', 'UJI'), 'yang diisi orang tidak diganti')
