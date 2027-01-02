from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M, PricingCommon

SALESMAN = 'sales_team.group_sale_salesman'
APPROVER = 'clickerp_sale_control.group_terms_approver'


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestSaleControl(PricingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        sales = f'base.group_user,{SALESMAN},base.group_partner_manager,clickerp_pi_core.group_pi_sales'
        cls.seller = new_test_user(cls.env, 'kendali_sales', sales, email='kendali_sales@example.com')
        cls.other = new_test_user(cls.env, 'kendali_lain', sales, email='kendali_lain@example.com')
        cls.boss = new_test_user(cls.env, 'kendali_penyetuju', 'base.group_user', email='kendali_penyetuju@example.com')
        cls.accountant = new_test_user(cls.env, 'kendali_akuntan', 'base.group_user,account.group_account_manager,base.group_partner_manager', email='kendali_akuntan@example.com')
        cls.admin = cls.env.ref('base.user_admin')
        cls.env.ref(APPROVER).user_ids = [Command.clear()]
        cls.Control = cls.env['clickerp.sale.control']
        cls.Control.search([]).unlink()
        cls.term30 = cls.env.ref('account.account_payment_term_30days')
        cls.term60 = cls.env['account.payment.term'].create({'name': '60 hari uji', 'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 60})]})
        cls.split = cls.env['account.payment.term'].create({'name': '30% sekarang, sisanya 30 hari', 'line_ids': [
            Command.create({'value': 'percent', 'value_amount': 30, 'nb_days': 0}), Command.create({'value': 'percent', 'value_amount': 70, 'nb_days': 30})]})
        cls.control = cls.Control.create({'company_id': cls.company.id, 'payment_term_id': cls.term30.id, 'dp_percent': 0.2})
        cls.control.approver_ids = cls.boss
        cls.unit, cls.dozen = cls.env.ref('uom.product_uom_unit'), cls.env.ref('uom.product_uom_dozen')

    def setUp(self):
        super().setUp()
        self.product = self.make_product('Mesin Uji Kendali', list_price=20 * M, taxes_id=[(5, 0, 0)])
        self.sheet(self.product, cost=8 * M)
        self.order = self.quote()

    def quote(self, qty=1, user=None, partner=None, **vals):
        return self.env['sale.order'].with_user(user or self.seller).create({'partner_id': (partner or self.partner).id, 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': 20 * M, 'product_uom_qty': qty})], **vals})

    def ask(self, order=None, reason='Pelanggan lama', user=None):
        order = (order or self.order).with_user(user or self.seller)
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(user or self.seller).browse(order.action_request_exception()['res_id'])
        wizard.reason_note = reason
        wizard.action_submit()
        return order.exception_ids.sorted('id')[-1]

    # ------------------------------------------------------------------ termin dan DP
    def test_01_defaults_follow_the_standard(self):
        self.assertEqual((self.order.payment_term_id, self.order.prepayment_percent), (self.term30, 0.2))
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.assertEqual(self.order.state, 'sent')

    def test_02_riskier_terms_are_held(self):
        self.order.payment_term_id = self.term60
        self.assertIn('pelunasan 60 hari, standarnya 30 hari', self.order.control_note)
        for action in (self.order.action_quotation_send, self.order.action_quotation_sent, self.order.action_confirm, lambda: self.order.write({'state': 'sale'})):
            with self.assertRaisesRegex(UserError, 'Perlu persetujuan'):
                action()
        blockers = self.env['clickerp.wa.adapter'].with_user(self.seller)._read(self.order)['blockers']
        self.assertTrue(any('Perlu persetujuan' in b for b in blockers))
        self.order.write({'payment_term_id': self.term30.id, 'prepayment_percent': 0.1})
        self.assertIn('DP 10%, standarnya 20%', self.order.control_note)
        self.order.prepayment_percent = 0.5
        self.assertFalse(self.order.control_note, 'lebih aman langsung lolos')
        self.order.write({'payment_term_id': self.split.id, 'prepayment_percent': 0})
        self.assertFalse(self.order.control_note, 'DP 30% sudah tertulis di terminnya')
        self.order.write({'payment_term_id': False})
        self.assertFalse(self.order.control_note, 'tunai')

    def test_03_approve_then_send(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        self.assertEqual((request.state, request.term_days, request.standard_days), ('pending', 60, 30))
        self.assertIn('Menunggu persetujuan', self.order.control_note)
        with self.assertRaises(UserError):
            self.order.action_quotation_sent()
        with self.assertRaisesRegex(UserError, 'orang lain'):
            request.decide('approve')
        with self.assertRaises(AccessError):
            request.with_user(self.other).decide('approve')
        request.with_user(self.boss).decide('approve', 'Boleh')
        self.assertEqual((request.state, request.decided_by, request.decision_note), ('approved', self.boss, 'Boleh'))
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.order.action_confirm()
        self.assertEqual(self.order.state, 'sale')

    def test_04_refuse_needs_note(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        with self.assertRaisesRegex(UserError, 'alasan penolakan'):
            request.with_user(self.boss).decide('reject')
        request.with_user(self.boss).decide('reject', 'Masih menunggak')
        self.assertEqual(request.state, 'rejected')
        with self.assertRaises(UserError):
            self.order.action_quotation_sent()

    def test_05_approval_page(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        approval = request.sudo().approval_request_id.with_user(self.boss)
        self.assertIn('60 hari', approval.exception_summary)
        approval.exception_decision_note = 'Sekali ini'
        approval.action_approve()
        self.assertEqual((request.state, request.decision_note), ('approved', 'Sekali ini'))
        officer = new_test_user(self.env, 'kendali_petugas', 'base.group_user,clickerp_approvals.group_approval_user')
        order = self.quote(payment_term_id=self.term60.id)
        forced = self.ask(order)
        with self.assertRaises(UserError):
            forced.sudo().approval_request_id.with_user(officer).action_force_approve()

    def test_06_change_drops_approval(self):
        lain = self.env['res.partner'].create({'name': 'Pelanggan Lain'})
        for label, vals, gone in (
                ('pelanggan', {'partner_id': lain.id, 'payment_term_id': self.term60.id}, True),
                ('nilai naik', {'order_line': 'up'}, True), ('nilai turun', {'order_line': 'down'}, False), ('DP turun', {'prepayment_percent': 0.05}, True),
                ('DP naik', {'prepayment_percent': 0.3}, False), ('lain', {'client_order_ref': 'PO-1'}, False)):
            for state in ('pending', 'approved'):
                with self.subTest(change=label, state=state):
                    order = self.quote(qty=2, payment_term_id=self.term60.id)
                    request = self.ask(order)
                    if state == 'approved':
                        request.with_user(self.boss).decide('approve')
                    values = dict(vals)
                    if 'order_line' in values:
                        values['order_line'] = [Command.update(order.order_line.id, {'product_uom_qty': 3 if vals['order_line'] == 'up' else 1})]
                    order.write(values)
                    self.assertEqual(request.state, 'invalidated' if gone else state)
                    if gone:
                        self.assertIn('Perlu persetujuan', order.control_note)
                        self.assertEqual(request.sudo().approval_request_id.state, 'cancel' if state == 'pending' else 'approved')

    def test_07_line_total_checked_once_per_save(self):
        """Satu simpan yang menaikkan satu baris dan menurunkan baris lain tidak menggugurkan apa pun di tengah jalan."""
        order = self.quote(qty=2, payment_term_id=self.term60.id)
        order.write({'order_line': [Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': 20 * M, 'product_uom_qty': 2})]})
        request = self.ask(order)
        first, second = order.order_line
        order.write({'order_line': [Command.update(first.id, {'product_uom_qty': 3}), Command.update(second.id, {'product_uom_qty': 1})]})
        self.assertEqual(request.state, 'pending')

    def test_08_revision_keeps_a_valid_approval(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        request.with_user(self.boss).decide('approve')
        self.order.action_quotation_sent()
        self.order.action_quote_revise()
        self.assertEqual(request.state, 'approved')
        self.order.action_quotation_sent()
        self.order.action_quote_revise()
        self.order.order_line.product_uom_qty = 2
        with self.assertRaises(UserError):
            self.order.action_quotation_sent()

    def test_09_sent_quotation_is_honoured(self):
        self.order.action_quotation_sent()
        self.control.write({'payment_term_id': self.env['account.payment.term'].create({'name': 'Tunai uji'}).id})
        self.product.sale_moq = 50
        self.order.invalidate_recordset()
        self.order.action_confirm()
        self.assertEqual(self.order.state, 'sale')

    def test_10_no_standard_means_not_checked(self):
        self.control.payment_term_id = False
        order = self.quote(payment_term_id=self.term60.id, prepayment_percent=0)
        self.assertFalse(order.control_note)
        self.partner.property_payment_term_id = self.term30
        order.invalidate_recordset()
        self.assertIn('standarnya 30 hari', order.control_note)

    def test_11_customer_standard(self):
        self.partner.write({'property_payment_term_id': self.term60.id, 'sale_dp_own': True, 'sale_dp_standard': 0.0})
        order = self.quote()
        self.assertEqual((order.payment_term_id, order.prepayment_percent), (self.term60, 0.0))
        self.assertFalse(order.control_note)
        child = self.env['res.partner'].create({'name': 'Bagian Pembelian', 'parent_id': self.partner.id})
        self.assertFalse(self.quote(partner=child).control_note, 'kontak mengikuti perusahaannya')

    # ------------------------------------------------------------------ siapa boleh mengubah standar
    def test_12_customer_standard_changes_are_logged(self):
        partner = self.partner.with_user(self.boss).with_context(tracking_disable=False)
        partner.write({'property_payment_term_id': self.term60.id, 'sale_dp_own': True, 'sale_dp_standard': 0.25})
        message = partner.message_ids[0]
        self.assertEqual(message.author_id, self.boss.partner_id)
        for text in ('60 hari uji', 'DP mengikuti standar perusahaan → 25%'):
            self.assertIn(text, message.body)
        before = len(partner.message_ids)
        partner.write({'property_payment_term_id': self.term60.id, 'phone': '021-111'})
        self.assertEqual(len(partner.message_ids), before, 'nilai yang sama tidak dicatat')
        child = self.env['res.partner'].create({'name': 'Kontak Anak', 'parent_id': self.partner.id})
        mine = len(child.message_ids)
        partner.sale_dp_standard = 0.3
        self.assertIn('DP 25% → 30%', partner.message_ids[0].body)
        self.assertEqual(len(child.message_ids), mine, 'cukup di perusahaannya')

    def test_20_only_approver_edits_customer_standard(self):
        for user in (self.seller, self.accountant):
            partner = self.partner.with_user(user)
            for vals in ({'property_payment_term_id': self.term60.id}, {'sale_dp_own': True}, {'sale_dp_standard': 0.1}):
                with self.assertRaisesRegex(AccessError, 'penyetuju yang ditunjuk'):
                    partner.write(vals)
            partner.write({'phone': '021-000'})
            partner.write({'property_payment_term_id': partner.property_payment_term_id.id})
            with self.assertRaises(AccessError):
                self.env['res.partner'].with_user(user).create({'name': 'Baru', 'property_payment_term_id': self.term60.id})
            self.env['res.partner'].with_user(user).create({'name': 'Baru'})
        self.partner.with_user(self.boss).write({'property_payment_term_id': self.term60.id, 'sale_dp_own': True, 'sale_dp_standard': 0.1})
        child = self.env['res.partner'].with_user(self.seller).create({'name': 'Kontak', 'parent_id': self.partner.id})
        self.assertEqual(child.property_payment_term_id, self.term60, 'kontak baru mengikuti perusahaan induknya')

    def test_20b_company_default_term_does_not_block_new_customers(self):
        self.env['ir.default'].set('res.partner', 'property_payment_term_id', self.term30.id, company_id=self.company.id)
        partner = self.env['res.partner'].with_user(self.seller).create({'name': 'Baru Bawaan'})
        self.assertEqual(partner.property_payment_term_id, self.term30)
        with self.assertRaises(AccessError):
            self.env['res.partner'].with_user(self.seller).with_context(default_property_payment_term_id=self.term60.id).create({'name': 'Lewat Konteks'})

    def test_21_only_admin_appoints(self):
        with self.assertRaises(AccessError):
            self.control.with_user(self.boss).write({'approver_ids': [Command.link(self.seller.id)]})
        with self.assertRaises(AccessError):
            self.control.with_user(self.accountant).write({'dp_percent': 0})
        self.control.with_user(self.boss).write({'dp_percent': 0.3})
        self.control.with_user(self.admin).write({'approver_ids': [Command.set((self.boss | self.other).ids)]})
        self.assertTrue(self.other.has_group(APPROVER))
        self.control.with_user(self.admin).write({'approver_ids': [Command.unlink(self.boss.id)]})
        self.assertFalse(self.boss.has_group(APPROVER))
        self.assertEqual(self.control.approver_ids, self.other)
        portal = new_test_user(self.env, 'kendali_portal', 'base.group_portal')
        with self.assertRaises(ValidationError):
            self.control.with_user(self.admin).write({'approver_ids': [Command.link(portal.id)]})

    def _under(self, user, boss):
        people = {who: self.env['hr.employee'].sudo().create({'name': who.name, 'user_id': who.id, 'company_id': self.company.id}) for who in (user, boss)}
        people[user].parent_id = people[boss]

    def _window(self):
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.seller).browse(self.order.with_user(self.seller).action_request_exception()['res_id'])
        wizard.reason_note = 'Pelanggan lama'
        return wizard

    def test_22_the_leader_is_not_sent_to_subordinates(self):
        """Penyetuju tanpa atasan memutuskan sendiri, walau bawahannya juga diberi hak ini."""
        self._under(self.other, self.seller)
        self.control.approver_ids = self.seller | self.other
        self.order.payment_term_id = self.term60
        wizard = self._window()
        self.assertEqual((wizard.can_self_approve, wizard.superior_name), (True, False))
        wizard.action_submit_approve()
        request = self.order.exception_ids
        self.assertEqual((request.state, request.decided_by, request.self_approved), ('approved', self.seller, True))
        self.assertEqual(request.sudo().approval_request_id.approver_ids.user_id, self.seller, 'bawahannya tidak ikut ditanya')
        self.assertFalse(self.order.control_note)

    def test_22b_a_superior_who_may_decide_comes_first(self):
        self._under(self.seller, self.boss)
        self.control.approver_ids = self.seller | self.boss | self.other
        self.order.payment_term_id = self.term60
        wizard = self._window()
        self.assertEqual((wizard.can_self_approve, wizard.superior_name), (False, self.boss.name))
        with self.assertRaisesRegex(UserError, 'atasan Anda'), self.cr.savepoint():
            wizard.action_submit_approve()
        wizard.action_submit()
        request = self.order.exception_ids
        self.assertEqual(request.sudo().approval_request_id.approver_ids.user_id, self.boss)
        with self.assertRaisesRegex(UserError, 'orang lain'):
            request.with_user(self.seller).decide('approve')
        request.with_user(self.boss).decide('approve')
        self.assertEqual((request.state, request.self_approved), ('approved', False))

    def test_22c_others_still_may_not_decide(self):
        self.order.payment_term_id = self.term60
        wizard = self._window()
        self.assertFalse(wizard.can_self_approve)
        with self.assertRaises(UserError), self.cr.savepoint():
            wizard.action_submit_approve()
        self.control.approver_ids = self.env['res.users']
        with self.assertRaisesRegex(UserError, 'Belum ada penyetuju'):
            self.ask()

    def test_23_records_are_protected(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        with self.assertRaises(AccessError):
            self.env['clickerp.sale.exception'].with_user(self.seller).create({'order_id': self.order.id})
        for user in (self.boss, self.admin):
            with self.assertRaises(AccessError):
                request.with_user(user).write({'state': 'approved'})
            with self.assertRaises(AccessError):
                request.with_user(user).unlink()
        with self.assertRaises(AccessError):
            request.with_user(self.other).check_access('read')
        with self.assertRaises(AccessError):
            request.with_user(self.seller).read(['partner_due'])
        self.assertIsNotNone(request.with_user(self.boss).read(['partner_due', 'partner_overdue']))
        self.assertFalse([name for name in request._fields if 'margin' in name or 'cost' in name or 'profit' in name])

    def test_24_withdraw_and_ask_again(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        with self.assertRaisesRegex(UserError, 'masih menunggu'):
            self.ask()
        request.action_cancel_request()
        self.assertEqual(request.state, 'cancelled')
        self.assertEqual(self.ask().state, 'pending')
        with self.assertRaisesRegex(UserError, 'alasannya'):
            self.ask(self.quote(payment_term_id=self.term60.id), reason=' ')
        with self.assertRaisesRegex(UserError, 'tidak perlu persetujuan'):
            self.ask(self.quote())

    def test_25_receivable_is_shown_to_approver(self):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': fields.Date.subtract(fields.Date.today(), days=90),
                                                'invoice_date_due': fields.Date.subtract(fields.Date.today(), days=60), 'invoice_line_ids': [
                                                    Command.create({'name': 'Tagihan uji', 'price_unit': 5 * M, 'tax_ids': [Command.clear()]})]})
        move.invoice_payment_term_id = False
        move.invoice_date_due = fields.Date.subtract(fields.Date.today(), days=60)
        move.action_post()
        self.order.payment_term_id = self.term60
        self.assertEqual(self.ask().sudo().mapped(lambda r: (r.partner_due, r.partner_overdue)), [(5 * M, 5 * M)])

    # ------------------------------------------------------------------ MOQ
    def test_30_moq_message(self):
        self.product.sale_moq = 10
        self.order.order_line.product_uom_qty = 4
        for text in ('Mesin Uji Kendali', 'minimum 10', 'diminta 4'):
            self.assertIn(text, self.order.control_note)
        with self.assertRaisesRegex(UserError, 'minimum 10'):
            self.order.action_confirm()
        self.order.order_line.product_uom_qty = 10
        self.assertFalse(self.order.control_note)

    def test_31_moq_uses_sale_uom_and_sums_lines(self):
        self.product.sale_moq = 24
        variant = self.product.product_variant_id
        order = self.quote(order_line=[Command.create({'product_id': variant.id, 'price_unit': 240 * M, 'product_uom_qty': 1, 'product_uom_id': self.dozen.id})])
        self.assertIn('diminta 12', order.control_note)
        order.write({'order_line': [Command.create({'product_id': variant.id, 'price_unit': 20 * M, 'product_uom_qty': 11})]})
        self.assertIn('diminta 23', order.control_note)
        order.order_line[-1].product_uom_qty = 12
        self.assertFalse(order.control_note)

    def test_32_moq_exception(self):
        self.product.sale_moq = 10
        self.order.order_line.product_uom_qty = 6
        request = self.ask()
        self.assertEqual((request.line_ids.minimum, request.line_ids.qty, request.terms_needed), (10, 6, False))
        request.with_user(self.boss).decide('approve')
        self.assertFalse(self.order.control_note)
        self.order.payment_term_id = self.term60
        self.assertIn('pelunasan 60 hari', self.order.control_note, 'persetujuan MOQ tidak mencakup termin')
        self.order.payment_term_id = self.term30
        self.order.order_line.product_uom_qty = 5
        self.assertEqual(request.state, 'invalidated')
        self.assertIn('diminta 5', self.order.control_note)

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def test_36_approver_sets_the_terms(self):
        self.order.write({'payment_term_id': self.term60.id, 'prepayment_percent': 0})
        request = self.ask()
        self.assertEqual((request.ok_term_id, request.ok_dp_percent, request.ok_amount), (self.term60, 0, self.order.amount_total), 'terisi dari permintaannya')
        with Form(request.with_user(self.boss)) as form:
            form.ok_dp_percent = 0.4
        request.with_user(self.boss).action_approve()
        self.assertEqual((request.state, request.changed, request.dp_percent), ('approved', True, 0), 'yang diminta tetap terbaca')
        self.assertEqual((self.order.payment_term_id, self.order.prepayment_percent), (self.term60, 0.4), 'langsung masuk ke penawarannya')
        self.assertFalse(self.order.control_note)
        self.order.prepayment_percent = 0.5
        self.assertEqual(request.state, 'approved', 'lebih aman tetap berlaku')
        self.order.prepayment_percent = 0.3
        self.assertEqual(request.state, 'invalidated', 'DP yang ditetapkan penyetuju tidak dapat diturunkan')
        self.assertIn('Perlu persetujuan', self.order.control_note)

    def test_37_shorter_term_from_the_approval_page(self):
        term45 = self.env['account.payment.term'].create({'name': '45 hari uji', 'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 45})]})
        self.order.payment_term_id = self.term60
        request = self.ask()
        page = request.sudo().approval_request_id.with_user(self.boss)
        with Form(page) as form:
            form.exception_ok_term_id = term45
        page.action_approve()
        self.assertEqual((request.state, self.order.payment_term_id), ('approved', term45))
        self.assertIn('60 hari uji → 45 hari uji', ' '.join(self.order.message_ids.mapped('body')))
        self.order.action_quotation_sent()
        self.order.action_quote_revise()
        self.order.payment_term_id = self.term60
        self.assertEqual(request.state, 'invalidated')

    def test_38_approver_raises_the_minimum(self):
        self.product.sale_moq = 10
        self.order.order_line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        request = self.ask()
        with Form(request.with_user(self.boss)) as form:
            with form.line_ids.edit(0) as row:
                row.ok_minimum = 8
        request.with_user(self.boss).action_approve()
        self.assertEqual(request.state, 'approved')
        self.assertIn('minimum 8', self.order.control_note)
        with self.assertRaisesRegex(UserError, 'minimum 8'):
            self.order.action_quotation_sent()
        self.order.order_line.write({'product_uom_qty': 8, 'price_unit': 20 * M})
        self.assertEqual(request.state, 'approved', 'nilainya naik karena permintaan penyetuju sendiri')
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()

    def test_39_terms_as_the_price_of_an_exception(self):
        """Boleh di bawah minimum, asal DP-nya 50%: syarat itu mengikat walau terminnya sendiri sudah sesuai standar."""
        self.product.sale_moq = 10
        self.order.order_line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        request = self.ask()
        request.with_user(self.boss).write({'ok_dp_percent': 0.5})
        request.with_user(self.boss).decide('approve')
        self.assertEqual((self.order.prepayment_percent, self.order.control_note), (0.5, False))
        self.order.prepayment_percent = 0.2
        self.assertEqual(request.state, 'invalidated')
        self.assertIn('minimum 10', self.order.control_note)

    def test_40_confirmed_order_takes_the_agreed_term(self):
        self.order.action_confirm()
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.seller).browse(self.order.action_request_exception()['res_id'])
        wizard.write({'payment_term_id': self.term60.id, 'reason_note': 'Proyek pemerintah'})
        wizard.action_submit()
        request = self.order.exception_ids
        self.assertEqual(request.ok_term_id, self.term60)
        request.with_user(self.boss).write({'ok_dp_percent': 0.4})
        request.with_user(self.boss).decide('approve')
        self.assertEqual((self.order.payment_term_id, self.order.prepayment_percent), (self.term60, 0.4))

    def test_43_agreed_terms_bind_after_confirmation(self):
        """Boleh di bawah minimum asal DP 50%. Setelah dikonfirmasi, sales tidak bisa kembali ke termin standar atau mengurangi jumlahnya."""
        self.product.sale_moq = 10
        self.order.order_line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        request = self.ask()
        request.with_user(self.boss).write({'ok_dp_percent': 0.5, 'line_ids': [Command.update(request.line_ids.id, {'ok_minimum': 8})]})
        request.with_user(self.boss).decide('approve')
        self.order.order_line.write({'product_uom_qty': 8, 'price_unit': 20 * M})
        self.order.action_confirm()
        with self.assertRaisesRegex(UserError, 'penyetuju menetapkan'), self.cr.savepoint():
            self.order.prepayment_percent = 0.2
        with self.assertRaisesRegex(UserError, 'minimal 8 '), self.cr.savepoint():
            self.order.order_line.write({'product_uom_qty': 5, 'price_unit': 20 * M})
        self.order.order_line.with_user(self.seller).write({'product_uom_qty': 12, 'price_unit': 20 * M})
        self.order.prepayment_percent = 0.6
        self.assertEqual((self.order.order_line.product_uom_qty, self.order.prepayment_percent), (12, 0.6), 'yang lebih aman tetap bebas')

    def test_44_newer_approval_replaces_the_older(self):
        self.order.payment_term_id = self.term60
        self.ask().with_user(self.boss).decide('approve')
        self.order.action_confirm()
        term90 = self.env['account.payment.term'].create({'name': '90 hari uji', 'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 90})]})
        ask = self.env['clickerp.sale.exception.wizard'].with_user(self.seller).browse(self.order.action_request_exception()['res_id'])
        ask.write({'payment_term_id': term90.id, 'reason_note': 'Lebih lama lagi'})
        ask.action_submit()
        request = self.order.exception_ids.sorted('id')[-1]
        request.with_user(self.boss).write({'ok_term_id': self.term30.id})
        request.with_user(self.boss).decide('approve')
        self.assertEqual(self.order.payment_term_id, self.term30)
        with self.assertRaisesRegex(UserError, 'penyetuju menetapkan'), self.cr.savepoint():
            self.order.payment_term_id = self.term60

    def test_41_only_the_waiting_approver_changes_the_terms(self):
        self.order.payment_term_id = self.term60
        request = self.ask()
        for user in (self.seller, self.other, self.accountant):
            with self.assertRaises(AccessError), self.cr.savepoint():
                request.with_user(user).write({'ok_dp_percent': 0.9})
        chief = request.with_user(self.boss)
        with self.assertRaises(AccessError), self.cr.savepoint():
            chief.write({'dp_percent': 0.9})
        for vals in ({'ok_dp_percent': 1.5}, {'ok_amount': 1}):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                chief.write(vals)
                chief.decide('approve')
        chief.decide('approve')
        with self.assertRaises(AccessError), self.cr.savepoint():
            chief.write({'ok_dp_percent': 0.9})

    def test_33_one_request_covers_everything(self):
        self.product.sale_moq = 10
        self.order.write({'payment_term_id': self.term60.id, 'prepayment_percent': 0})
        request = self.ask()
        for text in ('60 hari', 'DP 0%', 'minimum 10'):
            self.assertIn(text, request.summary)
        request.with_user(self.boss).decide('approve')
        self.order.action_confirm()
        self.assertEqual(self.order.state, 'sale')

    def test_34_every_way_in(self):
        self.product.sale_moq = 10
        with self.assertRaisesRegex(UserError, 'minimum 10'):
            self.quote(state='sent')
        with self.assertRaisesRegex(UserError, 'minimum 10'):
            self.quote(state='sale')
        with self.assertRaisesRegex(UserError, 'minimum 10'):
            self.order.write({'state': 'sale'})
        product = self.ready_product(name='Produk Inquiry Uji')
        product.sale_moq = 5
        order = self.env['sale.order'].browse(self.quote_from_inquiry(product).id)
        self.assertIn('minimum 5', order.control_note)
        result = self.env['sale.order'].with_user(self.seller).load(
            ['partner_id/.id', 'state', 'order_line/product_id/.id', 'order_line/product_uom_qty', 'order_line/price_unit'],
            [[str(self.partner.id), 'sale', str(self.product.product_variant_id.id), '2', str(20 * M)]])
        self.assertFalse(result['ids'])
        self.assertIn('minimum 10', result['messages'][0]['message'])

    def quote_from_inquiry(self, product):
        inquiry = self.inquiry({'product_tmpl_id': product.id, 'qty': 1})
        inquiry.line_ids.with_user(self.sales).action_calculate_price() if hasattr(inquiry.line_ids, 'action_calculate_price') else None
        return PricingCommon.quote(self, inquiry)

    def test_35_customer_cannot_reduce_below_minimum(self):
        self.product.sale_moq = 10
        self.order.order_line.product_uom_qty = 10
        self.order.action_quotation_sent()
        self.assertFalse(self.order.sudo()._quote_portal_blocker(0))
        self.order.order_line.sudo().product_uom_qty = 3
        self.assertIn('minimum 10', self.order.sudo()._quote_portal_blocker(0))

    def test_36_form(self):
        with Form(self.env['sale.order'].with_user(self.seller)) as form:
            form.partner_id = self.partner
            self.assertEqual(form.payment_term_id, self.term30)
            form.payment_term_id = self.term60
        self.assertTrue(form.record.control_note, 'draf tetap tersimpan')
        self.assertIn('partner', self.env['clickerp.sale.exception'].with_user(self.boss).get_view(view_type='form')['arch'])
        self.Control.with_user(self.boss).browse(self.Control.with_user(self.boss).action_open_current()['res_id']).read()

    def test_37_guides_follow_the_state(self):
        def titles():
            return [g['title'] for g in self.env['clickerp.guide.service'].with_user(self.seller).for_record('sale.order', self.order.id)]
        self.order.payment_term_id = self.term60
        self.assertIn('Penawaran ini perlu persetujuan', titles())
        request = self.ask()
        self.assertIn('Menunggu keputusan penyetuju', titles())
        self.assertNotIn('Penawaran belum dikonfirmasi', titles(), 'jangan menyarankan Kirim selagi tertahan')
        request.with_user(self.boss).decide('approve')
        self.order.action_quotation_sent()
        self.assertEqual(titles(), ['Penawaran sudah di tangan pelanggan'])
        self.order.action_quote_revise()
        self.assertEqual(titles(), ['Revisi siap dikirim ulang'])

    # ------------------------------------------------------------------ setelah pesanan dikonfirmasi
    def ask_term(self, order, term, reason='Pelanggan minta mundur'):
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.seller).browse(order.with_user(self.seller).action_request_exception()['res_id'])
        with Form(wizard) as form:
            form.payment_term_id = term
            form.reason_note = reason
        wizard.action_submit()
        return order.exception_ids.sorted('id')[-1]

    def test_40_confirmed_longer_term_is_held(self):
        self.order.action_confirm()
        for vals in ({'payment_term_id': self.term60.id}, {'prepayment_percent': 0.05}):
            with self.assertRaisesRegex(UserError, 'Ajukan Termin'), self.cr.savepoint():
                self.order.write(vals)
        self.assertEqual(self.order.payment_term_id, self.term30)
        self.order.write({'payment_term_id': False})
        self.assertFalse(self.order.payment_term_id, 'lebih cepat lunas tidak menambah risiko')
        self.order.write({'payment_term_id': self.term30.id, 'client_order_ref': 'PO-2'})

    def test_41_confirmed_order_already_riskier_can_still_be_edited(self):
        """Standar diperketat sesudah konfirmasi: isi lain tetap bisa diubah, hanya termin yang tidak boleh makin panjang."""
        self.order.action_confirm()
        self.control.payment_term_id = self.env['account.payment.term'].create({'name': 'Tunai uji'})
        self.order.write({'client_order_ref': 'PO-3', 'payment_term_id': self.term30.id})
        self.order.order_line.product_uom_qty = 2
        with self.assertRaisesRegex(UserError, 'Ajukan Termin'):
            self.order.payment_term_id = self.term60

    def test_42_confirmed_term_request_applies(self):
        self.order.action_confirm()
        request = self.ask_term(self.order, self.term60)
        self.assertEqual((request.state, request.term_days, self.order.payment_term_id), ('pending', 60, self.term30))
        self.assertIn('pelunasan 60 hari, standarnya 30 hari', request.summary)
        with self.assertRaisesRegex(UserError, 'orang lain'):
            request.decide('approve')
        request.with_user(self.boss).decide('approve')
        self.assertEqual((request.state, self.order.payment_term_id, self.order.state), ('approved', self.term60, 'sale'))
        self.assertNotIn('siap dikirim', ' '.join(self.order.message_ids.mapped('body')))

    def test_43_confirmed_term_request_refused_or_stale(self):
        self.order.action_confirm()
        request = self.ask_term(self.order, self.term60)
        request.with_user(self.boss).decide('reject', 'Masih menunggak')
        self.assertEqual(self.order.payment_term_id, self.term30)
        request = self.ask_term(self.order, self.term60)
        self.assertIn('menunggu keputusan', self.order.control_note)
        self.order.order_line.product_uom_qty = 5
        self.assertEqual(request.state, 'invalidated', 'nilainya naik sejak diajukan')
        with self.assertRaisesRegex(UserError, 'tidak perlu persetujuan'):
            self.ask_term(self.order, self.term30)
        self.order.sudo().action_lock()
        with self.assertRaisesRegex(UserError, 'terkunci'):
            self.order.action_request_exception()
