"""Satu pengajuan untuk penawaran yang tertahan karena harga sekaligus syaratnya, dengan dua keputusan yang tetap terpisah."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M, PricingCommon

SALESMAN = 'sales_team.group_sale_salesman'
TERMS, PRICE = 'clickerp_sale_control.group_terms_approver', 'clickerp_pi_pricing.group_discount_approver'


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestJointRequest(PricingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.seller = new_test_user(cls.env, 'bersama_sales', f'base.group_user,{SALESMAN},clickerp_pi_core.group_pi_sales', email='bersama_sales@example.com')
        cls.price_boss = new_test_user(cls.env, 'bersama_harga', f'base.group_user,{PRICE}', email='bersama_harga@example.com')
        cls.terms_boss = new_test_user(cls.env, 'bersama_termin', 'base.group_user', email='bersama_termin@example.com')
        cls.both = new_test_user(cls.env, 'bersama_dua', f'base.group_user,{PRICE}', email='bersama_dua@example.com')
        cls.env.ref(TERMS).user_ids = [Command.clear()]
        Control = cls.env['clickerp.sale.control']
        Control.search([]).unlink()
        cls.term60 = cls.env['account.payment.term'].create({'name': '60 hari uji', 'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 60})]})
        cls.control = Control.create({'company_id': cls.company.id, 'payment_term_id': cls.env.ref('account.account_payment_term_30days').id})
        cls.control.approver_ids = cls.terms_boss | cls.both

    def setUp(self):
        super().setUp()
        self.product = self.make_product('Mesin Uji Bersama', list_price=20 * M, taxes_id=[(5, 0, 0)])
        self.sheet(self.product, cost=8 * M)
        self.order = self.quote(term=self.term60)
        self.floor = self.order.order_line._quote_limit()['limit']
        self.order.order_line.price_unit = self.low = round(self.floor * 0.97)
        self.order.invalidate_recordset()

    def quote(self, price=20 * M, term=None, **vals):
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, **vals, 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': price})]})
        if term:
            order.payment_term_id = term
        return order

    def window(self, order=None, method='action_request_exception'):
        action = getattr((order or self.order).with_user(self.seller), method)()
        return self.env[action['res_model']].with_user(self.seller).browse(action['res_id'])

    def submit(self, order=None, note='Pelanggan lama, proyek besar', approve=False):
        wizard = self.window(order)
        with Form(wizard) as form:
            form.reason_code = 'competitor'
            form.competitor_ref = 'Toko Sebelah Uji'
            form.reason_note = note
        result = wizard.action_submit_approve() if approve else wizard.action_submit()
        order = order or self.order
        order.invalidate_recordset()
        return order.sudo().discount_ids[:1], order.sudo().exception_ids[:1], result

    # ------------------------------------------------------------------ mengajukan
    def test_01_one_window_makes_both_requests(self):
        for method in ('action_request_exception', 'action_request_discount'):
            wizard = self.window(method=method)
            self.assertEqual(wizard._name, 'clickerp.quotation.discount.wizard', 'kedua tombol membuka jendela yang sama')
            self.assertIn('pelunasan 60 hari', wizard.terms_summary)
        wizard.reason_code = 'strategic'
        with self.assertRaisesRegex(UserError, 'catatan'), self.cr.savepoint():
            wizard.action_submit()
        discount, terms, result = self.submit()
        self.assertEqual((discount.state, terms.state), ('pending', 'pending'))
        self.assertEqual((discount.reason_note, terms.reason_note), ('Pelanggan lama, proyek besar',) * 2, 'satu catatan untuk keduanya')
        self.assertEqual((discount.submitter_id, terms.submitter_id), (self.seller, self.seller))
        self.assertNotEqual(discount.approval_request_id, terms.approval_request_id, 'keputusannya tetap terpisah')
        self.assertIn('syarat khusus', result['params']['message'])

    def test_02_single_reason_keeps_its_own_window(self):
        terms_only = self.quote(term=self.term60)
        self.assertEqual(self.window(terms_only)._name, 'clickerp.sale.exception.wizard')
        price_only = self.quote(price=self.low)
        wizard = self.window(price_only, 'action_request_discount')
        self.assertFalse(wizard.terms_summary)
        wizard.reason_code = 'volume'
        wizard.action_submit()
        self.assertEqual((price_only.discount_pending, price_only.sudo().exception_count), (True, 0))
        # Potongan yang masih di atas batas langsung berlaku dan tidak menyeret syaratnya.
        wizard = self.window(terms_only, 'action_request_discount')
        with Form(wizard) as form:
            form.percent = 1
        wizard.action_submit()
        self.assertEqual((terms_only.sudo().discount_ids.state, terms_only.sudo().exception_count), ('direct', 0))

    def test_03_price_typed_in_the_window(self):
        order = self.quote(term=self.term60)
        wizard = self.window(order, 'action_request_discount')
        self.assertFalse(wizard.terms_summary, 'belum ada harga yang perlu disetujui')
        with Form(wizard) as form:
            with form.line_ids.edit(0) as row:
                row.target_price = self.low
            self.assertIn('60 hari', form.terms_summary)
            form.reason_code = 'volume'
            form.reason_note = 'Pesanan ulang'
        wizard.action_submit()
        self.assertEqual((order.discount_pending, order.exception_pending), (True, True))

    def test_04_all_or_nothing(self):
        """Tanpa penyetuju syarat, pengajuan harganya juga tidak terkirim setengah jalan."""
        self.control.approver_ids = False
        wizard = self.window()
        wizard.write({'reason_code': 'volume', 'reason_note': 'Uji'})
        with self.assertRaisesRegex(UserError, 'Belum ada penyetuju'), self.cr.savepoint():
            wizard.action_submit()
        self.order.invalidate_recordset()
        self.assertFalse(self.order.sudo().discount_ids or self.order.sudo().exception_ids)

    def test_05_terms_still_go_through_when_price_is_pending(self):
        """Harganya sudah diajukan lebih dulu: tombol syarat memakai jendela biasa, dan keduanya tetap saling terlihat."""
        self.control.payment_term_id = False
        wizard = self.window(method='action_request_discount')
        wizard.reason_code = 'volume'
        wizard.action_submit()
        self.control.payment_term_id = self.env.ref('account.account_payment_term_30days')
        self.order.invalidate_recordset()
        wizard = self.window()
        self.assertEqual(wizard._name, 'clickerp.sale.exception.wizard')
        wizard.reason_note = 'Menyusul'
        wizard.action_submit()
        self.order.invalidate_recordset()
        self.assertIn('Mesin Uji Bersama', self.order.sudo().exception_ids.with_user(self.terms_boss).pair_summary)

    # ------------------------------------------------------------------ memutuskan
    def test_10_each_approver_decides_only_their_part(self):
        discount, terms, _result = self.submit()
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            discount.with_user(self.terms_boss).decide('approve')
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            terms.with_user(self.price_boss).decide('approve')
        for record, user in ((discount, self.price_boss), (terms, self.terms_boss)):
            mine = record.with_user(user)
            self.assertFalse(mine.pair_can_decide)
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                mine.action_pair_approve()
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                mine.pair_decision_note = 'Titip'
        self.assertEqual((discount.state, terms.state), ('pending', 'pending'))

    def test_11_summary_of_the_other_without_cost(self):
        discount, terms, _result = self.submit()
        text = terms.with_user(self.terms_boss).pair_summary
        for part in ('Menunggu Keputusan', 'Mesin Uji Bersama', 'Menyamai harga pesaing'):
            self.assertIn(part, text)
        for secret in ('laba', 'biaya', 'Batas'):
            self.assertNotIn(secret, text)
        text = discount.with_user(self.price_boss).pair_summary
        self.assertIn('60 hari', text)
        self.assertNotIn('Piutang', text)
        self.assertIn('laba', terms.with_user(self.both).pair_summary, 'pemegang hak biaya tetap melihat dasar keputusannya')
        page = terms.approval_request_id.with_user(self.terms_boss)
        self.assertIn('Mesin Uji Bersama', page.pair_summary, 'juga di halaman Persetujuan')

    def test_12_either_order_of_decisions(self):
        for first in ('price', 'terms'):
            with self.subTest(first=first):
                order = self.quote(term=self.term60)
                order.order_line.price_unit = self.low
                order.invalidate_recordset()
                discount, terms, _result = self.submit(order)
                steps = [(discount, self.price_boss), (terms, self.terms_boss)]
                for record, user in steps if first == 'price' else reversed(steps):
                    record.with_user(user).decide('approve')
                self.assertEqual((discount.state, terms.state), ('approved', 'approved'))
                order.invalidate_recordset()
                order.with_user(self.seller).action_quotation_sent()
                self.assertEqual(order.state, 'sent')

    def test_13_deeper_cut_does_not_drop_the_terms(self):
        order = self.quote(term=self.term60)
        wizard = self.window(order, 'action_request_discount')
        wizard.line_ids.target_price = self.low
        wizard.write({'reason_code': 'volume', 'reason_note': 'Harga turun'})
        wizard.action_submit()
        order.invalidate_recordset()
        discount, terms = order.sudo().discount_ids, order.sudo().exception_ids
        terms.with_user(self.terms_boss).decide('approve')
        discount.with_user(self.price_boss).decide('approve')
        self.assertEqual((terms.state, order.order_line._quote_net_price()), ('approved', self.low))
        order.invalidate_recordset()
        order.with_user(self.seller).action_quotation_sent()

    def test_14_refusing_one_keeps_the_other(self):
        discount, terms, _result = self.submit()
        discount.with_user(self.price_boss).decide('reject', 'Terlalu rendah')
        self.assertEqual((discount.state, terms.state), ('rejected', 'pending'))
        terms.with_user(self.terms_boss).decide('approve')
        with self.assertRaisesRegex(UserError, 'Harga di bawah batas'):
            self.order.with_user(self.seller).action_quotation_sent()
        self.order.invalidate_recordset()
        wizard = self.window(method='action_request_discount')
        self.assertFalse(wizard.terms_summary, 'syaratnya sudah disetujui, jadi tidak diajukan lagi')
        wizard.reason_code = 'strategic'
        wizard.action_submit()
        again = self.order.sudo().discount_ids.filtered(lambda d: d.state == 'pending')
        self.assertIn('Disetujui', again.with_user(self.price_boss).pair_summary)
        again.with_user(self.price_boss).decide('approve')
        self.order.invalidate_recordset()
        self.order.with_user(self.seller).action_quotation_sent()

    def test_15_messages_do_not_promise_too_early(self):
        discount, terms, _result = self.submit()
        terms.with_user(self.terms_boss).decide('approve')
        self.assertNotIn('siap dikirim', ' '.join(self.order.sudo().message_ids.mapped('body')))
        discount.with_user(self.price_boss).decide('approve')
        self.assertIn('siap dikirim', ' '.join(self.order.sudo().message_ids.mapped('body')))

    def test_16_two_decisions_from_one_screen(self):
        """Pemegang kedua hak memutuskan dari satu layar; catatan dan jejak keputusannya tetap dua."""
        for start in ('discount', 'terms', 'page'):
            with self.subTest(start=start):
                order = self.quote(term=self.term60)
                order.order_line.price_unit = self.low
                order.invalidate_recordset()
                discount, terms, _result = self.submit(order)
                screen, pair = {'discount': (discount, terms), 'terms': (terms, discount), 'page': (terms.approval_request_id, discount)}[start]
                screen = screen.with_user(self.both)
                self.assertTrue(screen.pair_can_decide)
                with Form(screen) as form:
                    form.pair_decision_note = 'Boleh untuk bagian ini'
                screen.action_pair_approve()
                own = terms if start == 'page' else screen.sudo()
                self.assertEqual((pair.state, pair.decided_by, pair.decision_note), ('approved', self.both, 'Boleh untuk bagian ini'))
                self.assertEqual((own.state, own.decision_note), ('pending', False), 'yang satunya belum ikut diputuskan')
                screen.action_approve()
                self.assertEqual(own.state, 'approved')
                logs = self.env['pi.decision'].sudo().search([('subject_model', 'in', (discount._name, terms._name)), ('subject_id', 'in', (discount.id, terms.id))])
                self.assertEqual(sorted(log.subject_model for log in logs if (log.subject_model, log.subject_id) in ((discount._name, discount.id), (terms._name, terms.id))),
                                 [discount._name, terms._name])

    def test_17_refusing_from_the_other_screen_needs_a_note(self):
        discount, terms, _result = self.submit()
        screen = discount.with_user(self.both)
        with self.assertRaisesRegex(UserError, 'alasan penolakan'), self.cr.savepoint():
            screen.action_pair_reject()
        screen.pair_decision_note = 'Masih menunggak'
        screen.action_pair_reject()
        self.assertEqual((terms.state, terms.decision_note, discount.state), ('rejected', 'Masih menunggak', 'pending'))

    def test_18_both_rights_settle_both_at_once(self):
        """Pimpinan yang memegang kedua hak memutuskan harga dan syaratnya sekaligus, tidak menunggu penyetuju lain."""
        self.seller.sudo().group_ids += self.env.ref(PRICE)
        self.control.approver_ids += self.seller
        discount, terms, result = self.submit(approve=True)
        self.assertEqual((discount.state, discount.self_approved, terms.state, terms.self_approved), ('approved', True, 'approved', True))
        self.assertEqual(result['params']['type'], 'success')
        self.assertFalse(self.order.control_note)
        self.assertEqual(terms.amount_total, self.order.amount_total)

    def test_18b_own_discount_without_the_right_for_terms(self):
        self.seller.sudo().group_ids += self.env.ref(PRICE)
        discount, terms, result = self.submit(approve=True)
        self.assertEqual((discount.state, discount.self_approved, terms.state), ('approved', True, 'pending'))
        self.assertIn('syarat khusus', result['params']['message'])
        self.assertFalse(discount.with_user(self.seller).pair_can_decide)
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            discount.with_user(self.seller).action_pair_approve()
        self.assertEqual(terms.amount_total, self.order.amount_total)

    def test_19_real_change_drops_both(self):
        discount, terms, _result = self.submit()
        self.order.with_user(self.seller).order_line.product_uom_qty = 3
        self.assertEqual((discount.state, terms.state), ('invalidated', 'invalidated'))

    # ------------------------------------------------------------------ Pekerjaan Saya
    def mine(self, order):
        items = self.env['clickerp.my.work'].with_user(self.seller).get_items()['items']
        return next((item for item in items if (item['model'], item['res_id']) == ('sale.order', order.id)), None)

    def test_30_waiting_quotation_leaves_my_work(self):
        if self.env['ir.module.module']._get('clickerp_roles').state != 'installed':
            self.skipTest('Peran ClickERP tidak terpasang')
        self.assertIn('Ajukan Persetujuan', self.mine(self.order)['sub'])
        discount, terms, _result = self.submit()
        self.assertIsNone(self.mine(self.order))
        terms.with_user(self.terms_boss).decide('approve')
        self.assertIsNone(self.mine(self.order), 'masih menunggu diskonnya')
        discount.with_user(self.price_boss).decide('approve')
        self.assertTrue(self.mine(self.order), 'tinggal dikirim')

    def test_31_unasked_part_stays_in_my_work(self):
        if self.env['ir.module.module']._get('clickerp_roles').state != 'installed':
            self.skipTest('Peran ClickERP tidak terpasang')
        order = self.quote(price=self.low)
        wizard = self.window(order, 'action_request_discount')
        wizard.reason_code = 'volume'
        wizard.action_submit()
        self.assertIsNone(self.mine(order))
        discount, terms, _result = self.submit()
        terms.with_user(self.terms_boss).decide('reject', 'Tidak bisa 60 hari')
        self.assertIn('Ajukan Persetujuan', self.mine(self.order)['sub'], 'syaratnya masih harus diurus walau harganya menunggu')
        self.assertEqual(discount.state, 'pending')
