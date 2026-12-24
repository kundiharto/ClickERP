import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_wa_hub.lib import text

from .common import Response, WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestDryRunAndComposer(WaCase):
    """Kelompok 4b: uji coba tidak pernah menghubungi OmniCRM; composer terisi sendiri dan tidak menimpa editan."""

    def test_dry_run_never_calls_http(self):
        self.bind_sale.dispatch_mode = 'dry_run'
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual(log.state, 'dry_run')
        self.assertFalse(self.omni.calls)
        self.assertFalse(self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', log.id)]))
        self.assertFalse(log.link_ids)
        self.assertEqual(self.order_a.state, 'draft')

    def test_default_mode_is_safe(self):
        self.assertEqual(self.env['clickerp.wa.model.binding'].default_get(['dispatch_mode'])['dispatch_mode'], 'dry_run')

    def test_disabled_module(self):
        self.bind_sale.dispatch_mode = 'disabled'
        self.assertFalse(self.order_a.with_user(self.sales_a).wa_enabled)
        self.assertFalse(self._composer(self.order_a, self.sales_a).can_send)

    def test_autofill_and_body(self):
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertEqual((wizard.phone, wizard.contact_name), ('+6281234567890', 'Toko Sinar'))
        self.assertIn(self.order_a.name, wizard.body)
        self.assertIn('{{tautan}}', wizard.body)
        self.assertFalse([p for p in text.raw_placeholders(wizard.body) if 'tautan' not in p])

    def test_manual_edit_survives_template_change(self):
        wizard = self._composer(self.order_a, self.sales_a)
        wizard.body = 'Teks saya sendiri'
        wizard.tone = 'formal'
        wizard._onchange_content()
        self.assertEqual(wizard.body, 'Teks saya sendiri')
        self.assertTrue(wizard.kept_edit)
        wizard.action_use_template()
        self.assertTrue(wizard.body.startswith('Yth.'))
        self.assertFalse(wizard.is_edited)

    def test_linter(self):
        wizard = self._composer(self.order_a, self.sales_a)
        for vals, word in (({'phone': '123'}, 'tidak valid'), ({'phone': '081234567890', 'body': 'Halo {{nama_kota}}'}, '{{nama_kota}}'), ({'body': ' '}, 'kosong')):
            wizard.write(vals)
            self.assertFalse(wizard.can_send)
            self.assertIn(word, wizard.lint)

    def test_double_click_sends_once(self):
        wizard = self._composer(self.order_a, self.sales_a)
        wizard.action_send()
        wizard.action_send()
        self.assertEqual(len(self._logs(self.order_a)), 1)

    def test_stock_facts_pick_template(self):
        if 'is_storable' not in self.product._fields:
            self.skipTest('modul stok tidak terpasang')
        goods = self.env['product.product'].create({'name': 'Grinder', 'type': 'consu', 'is_storable': True, 'list_price': 10})
        order = self._order(self.sales_a, order_line=[(0, 0, {'product_id': goods.id, 'product_uom_qty': 1})])
        self.assertEqual(self._composer(order, self.sales_a).template_id, self.env.ref('clickerp_wa_hub.template_quotation_indent'))
        self.env['stock.quant']._update_available_quantity(goods, order.warehouse_id.lot_stock_id, 5)
        self.env.invalidate_all()
        self.assertEqual(self._composer(order, self.sales_a).template_id, self.env.ref('clickerp_wa_hub.template_quotation_ready'))

    def test_invoice_templates_follow_due_date(self):
        for due, name in ((3, 'before'), (0, 'today'), (-7, 'overdue')):
            wizard = self._composer(self._invoice(self.finance, due), self.finance)
            self.assertEqual(wizard.template_id, self.env.ref(f'clickerp_wa_hub.template_invoice_{name}'))
            self.assertEqual(wizard.inbox_id, self.inbox_finance)
            self.assertTrue(wizard.can_send, wizard.lint)
        self.assertIn('Konfirmasi', self._composer(self._invoice(self.finance, post=False), self.finance).lint)

    def test_generic_document(self):
        wizard = self._composer(self.partner, self.sales_a)
        self.assertEqual(wizard.template_id, self.env.ref('clickerp_wa_hub.template_generic'))

    def test_intent_only_changes_the_suggestion(self):
        """Template tindak lanjut hanya disarankan bila layarnya dibuka untuk itu."""
        Composer = self.env['clickerp.wa.composer'].with_user(self.sales_a).with_context(wa_intent='followup')
        for record, name in ((self.partner, 'customer_checkin'), (self.order_a, 'quotation_followup')):
            with self.subTest(template=name):
                wizard = Composer.browse(Composer.action_open(record._name, record.id)['res_id'])
                self.assertEqual(wizard.template_id, self.env.ref(f'clickerp_wa_hub.template_{name}'))
                self.assertFalse(wizard.lint)

    def test_official_channel_window(self):
        tpl = self.env.ref('clickerp_wa_hub.template_quotation_ready')
        self.inbox_a.channel_type = 'official_api'
        self.assertFalse(tpl._channel_mode(self.inbox_a, False))
        self.assertEqual(tpl._channel_mode(self.inbox_a, True), 'text')
        self.env['clickerp.wa.template'].search([('binding_id', '=', self.bind_sale.id)]).write({'official_name': 'penawaran_v1'})
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertEqual(wizard.channel_mode, 'official')
        wizard.body += ' tambahan'
        self.assertIn('template resmi', wizard.lint.lower())
        wizard.action_use_template()
        wizard.action_send()
        self._work()
        template = self.omni.sends[0]['body']['template']
        self.assertEqual((template['name'], template['params'][0]), ('penawaran_v1', 'Toko Sinar'))
        self.assertNotIn('text', self.omni.sends[0]['body'])

    def test_business_hours_schedule(self):
        self.env['clickerp.wa.template'].search([]).write({'respect_business_hours': True})
        self.inbox_a.write({'business_hour_from': 0, 'business_hour_to': 0.01, 'business_sunday': True})
        log = self._send(self.order_a, self.sales_a)
        self.assertTrue(log.scheduled_at)
        self._work()
        self.assertFalse(self.omni.sends)
        with self.later(days=2):
            self._work()
        self.assertEqual(len(self.omni.sends), 1)


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestStop(WaCase):
    """Kelompok 5: STOP dua tingkat (K5)."""

    def setUp(self):
        super().setUp()
        self.preference = self.env['clickerp.wa.contact.preference'].create({'phone_e164': '0812-3456-7890'})
        self.promo = self.env['clickerp.wa.template'].create({'name': 'Promo', 'binding_id': self.bind_sale.id, 'message_category': 'marketing', 'body': 'Promo untuk {{nama}}'})
        self.inbox_a.allow_marketing = True

    def test_marketing_opt_out(self):
        self.preference.marketing_opt_out = True
        wizard = self._composer(self.order_a, self.sales_a)
        self.assertEqual(wizard.message_category, 'negotiation')
        self.assertTrue(wizard.can_send, wizard.lint)
        self.assertNotIn(self.promo, wizard.candidate_template_ids)
        wizard.template_id = self.promo
        wizard.action_use_template()
        self.assertIn('promosi', wizard.lint)
        with self.assertRaises(UserError):
            wizard.action_send()
        self.assertTrue(self._composer(self._invoice(self.finance), self.finance).can_send, 'pesan transaksi tetap boleh')

    def test_hard_dnc_blocks_everything(self):
        self.preference.transactional_opt_out = True
        for record, user in ((self.order_a, self.sales_a), (self._invoice(self.finance), self.finance)):
            wizard = self._composer(record, user)
            self.assertFalse(wizard.can_send)
            self.assertIn('Semua pesan diblokir', wizard.lint)
            with self.assertRaises(UserError):
                wizard.action_send()

    def test_stop_after_queue_cancels(self):
        log = self._send(self.order_a, self.sales_a)
        self.preference.transactional_opt_out = True
        self._work()
        self.assertEqual((log.state, log.error_code), ('cancelled', 'hard_dnc'))
        self.assertFalse(self.omni.sends)


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestMatchAndReconcile(WaCase):
    """Kelompok 6: kontak ganda tidak ditebak, dan status tertinggal dicocokkan berkala."""

    def test_ambiguous_waits_for_human(self):
        self.omni.contacts = [{'id': 'lama', 'name': 'Toko Lama', 'phone_e164': '+6281234567890', 'updated_at': '2025-01-01'},
                              {'id': 'baru', 'name': 'Toko Sinar', 'phone_e164': '+6281234567890', 'updated_at': '2026-12-01'}]
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual(log.state, 'needs_contact')
        self.assertFalse(self.omni.sends)
        self.assertEqual({c['id'] for c in json.loads(log.contact_candidates_json)}, {'lama', 'baru'})
        with self.assertRaises(AccessError):
            log.with_user(self.sales_b).action_choose_contact('baru')
        with self.assertRaises(UserError):
            log.with_user(self.sales_a).action_choose_contact('asing')
        action = self.order_a.with_user(self.sales_a).action_wa_history()
        line = self.env['clickerp.wa.history'].with_user(self.sales_a).browse(action['res_id']).line_ids
        line.candidate_ids.filtered(lambda c: c.contact_ref == 'baru').action_choose()
        self._work()
        self.assertEqual(self.omni.sends[0]['body']['contact_id'], 'baru')
        self.assertEqual(log.state, 'accepted')

    def test_ambiguous_flag_alone_is_respected(self):
        """Bendera `ambiguous` dari server menahan pesan walau hanya satu kandidat terlihat."""
        reply = Response(200, {'data': {'ambiguous': True, 'match_count': 2, 'contact_id': None, 'candidates': [{'id': 'lama', 'name': 'Lama', 'updated_at': 'x'}]}})
        self.omni.fail = [reply]
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual(log.state, 'needs_contact')

    def test_ambiguous_at_send_time(self):
        details = {'candidates': [{'id': 'a', 'name': 'A'}, {'id': 'b', 'name': 'B'}]}
        self.omni.fail = [Response(200, {'data': {'match_count': 0, 'candidates': []}}), Response(409, {'error': {'code': 'contact_ambiguous', 'details': details}})]
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual((log.state, len(json.loads(log.contact_candidates_json))), ('needs_contact', 2))

    def test_reconcile(self):
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual(log.state, 'accepted')
        self.omni.messages[log.omnicrm_message_id].update(status='read', stamps={'sent_at': '2026-12-23T03:32:10.000Z', 'read_at': '2026-12-23T03:35:40.000Z'})
        self.env['clickerp.wa.dispatch.log']._cron_reconcile()
        self.assertEqual(log.state, 'read')
        self.assertEqual((str(log.sent_at), str(log.read_at)), ('2026-12-23 03:32:10', '2026-12-23 03:35:40'))
        self.assertEqual(self.order_a.state, 'sent', 'penawaran ditandai terkirim setelah pesan benar-benar keluar')
        calls = len(self.omni.calls)
        self.env['clickerp.wa.dispatch.log']._cron_reconcile()
        self.assertEqual(len(self.omni.calls), calls, 'pesan yang sudah dibaca baru diperiksa lagi dua jam kemudian, hanya untuk mencari balasan')
        self.omni.messages[log.omnicrm_message_id]['stamps']['replied_at'] = '2026-12-23T04:00:00.000Z'
        with self.later(hours=3):
            self.env['clickerp.wa.dispatch.log']._cron_reconcile()
        self.assertTrue(log.replied_at)


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestLogProtection(WaCase):
    """Kelompok 9b: log tidak dapat diubah, penghapusan perlu hak khusus, dan tanpa AI."""

    def test_immutable(self):
        log = self._send(self.order_a, self.sales_a)
        for user in (self.sales_a, self.wa_admin, self.env.ref('base.user_admin')):
            with self.assertRaises(AccessError):
                log.with_user(user).write({'rendered_body_snapshot': 'x'})
            with self.assertRaises(AccessError):
                log.with_user(user).with_context(wa_internal=True).write({'state': 'read'})
        for call in (lambda: log.sudo().unlink(), lambda: log.sudo().write({'active': False})):
            with self.assertRaises(AccessError):
                call()

    def test_snapshot_hides_token(self):
        log = self._send(self.order_a, self.sales_a)
        event = self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', log.id)])
        token = json.loads(event.payload_json)['text'].split('/wa/l/')[1].split()[0]
        self.assertNotIn(token, log.rendered_body_snapshot)
        self.assertNotIn(token, ','.join(log.link_ids.mapped('token_hash')))
        self._work()
        self.assertFalse(event.payload_json, 'isi pesan dibuang dari antrean setelah terkirim')

    def test_delete_needs_right_and_reason(self):
        log = self._send(self.order_a, self.sales_a)
        self._work()
        for user in (self.sales_a, self.wa_admin):
            with self.assertRaises(AccessError):
                log.with_user(user)._soft_delete('salah kirim')
        remover = new_test_user(self.env, 'wa_remover', 'clickerp_wa_hub.group_wa_delete_dispatch_log')
        with self.assertRaises(UserError):
            log.with_user(remover)._soft_delete('  ')
        self.env['clickerp.wa.forget.log'].with_user(remover).create({'log_id': log.id, 'reason': 'salah kirim'}).action_confirm()
        self.assertEqual((log.active, log.deleted_by_id, log.delete_reason), (False, remover, 'salah kirim'))
        self.assertTrue(log.exists())
        self.assertEqual(self.order_a.wa_message_count, 0)

    def test_history_visible_to_document_reader(self):
        self._send(self.order_a, self.sales_a)
        with self.assertRaises(AccessError):
            self.order_a.with_user(self.sales_b).action_wa_history()
        self.sales_b.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')
        action = self.order_a.with_user(self.sales_b).action_wa_history()
        line = self.env['clickerp.wa.history'].with_user(self.sales_b).browse(action['res_id']).line_ids
        self.assertEqual((line.sent_by, line.can_operate, line.can_delete), ('Rina Sales', False, False))
        with self.assertRaises(AccessError):
            line.action_cancel()

    def test_history_line_cannot_point_elsewhere(self):
        """Baris riwayat palsu tidak membuka log dokumen lain."""
        log = self._send(self.order_a, self.sales_a)
        history = self.env['clickerp.wa.history'].with_user(self.sales_b).create({'res_model': 'sale.order', 'res_id': self.order_b.id})
        line = self.env['clickerp.wa.history.line'].with_user(self.sales_b).create({'history_id': history.id, 'log_ref': log.id})
        with self.assertRaises(AccessError):
            line.action_open_thread()

    def test_zero_ai(self):
        """Seluruh jalur kirim berjalan tanpa kunci AI dan tanpa satu pun panggilan ke gateway AI."""
        gateway = patch.object(type(self.env['clickerp.ai.service']), 'complete')  # satu-satunya pintu ke penyedia AI
        complete = gateway.start()
        self.addCleanup(gateway.stop)
        log = self._send(self.order_a, self.sales_a)
        self._work()
        self.assertEqual(log.state, 'accepted')
        complete.assert_not_called()

    def test_ai_tools_cannot_write(self):
        for name in ('clickerp.wa.composer', 'clickerp.wa.dispatch.log', 'clickerp.wa.inbox.permission', 'clickerp.wa.user.mapping'):
            self.assertIn(name, WRITE_DENIED_MODELS)
