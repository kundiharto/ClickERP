from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M, PricingCommon

SALESMAN = 'sales_team.group_sale_salesman'


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestDiscount(PricingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.seller = new_test_user(cls.env, 'diskon_sales', f'base.group_user,{SALESMAN},clickerp_pi_core.group_pi_sales', email='diskon_sales@example.com')
        cls.other = new_test_user(cls.env, 'diskon_lain', f'base.group_user,{SALESMAN}', email='diskon_lain@example.com')
        cls.approver2 = new_test_user(cls.env, 'diskon_penyetuju2', 'base.group_user,clickerp_pi_pricing.group_discount_approver', email='diskon_penyetuju2@example.com')
        cls.partner.email = 'pelanggan@example.com'

    def setUp(self):
        super().setUp()
        self.product = self.make_product('Mesin Uji Diskon', list_price=20 * M, taxes_id=[(5, 0, 0)])
        self.sheet(self.product, cost=10 * M)
        self.floor = float(self.calc(self.product)['floor_price'])
        self.order = self.quote_for(self.product)
        self.line = self.order.order_line

    def quote_for(self, *products, price=20 * M, **vals):
        return self.env['sale.order'].with_user(self.seller).create({
            'partner_id': self.partner.id, 'order_line': [Command.create({'product_id': p.product_variant_id.id, 'price_unit': price}) for p in products], **vals})

    def ask(self, price=None, discount=None, order=None, user=None, reason='competitor', **vals):
        order = (order or self.order).with_user(user or self.seller)
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(user or self.seller).browse(order.action_request_discount()['res_id'])
        with Form(wizard) as form:
            with form.line_ids.edit(0) as row:
                if price is not None:
                    row.target_price = price
                if discount is not None:
                    row.discount = discount
            if form.needs_approval:
                form.reason_code = reason
            for name, value in vals.items():
                form[name] = value
        wizard.action_submit()
        return order.discount_ids[:1]

    def send(self, order=None):
        (order or self.order).with_user(self.seller).action_quotation_sent()

    # ------------------------------------------------------------------ batas dan tingkat
    def test_01_above_limit_applies_directly(self):
        request = self.ask(discount=10)
        self.assertEqual((request.state, self.line.price_unit, self.line.discount), ('direct', 20 * M, 10), 'harga asal tetap terlihat')
        self.assertFalse(request.approval_request_id)
        self.assertFalse(self.order.quote_revision, 'belum pernah dikirim, jadi belum revisi')
        self.assertFalse(self.line.sudo().pi_price_override_id)

    def test_02_tiers(self):
        for factor, tier in ((0.97, 'l1'), (0.90, 'l2')):
            order = self.quote_for(self.product)
            request = self.ask(price=self.floor * factor, order=order)
            self.assertEqual((request.state, request.tier), ('pending', tier))
            self.assertEqual(order.order_line.price_unit, 20 * M, 'harga belum berubah sebelum disetujui')
            self.assertNotIn(self.seller, request.sudo().approval_request_id.approver_ids.user_id)
            self.assertLessEqual(self.approver | self.approver2, request.sudo().approval_request_id.approver_ids.user_id, 'penyetujunya sama untuk semua besaran')

    def test_03_unknown_cost_needs_highest(self):
        product = self.make_product('Tanpa Biaya', list_price=5 * M, taxes_id=[(5, 0, 0)])
        order = self.quote_for(product, price=5 * M)
        self.assertFalse(order.quote_hold_note)
        request = self.ask(discount=1, order=order)
        self.assertEqual((request.state, request.tier), ('pending', 'l2'))

    def test_04_target_price_not_a_round_percent(self):
        self.ask(price=18_888_123)
        self.assertEqual((self.line.price_unit, self.line.discount), (18_888_123, 0))

    def test_05_tax_included(self):
        tax = self.env['account.tax'].create({'name': 'PPN Uji Termasuk', 'amount': 11, 'price_include_override': 'tax_included'})
        self.line.sudo().tax_ids = tax
        self.assertTrue(self.line._quote_limit(self.floor * 1.10)['below'], 'sebelum pajak masih di bawah batas')
        self.assertFalse(self.line._quote_limit(self.floor * 1.12)['below'])

    def test_06_wizard_checks(self):
        with self.assertRaisesRegex(UserError, 'Belum ada harga'):
            self.ask()
        with self.assertRaisesRegex(UserError, 'lebih tinggi'):
            self.ask(price=21 * M)
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller).browse(self.order.with_user(self.seller).action_request_discount()['res_id'])
        wizard.line_ids.target_price = self.floor * 0.9
        with self.assertRaisesRegex(UserError, 'Pilih alasan'):
            wizard.action_submit()

    def test_07_percent_for_all(self):
        order = self.quote_for(self.product, self.product)
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller).browse(order.with_user(self.seller).action_request_discount()['res_id'])
        with Form(wizard) as form:
            form.percent = 5
        wizard.action_submit()
        self.assertEqual(order.order_line.mapped('discount'), [5, 5])

    # ------------------------------------------------------------------ keputusan dan revisi
    def test_10_approved_becomes_revision(self):
        self.send()
        self.order.sudo().validity_date = fields.Date.subtract(fields.Date.today(), days=2)
        price = self.floor * 0.97
        request = self.ask(price=price)
        self.assertEqual(self.order.state, 'sent')
        request.with_user(self.approver).decide('approve')
        self.assertEqual((request.state, request.revision, self.order.state, self.order.quote_revision), ('approved', 1, 'draft', 1))
        self.assertAlmostEqual(self.line._quote_net_price(), price, 0)
        self.assertGreaterEqual(self.order.validity_date, fields.Date.today(), 'masa berlaku yang lewat diperbarui')
        override = self.line.sudo().pi_price_override_id
        self.assertEqual((override.state, override.discount_id, override.decided_by), ('approved', request.sudo(), self.approver))
        self.assertFalse(self.order.with_user(self.seller).quote_hold_note)
        self.order.with_user(self.seller).action_quotation_send()
        self.order.with_user(self.seller).action_confirm()
        self.assertEqual(self.order.state, 'sale')
        log = self.env['pi.decision'].sudo().search([('subject_model', '=', request._name), ('subject_id', '=', request.id)])
        self.assertEqual(log.outcome, 'approved')

    def test_11_approve_from_approval_page(self):
        request = self.ask(price=self.floor * 0.97)
        approval = request.sudo().approval_request_id.with_user(self.approver)
        self.assertEqual(approval.discount_id, request)
        with Form(approval) as form:
            form.discount_decision_note = 'Boleh, sekali ini'
        approval.action_approve()
        self.assertEqual((request.state, request.decision_note), ('approved', 'Boleh, sekali ini'))

    def test_12_refuse_needs_note(self):
        request = self.ask(price=self.floor * 0.97)
        with self.assertRaisesRegex(UserError, 'alasan penolakan'):
            request.with_user(self.approver).decide('reject')
        request.with_user(self.approver).decide('reject', 'Margin terlalu tipis')
        self.assertEqual((request.state, self.line.price_unit, self.order.state), ('rejected', 20 * M, 'draft'))
        self.ask(price=self.floor * 0.98)
        self.assertEqual(self.order.discount_count, 2, 'boleh mengajukan lagi')

    def test_13_only_the_appointed_decide(self):
        request = self.ask(price=self.floor * 0.97)
        with self.assertRaisesRegex(AccessError, 'bukan penyetuju'):
            request.with_user(self.seller).decide('approve')
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller)
        request.with_user(self.seller).action_cancel_request()
        wizard = wizard.browse(self.order.with_user(self.seller).action_request_discount()['res_id'])
        wizard.write({'line_ids': [Command.update(wizard.line_ids.id, {'target_price': self.floor * 0.97})], 'reason_code': 'volume'})
        self.assertFalse(wizard.can_self_approve)
        with self.assertRaises(UserError), self.cr.savepoint():
            wizard.action_submit_approve()
        self.ask(price=self.floor * 0.97)
        request = self.order.discount_ids.filtered(lambda r: r.state == 'pending')
        officer = new_test_user(self.env, 'diskon_petugas', 'base.group_user,clickerp_approvals.group_approval_user')
        with self.assertRaises(UserError):
            request.sudo().approval_request_id.with_user(officer).action_force_approve()
        self.assertEqual((request.state, self.line.price_unit), ('pending', 20 * M))

    def test_17_own_request_in_one_click(self):
        """Direktur yang berjualan: mengajukan dan menyetujui sekaligus, dan riwayatnya lengkap."""
        self.seller.sudo().group_ids += self.env.ref('clickerp_pi_pricing.group_discount_approver')
        self.send()
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller).browse(self.order.with_user(self.seller).action_request_discount()['res_id'])
        with Form(wizard) as form:
            with form.line_ids.edit(0) as row:
                row.target_price = self.floor * 0.97
            self.assertTrue(form.can_self_approve)
            self.assertFalse(form.self_warning)
            form.reason_code = 'strategic'
            form.reason_note = 'Pelanggan lama'
        wizard.action_submit_approve()
        request = self.order.discount_ids
        self.assertEqual((request.state, request.submitter_id, request.decided_by, request.self_approved, request.reason_note),
                         ('approved', self.seller, self.seller, True, 'Pelanggan lama'))
        self.assertEqual((self.order.state, self.order.quote_revision), ('draft', 1))
        self.assertAlmostEqual(self.line._quote_net_price(), self.floor * 0.97, 0)
        history = ' '.join(self.order.message_ids.mapped('body'))
        self.assertIn('diajukan dan disetujui sendiri oleh', history)
        self.assertIn('Pelanggan lama', history, 'alasannya terbaca di riwayat penawaran')
        self.assertEqual(request.sudo().approval_request_id.approver_ids.user_id, self.seller, 'penyetuju lain tidak ikut diberi tugas')
        log = self.env['pi.decision'].sudo().search([('subject_model', '=', request._name), ('subject_id', '=', request.id)])
        self.assertIn('pemohonnya sendiri', log.summary)
        self.order.with_user(self.seller).action_quotation_send()

    def test_18_own_request_later_and_loss_warning(self):
        self.seller.sudo().group_ids += self.env.ref('clickerp_pi_pricing.group_discount_approver')
        request = self.ask(price=8 * M)
        self.assertTrue(request.with_user(self.seller).self_warning)
        self.assertFalse(request.with_user(self.approver).self_warning)
        self.assertTrue(request.sudo().below_cost)
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller)
        request.with_user(self.seller).decide('approve')
        self.assertTrue(request.self_approved)
        unknown = self.quote_for(self.make_product('Tanpa Biaya Sendiri', list_price=5 * M, taxes_id=[(5, 0, 0)]), price=5 * M)
        wizard = wizard.browse(unknown.with_user(self.seller).action_request_discount()['res_id'])
        wizard.line_ids.target_price = 4 * M
        self.assertIn('Biaya belum diisi', wizard.self_warning)

    # ------------------------------------------------------------------ penyetuju yang mengajukan: atasannya yang memutuskan
    def _superior(self, user, boss):
        """Catat `boss` sebagai atasan `user` di data karyawan."""
        def employee(who):
            found = self.env['hr.employee'].sudo().search([('user_id', '=', who.id), ('company_id', '=', self.company.id)], limit=1)
            return found or self.env['hr.employee'].sudo().create({'name': who.name, 'user_id': who.id, 'company_id': self.company.id})
        employee(user).parent_id = employee(boss)

    def _wizard(self, user):
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(user).browse(self.order.with_user(user).action_request_discount()['res_id'])
        wizard.write({'line_ids': [Command.update(wizard.line_ids.id, {'target_price': self.floor * 0.97})], 'reason_code': 'volume'})
        return wizard

    def test_40_superior_decides_for_an_approver(self):
        self.seller.sudo().group_ids += self.env.ref('clickerp_pi_pricing.group_discount_approver')
        self._superior(self.seller, self.approver)
        untouched = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller).browse(
            self.order.with_user(self.seller).action_request_discount()['res_id'])
        self.assertFalse(untouched.superior_name, 'belum ada yang perlu diputuskan')
        wizard = self._wizard(self.seller)
        self.assertFalse(wizard.can_self_approve)
        self.assertEqual(wizard.superior_name, self.approver.name)
        with self.assertRaisesRegex(UserError, 'atasan'), self.cr.savepoint():
            wizard.action_submit_approve()
        notice = wizard.action_submit()
        self.assertIn(self.approver.name, notice['params']['message'])
        request = self.order.discount_ids
        self.assertEqual(request.sudo().approval_request_id.approver_ids.user_id, self.approver, 'bukan penyetuju lain, termasuk bawahannya')
        self.assertFalse(request.with_user(self.seller).can_decide)
        with self.assertRaises((UserError, AccessError)), self.cr.savepoint():
            request.with_user(self.seller).decide('approve')
        self.assertEqual((request.state, self.line.price_unit), ('pending', 20 * M))
        request.with_user(self.approver).decide('approve')
        self.assertEqual((request.state, request.decided_by, request.self_approved), ('approved', self.approver, False))

    def test_41_superior_who_may_not_decide_is_skipped(self):
        """Atasan yang bukan Penyetuju Diskon tidak boleh melihat biaya, jadi naik ke atasan berikutnya. Tidak ada lagi: ia memutuskan sendiri."""
        self.seller.sudo().group_ids += self.env.ref('clickerp_pi_pricing.group_discount_approver')
        self._superior(self.seller, self.other)
        self.assertTrue(self._wizard(self.seller).can_self_approve)
        self._superior(self.other, self.approver2)
        wizard = self._wizard(self.seller)
        self.assertEqual((wizard.can_self_approve, wizard.superior_name), (False, self.approver2.name))

    def test_42_superior_recorded_after_asking(self):
        self.seller.sudo().group_ids += self.env.ref('clickerp_pi_pricing.group_discount_approver')
        request = self.ask(price=self.floor * 0.97)
        self.assertTrue(request.with_user(self.seller).can_decide)
        self._superior(self.seller, self.approver)
        request.invalidate_recordset(['can_decide'])
        self.assertFalse(request.with_user(self.seller).can_decide)
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.with_user(self.seller).decide('approve')
        with self.assertRaisesRegex(UserError, self.approver.name), self.cr.savepoint():   # juga dari halaman Persetujuan
            request.sudo().approval_request_id.with_user(self.seller).action_approve()
        request.with_user(self.approver).decide('approve')
        self.assertEqual(request.state, 'approved')

    def test_43_ordinary_seller_is_not_affected(self):
        self._superior(self.seller, self.approver)
        request = self.ask(price=self.floor * 0.97)
        self.assertLessEqual(self.approver | self.approver2, request.sudo().approval_request_id.approver_ids.user_id)

    def test_14_no_approver(self):
        (self.approver | self.approver2).active = False
        self.env['res.users'].search([('all_group_ids', 'in', self.env.ref('clickerp_pi_pricing.group_discount_approver').ids)]).filtered(
            lambda u: u.id != self.env.uid).active = False
        with self.assertRaisesRegex(UserError, 'Belum ada penyetuju'):
            self.ask(price=self.floor * 0.97)

    def test_15_one_pending_and_withdraw(self):
        request = self.ask(price=self.floor * 0.97)
        with self.assertRaisesRegex(UserError, 'masih menunggu'):
            self.order.with_user(self.seller).action_request_discount()
        request.with_user(self.seller).action_cancel_request()
        self.assertEqual((request.state, self.order.discount_pending), ('cancelled', False))

    def test_16_changed_quotation_drops_request(self):
        for change in (lambda o: o.order_line.write({'product_uom_qty': 5}), lambda o: o.order_line.unlink(),
                       lambda o: o.write({'partner_id': self.env['res.partner'].create({'name': 'Lain'}).id}), lambda o: o.action_cancel()):
            order = self.quote_for(self.product)
            request = self.ask(price=self.floor * 0.97, order=order)
            order.write({'client_order_ref': 'PO-1'})
            self.assertEqual(request.state, 'pending', 'perubahan lain tidak berpengaruh')
            change(order)
            self.assertEqual((request.state, request.sudo().approval_request_id.state), ('invalidated', 'cancel'))

    # ------------------------------------------------------------------ penahan
    def test_20_typed_price_is_held(self):
        self.line.with_user(self.seller).price_unit = self.floor * 0.97
        order = self.order.with_user(self.seller)
        order.invalidate_recordset()
        self.assertIn('Mesin Uji Diskon', order.quote_hold_note)
        for action in (order.action_quotation_send, order.action_quotation_sent, order.action_confirm):
            with self.assertRaisesRegex(UserError, 'Harga di bawah batas'):
                action()
        blockers = self.env['clickerp.wa.adapter'].with_user(self.seller)._read(order)['blockers']
        self.assertTrue(any('Harga di bawah batas' in b for b in blockers))
        request = self.ask()   # harga yang sudah diketik ikut diajukan tanpa mengetik ulang
        self.assertEqual(request.state, 'pending')
        request.with_user(self.approver).decide('approve')
        order.action_quotation_sent()

    def test_21_hold_can_be_off(self):
        self.env['clickerp.quotation.layout'].search([('company_id', '=', self.company.id)]).unlink()
        self.env['clickerp.quotation.layout'].create({'company_id': self.company.id, 'hold_below_limit': False})
        self.line.price_unit = self.floor * 0.5
        self.send()
        self.assertEqual(self.order.state, 'sent')

    def test_22_sent_price_survives_cost_rise(self):
        self.line.price_unit = self.floor
        self.send()
        self.sheet(self.product, cost=15 * M)
        order = self.order.with_user(self.seller)
        order.invalidate_recordset()
        self.assertTrue(self.line._quote_limit()['below'], 'biaya memang sudah naik')
        self.assertFalse(order.quote_hold_note)
        order.action_quote_revise()
        self.line.with_user(self.seller).price_unit = self.floor * 0.99
        with self.assertRaises(UserError):
            order.action_confirm()
        self.line.with_user(self.seller).price_unit = self.floor
        order.action_confirm()

    def test_23_new_quantity_is_checked_again(self):
        self.line.price_unit = self.floor
        self.send()
        self.order.with_user(self.seller).action_quote_revise()
        self.line.with_user(self.seller).product_uom_qty = 3
        self.assertFalse(self.line.quote_cleared_price)

    def test_24_marks_are_protected(self):
        with self.assertRaises(AccessError):
            self.line.with_user(self.seller).quote_cleared_price = 1
        with self.assertRaises(AccessError):
            self.env['clickerp.quotation.discount'].with_user(self.seller).create({'order_id': self.order.id})
        request = self.ask(price=self.floor * 0.97)
        with self.assertRaises(AccessError):
            request.with_user(self.approver).write({'state': 'approved'})
        with self.assertRaises(AccessError):
            request.with_user(self.approver).unlink()
        with self.assertRaises(AccessError):
            request.with_user(self.other).check_access('read')
        with self.assertRaises(AccessError):
            request.with_user(self.seller).read(['net_profit'])

    def test_25_enforce_mode(self):
        """Mode tegas menolak harga di bawah harga disetujui, kecuali lewat diskon yang disetujui."""
        product = self.ready_product(approved=18 * M, name='Mesin Mode Tegas')
        product.write({'taxes_id': [(5, 0, 0)]})
        order = self.quote_for(product, price=18 * M)
        self.set_mode('enforce')
        with self.assertRaises(UserError):
            order.order_line.with_user(self.seller).price_unit = 17.5 * M
        request = self.ask(price=17.5 * M, order=order)
        request.with_user(self.approver2).decide('approve')
        self.assertEqual(order.order_line._quote_net_price(), 17.5 * M)

    def test_26_copy_starts_clean(self):
        self.ask(price=self.floor * 0.97).with_user(self.approver).decide('approve')
        copy = self.order.copy()
        self.assertFalse(copy.quote_revision or copy.discount_ids or copy.order_line.sudo().pi_price_override_id or copy.order_line.quote_cleared_price)

    def test_27_pdf_shows_revision(self):
        self.send()
        self.ask(discount=5)
        html = self.env['ir.actions.report']._render_qweb_html('sale.report_saleorder', self.order.ids)[0].decode()
        self.assertIn('Rev. 1', html)

    def test_28_finished_field_work_is_not_held(self):
        if 'fsm_sale_order_id' not in self.env.get('project.task', self.env['res.partner'])._fields:
            self.skipTest('modul layanan lapangan tidak terpasang')
        self.line.price_unit = self.floor * 0.5
        self.assertTrue(self.order._quote_held_lines())
        self.env['project.task'].create({'name': 'Tugas Uji', 'project_id': self.env['project.project'].create({'name': 'Proyek Uji'}).id,
                                         'fsm_sale_order_id': self.order.id})
        self.order.with_user(self.seller).action_confirm()
        self.assertEqual(self.order.state, 'sale')

    # ------------------------------------------------------------------ setelah pesanan dikonfirmasi
    def confirmed(self, price=20 * M, qty=1):
        order = self.quote_for(self.product, price=price)
        order.order_line.product_uom_qty = qty
        order.order_line.price_unit = price   # mengubah jumlah menghitung ulang harga daftar
        order.with_user(self.seller).action_confirm()
        self.assertEqual(order.state, 'sale')
        return order.with_user(self.seller)

    def test_30_confirmed_price_cut_is_held(self):
        order = self.confirmed()
        for change in (lambda: order.order_line.write({'price_unit': self.floor * 0.9}), lambda: order.order_line.write({'discount': 60}),
                       lambda: order.write({'order_line': [Command.update(order.order_line.id, {'price_unit': self.floor * 0.9})]})):
            with self.assertRaisesRegex(UserError, 'Ajukan Diskon'), self.cr.savepoint():
                change()
        self.assertEqual((order.order_line.price_unit, order.order_line.discount), (20 * M, 0))

    def test_31_confirmed_harmless_changes_are_saved(self):
        order = self.confirmed()
        order.order_line.price_unit = 19 * M
        order.order_line.price_unit = 21 * M
        order.order_line.product_uom_qty = 2
        order.write({'client_order_ref': 'PO-9'})
        self.assertEqual(order.order_line._quote_net_price(), 21 * M)
        self.assertIn('Harga Mesin Uji Diskon diubah', ' '.join(order.message_ids.mapped('body')), 'harga lama dan baru terbaca di riwayat')

    def test_32_confirmed_after_cost_rise(self):
        """Biaya naik sesudah konfirmasi: mengurangi jumlah tetap boleh, menambah jumlah pada harga rugi tidak."""
        order = self.confirmed(price=self.floor, qty=5)
        self.sheet(self.product, cost=15 * M)
        order.order_line.product_uom_qty = 4
        order.order_line.price_unit = self.floor * 1.01
        self.assertEqual((order.order_line.product_uom_qty, order.order_line.price_unit), (4, self.floor * 1.01))
        with self.assertRaisesRegex(UserError, 'Ajukan Diskon'):
            order.order_line.product_uom_qty = 50

    def test_33_confirmed_new_line_is_checked(self):
        order = self.confirmed()
        values = {'product_id': self.product.product_variant_id.id, 'price_unit': self.floor * 0.5}
        with self.assertRaisesRegex(UserError, 'Ajukan Diskon'), self.cr.savepoint():
            order.write({'order_line': [Command.create(values)]})
        with self.assertRaisesRegex(UserError, 'Ajukan Diskon'), self.cr.savepoint():
            self.env['sale.order.line'].with_user(self.seller).create({**values, 'order_id': order.id})
        order.write({'order_line': [Command.create({**values, 'price_unit': 20 * M})]})
        self.assertEqual(len(order.order_line), 2)

    def test_34_confirmed_discount_request_applies(self):
        order = self.confirmed()
        price = self.floor * 0.97
        request = self.ask(price=price, order=order)
        self.assertEqual((request.state, order.order_line.price_unit), ('pending', 20 * M))
        request.with_user(self.approver).decide('approve')
        self.assertEqual((order.state, order.quote_revision), ('sale', 0), 'pesanan tetap berjalan, tidak menjadi draf')
        self.assertAlmostEqual(order.order_line._quote_net_price(), price, 0)
        self.assertNotIn('siap dikirim', ' '.join(order.message_ids.mapped('body')))
        with self.assertRaisesRegex(UserError, 'Ajukan Diskon'), self.cr.savepoint():
            order.order_line.price_unit = price * 0.9
        order.order_line.write({'product_uom_qty': 10, 'price_unit': price})
        self.assertEqual(order.order_line.product_uom_qty, 10, 'harga yang disetujui berlaku untuk jumlah yang lebih banyak')
        with self.assertRaisesRegex(UserError, 'minimal 1 '), self.cr.savepoint():
            order.order_line.write({'product_uom_qty': 0.5, 'price_unit': price})

    def test_35_confirming_drops_the_draft_request(self):
        """Pelanggan sepakat pada harga lama, jadi pengajuan dari masa draf tidak boleh mengubah pesanannya."""
        request = self.ask(price=self.floor * 0.97)
        self.order.with_user(self.seller).action_confirm()
        self.assertEqual(request.state, 'invalidated')

    def test_36_confirmed_request_limits(self):
        order = self.confirmed()
        order.sudo().action_lock()
        with self.assertRaisesRegex(UserError, 'terkunci'):
            order.action_request_discount()
        order.sudo().action_unlock()
        self.product.invoice_policy = 'order'
        request = self.ask(price=self.floor * 0.97, order=order)
        order.sudo()._create_invoices()
        with self.assertRaisesRegex(UserError, 'berubah'), self.cr.savepoint():
            request.with_user(self.approver).decide('approve')
        request.with_user(self.seller).action_cancel_request()
        with self.assertRaisesRegex(UserError, 'difakturkan'):
            order.action_request_discount()

    def test_37_confirmed_hold_can_be_off(self):
        self.env['clickerp.quotation.layout'].search([('company_id', '=', self.company.id)]).unlink()
        self.env['clickerp.quotation.layout'].create({'company_id': self.company.id, 'hold_below_limit': False})
        order = self.confirmed()
        order.order_line.price_unit = self.floor * 0.5
        self.assertEqual(order.order_line.price_unit, self.floor * 0.5)

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def decide_with(self, request, page=False, **vals):
        """Penyetuju mengubah angkanya di layar pengajuan, atau di halaman Persetujuan, lalu menyetujui."""
        record = (request.sudo().approval_request_id if page else request).with_user(self.approver)
        with Form(record) as form:
            with (form.discount_line_ids if page else form.line_ids).edit(0) as row:
                for name, value in vals.items():
                    row[name] = value
        record.action_approve()

    def test_50_approver_changes_the_price(self):
        for page in (False, True):
            with self.subTest(page=page):
                order = self.quote_for(self.product)
                request, price = self.ask(price=self.floor * 0.90, order=order), round(self.floor * 0.98)
                self.assertEqual((request.line_ids.ok_price, request.line_ids.ok_min_qty), (request.line_ids.new_price, 1), 'terisi dari permintaannya')
                self.decide_with(request, page, ok_price=price)
                line = order.order_line
                self.assertEqual((request.state, request.changed, line._quote_net_price()), ('approved', True, price))
                self.assertAlmostEqual(request.line_ids.new_price, self.floor * 0.90, 0, 'yang diminta tetap terbaca')
                self.assertEqual(line.sudo().pi_price_override_id.requested_price, price)
                self.assertEqual(request.sudo().tier, 'l1', 'besar selisihnya mengikuti yang disetujui')
                order.with_user(self.seller).action_quotation_sent()
                order.with_user(self.seller).action_quote_revise()
                line.with_user(self.seller).price_unit = self.floor * 0.90
                with self.assertRaisesRegex(UserError, 'Harga di bawah batas'):
                    order.with_user(self.seller).action_quotation_sent()

    def test_51_discount_and_price_fill_each_other(self):
        request = self.ask(price=self.floor * 0.90)
        with Form(request.with_user(self.approver)) as form:
            with form.line_ids.edit(0) as row:
                row.ok_discount = 25
                self.assertEqual(row.ok_price, 15 * M)
                row.ok_price = 16 * M
                self.assertEqual(row.ok_discount, 20)
        request.with_user(self.approver).line_ids.write({'ok_discount': 30})
        self.assertEqual(request.line_ids.ok_price, 14 * M, 'juga lewat panggilan langsung')
        request.with_user(self.approver).decide('approve')
        self.assertEqual((self.line.price_unit, self.line.discount), (20 * M, 30), 'harga asal tetap terlihat pelanggan')

    def test_52_minimum_quantity_locks(self):
        order = self.quote_for(self.product)
        order.order_line.write({'product_uom_qty': 10, 'price_unit': 20 * M})
        request, price = self.ask(price=self.floor * 0.95, order=order), None
        self.decide_with(request, ok_min_qty=8)
        line, price = order.order_line.with_user(self.seller), order.order_line._quote_net_price()
        self.assertAlmostEqual(price, self.floor * 0.95, 0)
        for qty in (8, 25):
            line.write({'product_uom_qty': qty, 'price_unit': price, 'discount': 0})
            line.order_id.invalidate_recordset()
            self.assertFalse(line.order_id.quote_hold_note, qty)
        line.write({'product_uom_qty': 7, 'price_unit': price, 'discount': 0})
        line.order_id.invalidate_recordset()
        self.assertIn('minimal 8 ', line.order_id.quote_hold_note)
        with self.assertRaisesRegex(UserError, 'minimal 8 '):
            line.order_id.action_confirm()
        line.write({'product_uom_qty': 8, 'price_unit': price, 'discount': 0})
        line.order_id.action_confirm()
        with self.assertRaisesRegex(UserError, 'minimal 8 '), self.cr.savepoint():
            line.write({'product_uom_qty': 5, 'price_unit': price})
        self.assertEqual(line.product_uom_qty, 8, 'terkunci juga setelah dikonfirmasi')

    def test_53_more_than_ordered_waits_for_one_click(self):
        """Pelanggan minta 5, disetujui untuk minimal 10: harga lama tetap sampai sales menerima jumlahnya."""
        self.line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        self.send()
        request = self.ask(price=self.floor * 0.95)
        self.decide_with(request, ok_min_qty=10)
        order = self.order.with_user(self.seller)
        order.invalidate_recordset()
        self.assertEqual((order.state, self.line.price_unit, self.line.product_uom_qty), ('sent', 20 * M, 5), 'penawaran yang dipegang pelanggan belum berubah')
        self.assertIn('minimal 10 ', order.discount_offer_note)
        order.action_use_approved_price()
        self.assertEqual((order.state, order.quote_revision, self.line.product_uom_qty), ('draft', 1, 10))
        self.assertAlmostEqual(self.line._quote_net_price(), self.floor * 0.95, 0)
        order.invalidate_recordset()
        self.assertFalse(order.discount_offer_note)
        with self.assertRaisesRegex(UserError, 'Tidak ada lagi'):
            order.action_use_approved_price()
        order.action_quotation_sent()

    def test_54_newer_request_replaces_the_offer(self):
        self.line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        self.decide_with(self.ask(price=self.floor * 0.95), ok_min_qty=10)
        self.ask(price=self.floor * 0.97)
        self.order.invalidate_recordset()
        self.assertFalse(self.order.discount_offer_note, 'pengajuan baru sedang menunggu')
        self.order.discount_ids.filtered(lambda d: d.state == 'pending').with_user(self.approver).decide('approve')
        self.order.invalidate_recordset()
        self.assertFalse(self.order.discount_offer_note)
        self.assertAlmostEqual(self.line._quote_net_price(), self.floor * 0.97, 0)

    def test_55_selling_at_a_loss_stays_limited(self):
        request = self.ask(price=8 * M)
        self.assertEqual(request.line_ids.ok_max_qty, 1, 'kerugiannya tidak boleh membesar tanpa diputuskan')
        request.with_user(self.approver).decide('approve')
        line = self.line.with_user(self.seller)
        line.write({'product_uom_qty': 3, 'price_unit': 8 * M})
        line.order_id.invalidate_recordset()
        self.assertIn('maksimal 1 ', line.order_id.quote_hold_note)

        self.assertFalse(request.changed, 'penyetuju tidak mengubah apa pun')

    def test_59_raising_the_minimum_of_a_loss(self):
        for page in (False, True):
            order = self.quote_for(self.product)
            request = self.ask(price=8 * M, order=order)
            self.decide_with(request, page, ok_min_qty=10)
            self.assertEqual((request.state, request.line_ids.ok_min_qty, request.line_ids.ok_max_qty), ('approved', 10, 10))
        request = self.ask(price=8 * M, order=self.quote_for(self.product))
        request.with_user(self.approver).line_ids.write({'ok_min_qty': 4})
        self.assertEqual(request.line_ids.ok_max_qty, 4)

    def test_58_loss_made_by_the_approver_is_limited_too(self):
        request = self.ask(price=self.floor * 0.97)
        self.assertFalse(request.line_ids.ok_max_qty)
        request.with_user(self.approver).line_ids.write({'ok_price': 8 * M})
        self.assertEqual(request.line_ids.ok_max_qty, 1)
        request.with_user(self.approver).line_ids.write({'ok_max_qty': 0})
        self.assertFalse(request.line_ids.ok_max_qty, 'penyetuju boleh melepasnya dengan sengaja')

    def test_56_only_the_approver_changes_the_figures(self):
        request = self.ask(price=self.floor * 0.95)
        for user in (self.seller, self.other):
            with self.assertRaises(AccessError), self.cr.savepoint():
                request.line_ids.with_user(user).write({'ok_price': 1})
        row = request.line_ids.with_user(self.approver)
        for vals in ({'new_price': 1}, {'applied': True}, {'old_price': 1}):
            with self.assertRaises(AccessError), self.cr.savepoint():
                row.write(vals)
        for vals in ({'ok_price': -1}, {'ok_min_qty': 0}, {'ok_min_qty': 5, 'ok_max_qty': 2}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                row.write(vals)
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.with_user(self.approver).write({'line_ids': [Command.delete(row.id)]})
        request.with_user(self.approver).decide('approve')
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.write({'ok_price': 1})

    def test_57_customer_keeps_the_agreed_quantity(self):
        self.line.write({'product_uom_qty': 10, 'price_unit': 20 * M})
        self.ask(price=self.floor * 0.95).with_user(self.approver).decide('approve')
        self.send()
        self.assertFalse(self.order._quote_portal_blocker())
        self.line.sudo().product_uom_qty = 4
        self.assertIn('harga khusus', self.order._quote_portal_blocker())

    # ------------------------------------------------------------------ pengirim tahu diskonnya belum diputuskan
    def test_sender_is_told_about_pending_discount(self):
        Compose = self.env['mail.compose.message'].with_user(self.seller)

        def note():
            return Compose.create({'model': 'sale.order', 'res_ids': repr(self.order.ids), 'composition_mode': 'comment'}).discount_note
        self.assertFalse(note())
        request = self.ask(price=self.floor * 0.97)
        self.assertEqual(request.state, 'pending')
        self.assertIn('harga lama', note())
        self.assertFalse(Compose.create({'model': 'res.partner', 'res_ids': repr(self.partner.ids), 'composition_mode': 'comment'}).discount_note)
        wizard = self.env['clickerp.wa.composer'].browse(self.env['clickerp.wa.composer'].action_open('sale.order', self.order.id)['res_id'])
        self.assertIn('harga lama', wizard.warning)
