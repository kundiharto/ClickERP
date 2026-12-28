"""Tutup Peluang: satu alasan untuk penawaran, peluang, dan Inquiry yang saling tertaut."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from .test_inquiry import InquiryCommon


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestCloseDeal(InquiryCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.other = new_test_user(cls.env, 'tutup_lain', 'base.group_user,clickerp_pi_core.group_pi_sales', email='tutup_lain@example.com')
        cls.reason = cls.env['crm.lost.reason'].create({'name': 'Harga Uji'})

    def deal(self, sent=True, **vals):
        """Inquiry beserta peluang dan penawarannya, milik satu sales."""
        product = self.ready_product(name=f'Alat Uji {self.env["pi.inquiry"].search_count([])}', part=False)
        inquiry = self.customer_inquiry([{'name': 'a', 'product_tmpl_id': product.id}], **vals)
        order = self.env['sale.order'].with_user(self.sales).browse(inquiry.action_quick_quote()['res_id'])
        if sent:
            order.action_quotation_sent()
        return inquiry, inquiry.lead_id, order

    def extra_quote(self, lead, user=None):
        return self.env['sale.order'].with_user(user or self.sales).create({'partner_id': self.partner.id, 'opportunity_id': lead.id, 'order_line': [
            Command.create({'product_id': self.make_product('Barang Lain').product_variant_id.id, 'price_unit': 50})]})

    def window(self, record, method='action_close_lost', user=None):
        action = getattr(record.with_user(user or self.sales), method)()
        self.assertEqual((action['res_model'], action['name'], action['target']), ('crm.lead.lost', 'Tutup Peluang', 'new'))
        return self.env['crm.lead.lost'].with_user(user or self.sales).browse(action['res_id'])

    def row(self, wizard, record):
        return wizard.line_ids.filtered(lambda l: (l.res_model, l.res_id) == (record._name, record.id))

    def close(self, wizard, **vals):
        wizard.write({'lost_reason_id': self.reason.id, **vals})
        return wizard.action_lost_reason_apply()

    # ------------------------------------------------------------------ satu alasan untuk semuanya
    def test_01_from_quotation(self):
        inquiry, lead, order = self.deal()
        wizard = self.window(order)
        self.assertEqual({(l.res_model, l.res_id, l.selected) for l in wizard.line_ids}, {(r._name, r.id, True) for r in (order, lead, inquiry)})
        self.close(wizard, competitor='Toko Sebelah Uji', competitor_price=900, lost_feedback='<p>Kalah cepat</p>')
        self.assertEqual((order.state, inquiry.state, lead.won_status), ('cancel', 'lost', 'lost'))
        self.assertEqual((order.lost_reason_id, lead.lost_reason_id, inquiry.lost_reason), (self.reason, self.reason, 'Harga Uji'))
        for record in (order, lead, inquiry):
            self.assertEqual((record.lost_competitor, record.lost_competitor_price, record.lost_currency_id), ('Toko Sebelah Uji', 900, order.currency_id))
            history = ' '.join(record.sudo().message_ids.mapped('body'))
            self.assertIn('Toko Sebelah Uji', history)
            if record != lead:      # di peluang, catatannya ditulis pelacak bawaan CRM
                self.assertIn('Kalah cepat', history)

    def test_02_other_active_quotation_keeps_the_deal_open(self):
        inquiry, lead, order = self.deal()
        second = self.extra_quote(lead)
        wizard = self.window(order)
        self.assertFalse(self.row(wizard, second), 'penawaran lain tidak ikut ditutup dari sini')
        self.assertFalse(self.row(wizard, lead).selected)
        self.assertIn(second.name, self.row(wizard, lead).note)
        result = self.close(wizard)
        self.assertEqual((order.state, lead.won_status, second.state), ('cancel', 'pending', 'draft'))
        self.assertIn(second.name, result['params']['message'])
        self.close(self.window(second))
        self.assertEqual((second.state, lead.won_status), ('cancel', 'lost'))

    def test_03_from_opportunity(self):
        inquiry, lead, order = self.deal()
        action = self.env['ir.actions.act_window']._for_xml_id('crm.crm_lead_lost_action')
        with Form(self.env[action['res_model']].with_user(self.sales).with_context(active_model='crm.lead', active_ids=lead.ids, default_lead_ids=lead.ids)) as form:
            self.assertEqual(len(form.line_ids), 3, 'jendela Gagal bawaan memuat dokumen tertautnya')
            form.lost_reason_id = self.reason
        form.record.action_lost_reason_apply()
        self.assertEqual((order.state, inquiry.state, lead.won_status, lead.active), ('cancel', 'lost', 'lost', False))

    def test_04_from_inquiry(self):
        inquiry, lead, order = self.deal()
        self.close(self.window(inquiry, 'action_lost'))
        self.assertEqual((order.state, inquiry.state, lead.won_status), ('cancel', 'lost', 'lost'))

    def test_05_cancel_inquiry(self):
        """Batalkan biasanya untuk Inquiry dobel atau salah ketik, jadi dokumen lainnya tidak tercentang dan alasannya tidak diminta."""
        inquiry, lead, order = self.deal()
        wizard = self.window(inquiry, 'action_close_cancel')
        self.assertEqual((self.row(wizard, inquiry).selected, self.row(wizard, order).selected, self.row(wizard, lead).selected, wizard.reason_needed), (True, False, False, False))
        wizard.action_lost_reason_apply()
        self.assertEqual((inquiry.state, order.state, lead.won_status), ('cancelled', 'sent', 'pending'))

    def test_05b_cancel_inquiry_with_its_deal(self):
        """Pelanggan membatalkan seluruhnya: yang dicentang ikut ditutup, dan barulah alasannya wajib. Inquiry-nya tetap Dibatalkan, bukan Kalah."""
        inquiry, lead, order = self.deal()
        wizard = self.window(inquiry, 'action_close_cancel')
        (self.row(wizard, order) | self.row(wizard, lead)).selected = True
        with self.assertRaisesRegex(UserError, 'alasan'), self.cr.savepoint():
            wizard.action_lost_reason_apply()
        self.close(wizard)
        self.assertEqual((inquiry.state, inquiry.lost_reason, lead.won_status), ('cancelled', 'Harga Uji', 'lost'))

    def test_06_unticked_documents_stay_open(self):
        inquiry, lead, order = self.deal()
        wizard = self.window(order)
        with Form(wizard) as form:
            with form.line_ids.edit(wizard.line_ids.mapped('res_model').index('crm.lead')) as line:
                line.selected = False
            form.lost_reason_id = self.reason
        form.record.action_lost_reason_apply()
        self.assertEqual((order.state, inquiry.state, lead.won_status), ('cancel', 'lost', 'pending'))

    def test_07_unticked_quotation_keeps_its_deal_open(self):
        """Dari Inquiry, penawarannya tidak jadi ditutup: peluangnya masih punya penawaran aktif, jadi ikut terbuka."""
        inquiry, lead, order = self.deal()
        wizard = self.window(inquiry, 'action_lost')
        self.row(wizard, order).selected = False
        self.close(wizard)
        self.assertEqual((inquiry.state, order.state, lead.won_status), ('lost', 'sent', 'pending'))

    def test_08_reason_is_required(self):
        _inquiry, lead, order = self.deal()
        for record, method in ((order, 'action_close_lost'), (lead, 'action_close_lost')):
            with self.assertRaisesRegex(UserError, 'alasan'), self.cr.savepoint():
                self.window(record, method).action_lost_reason_apply()

    def test_09_plain_cancel_stays_easy(self):
        """Salah ketik atau dobel: tombol Batal tetap satu langkah dan tidak mencatat kekalahan."""
        inquiry, lead, order = self.deal()
        order.action_cancel()
        self.assertEqual((order.state, order.lost_reason_id.id, lead.won_status, inquiry.state), ('cancel', False, 'pending', 'quoted'))

    def test_10_other_request_on_the_same_lead(self):
        inquiry, lead, order = self.deal()
        sibling = self.customer_inquiry([{'name': 'kebutuhan lain'}], lead_id=lead.id)
        wizard = self.window(inquiry, 'action_lost')
        self.assertIn(sibling.name, self.row(wizard, lead).note)
        self.close(wizard)
        self.assertEqual((inquiry.state, order.state, sibling.state, lead.won_status), ('lost', 'cancel', 'new', 'pending'))

    def test_11_quotation_without_opportunity(self):
        order = self.env['sale.order'].with_user(self.sales).create({'partner_id': self.partner.id})
        self.close(self.window(order), competitor='Toko Sebelah Uji')
        self.assertEqual((order.state, order.lost_reason_id, order.lost_competitor), ('cancel', self.reason, 'Toko Sebelah Uji'))

    # ------------------------------------------------------------------ hak
    def test_20_documents_of_others_are_left_alone(self):
        inquiry, lead, order = self.deal()
        lead.sudo().user_id = self.other
        wizard = self.window(order)
        row = self.row(wizard, lead)
        self.assertEqual((row.selected, 'hak' in row.note), (False, True))
        row.selected = True       # dipaksa lewat panggilan langsung
        self.close(wizard)
        self.assertEqual((order.state, lead.sudo().won_status, inquiry.state), ('cancel', 'pending', 'lost'))
        with self.assertRaises(AccessError):
            order.with_user(self.other).action_close_lost()

    def test_21_rows_cannot_be_forged(self):
        _inquiry, _lead, order = self.deal()
        stranger = self.extra_quote(self.env['crm.lead'].with_user(self.sales).create({'name': 'Peluang lain', 'partner_id': self.partner.id}))
        wizard = self.window(order)
        self.row(wizard, order.opportunity_id).write({'res_model': 'sale.order', 'res_id': stranger.id, 'selected': True})
        self.close(wizard)
        self.assertEqual(stranger.state, 'draft', 'hanya dokumen yang memang tertaut')

    def test_22_internal_inquiry_has_no_lost(self):
        inquiry = self.internal_inquiry(user=self.sales)
        with self.assertRaisesRegex(UserError, 'internal'):
            inquiry.action_lost()
        inquiry.action_cancel()
        self.assertEqual(inquiry.state, 'cancelled')

    def test_23_only_open_quotations(self):
        _inquiry, _lead, order = self.deal()
        order.action_confirm()
        with self.assertRaisesRegex(UserError, 'pesanan'):
            order.action_close_lost()

    def test_24_plain_salesman_still_closes_the_opportunity(self):
        """Sales tanpa hak Inquiry tetap bisa menutup peluangnya seperti biasa; Inquirynya disebut tetap terbuka."""
        plain = new_test_user(self.env, 'tutup_polos', 'base.group_user,sales_team.group_sale_salesman', email='tutup_polos@example.com')
        inquiry, lead, order = self.deal()
        lead.sudo().user_id = plain
        order.sudo().user_id = plain
        wizard = self.window(lead, user=plain)
        self.assertEqual({l.res_model: l.selected for l in wizard.line_ids}, {'crm.lead': True, 'sale.order': True, 'pi.inquiry': False})
        self.assertNotIn(inquiry.name, wizard.line_ids.mapped('name'))
        result = self.close(wizard)
        self.assertEqual((order.state, lead.sudo().won_status, inquiry.state), ('cancel', 'lost', 'quoted'))
        self.assertIn('Tetap terbuka', result['params']['message'])

    # ------------------------------------------------------------------ membuka kembali
    def test_30_reopening(self):
        inquiry, lead, order = self.deal()
        self.close(self.window(order), competitor='Toko Sebelah Uji', competitor_price=900)
        lead.action_restore()
        inquiry.action_reopen()
        order.action_draft()
        for record in (order, lead, inquiry):
            self.assertEqual((record.lost_competitor, record.lost_competitor_price), (False, 0), record._name)
        self.assertFalse(order.lost_reason_id or lead.lost_reason_id or inquiry.lost_reason)
        self.assertEqual((order.state, lead.won_status), ('draft', 'pending'))
        self.assertNotIn(inquiry.state, ('lost', 'cancelled'))
        self.assertIn('Harga Uji', ' '.join(inquiry.sudo().message_ids.mapped('body')), 'alasan lamanya tetap terbaca di riwayat')

    def test_31_cancelled_order_takes_back_the_win(self):
        inquiry, _lead, order = self.deal()
        order.action_confirm()
        self.assertEqual(inquiry.state, 'won')
        order.with_context(disable_cancel_warning=True).action_cancel()
        self.assertEqual(inquiry.state, 'quoted')
        order.action_draft()
        order.action_confirm()
        self.assertEqual(inquiry.state, 'won')

    def test_32_win_stays_while_another_order_stands(self):
        inquiry, _lead, order = self.deal()
        product = self.ready_product(name='Alat Kedua', part=False)
        self.env['pi.inquiry.line'].with_user(self.sales).create({'inquiry_id': inquiry.id, 'name': 'b', 'product_tmpl_id': product.id})
        second = self.env['sale.order'].with_user(self.sales).browse(inquiry.action_quick_quote()['res_id'])
        (order | second).action_confirm()
        order.action_cancel()
        self.assertEqual(inquiry.state, 'won')
        second.action_cancel()
        self.assertEqual(inquiry.state, 'quoted')

    def test_33_older_win_without_a_record_of_its_past(self):
        inquiry, _lead, order = self.deal()
        order.action_confirm()
        inquiry.sudo().write({'state_before_won': False})
        order.action_cancel()
        self.assertEqual(inquiry.state, 'quoted')
