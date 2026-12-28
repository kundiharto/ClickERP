from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_pricing.tests.common import M

from . import test_control, test_overdue


@tagged('post_install', '-at_install', 'clickerp_sale_control')
class TestCreditLimit(test_control.TestSaleControl):
    """Penawaran yang membuat piutang melewati batas kredit pelanggan ditahan sampai dibayar atau disetujui."""

    invoice, pay = test_overdue.TestOverdueHold.invoice, test_overdue.TestOverdueHold.pay

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.control.write({'credit_mode': 'hold', 'dp_percent': 0})
        cls.limit(cls.partner, 25 * M)     # penawaran ujinya 20 juta

    @classmethod
    def limit(cls, partner, amount):
        partner.sudo().with_company(cls.control.company_id).credit_limit = amount
        cls.env.invalidate_all()

    def test_60_held_until_paid(self):
        self.assertFalse(self.order.control_note, 'masih di bawah batas')
        move = self.invoice(6 * M, 0)
        self.assertIn('batas kredit', self.order.control_note)
        self.assertNotRegex(self.order.control_note, r'\d{3}\.\d{3}', 'nilainya hanya untuk penyetuju')
        for action in (self.order.action_quotation_sent, self.order.action_confirm):
            with self.assertRaisesRegex(UserError, 'batas kredit'):
                action()
        self.pay(move)
        self.order.action_quotation_sent()
        self.assertEqual(self.order.state, 'sent')

    def test_61_exactly_at_the_limit(self):
        move = self.invoice(5 * M, 0)
        self.assertFalse(self.order.control_note, 'tepat di batas belum melewati')
        self.pay(move, 1 * M)
        self.assertFalse(self.order.control_note)

    def test_62_confirmed_orders_count(self):
        self.limit(self.partner, self.order.amount_total * 1.5)
        self.order.action_confirm()
        self.env.invalidate_all()
        self.assertIn('batas kredit', self.quote().control_note, 'pesanan yang belum ditagih ikut dihitung')

    def test_63_no_limit_means_unlimited(self):
        self.limit(self.partner, 0)
        self.invoice(900 * M, 0)
        self.assertFalse(self.order.control_note)

    def test_64_company_contacts_share_the_limit(self):
        contact = self.env['res.partner'].create({'name': 'Bagian Pembelian', 'parent_id': self.partner.id})
        self.invoice(6 * M, 0, contact)
        self.assertTrue(self.order.control_note)
        self.assertTrue(self.quote(partner=contact).control_note)

    def test_65_paid_in_advance_adds_no_debt(self):
        self.invoice(6 * M, 0)
        self.order.prepayment_percent = 1.0
        self.assertFalse(self.order.control_note)

    def test_66_down_payment_reduces_the_debt(self):
        self.limit(self.partner, self.order.amount_total * 0.8)
        self.assertTrue(self.order.control_note)
        self.order.prepayment_percent = 0.5
        self.assertFalse(self.order.control_note)

    def test_66b_cash_terms_are_still_a_debt(self):
        self.invoice(6 * M, 0)
        self.order.payment_term_id = False
        self.assertTrue(self.order.control_note, 'tunai tanpa uang muka tetap piutang sampai dibayar')

    def test_66c_down_payment_removed_after_confirmation(self):
        self.limit(self.partner, 12 * M)
        self.order.prepayment_percent = 0.5
        self.order.action_confirm()
        self.env.invalidate_all()
        with self.assertRaisesRegex(UserError, 'batas kredit'):
            self.order.prepayment_percent = 0
        self.order.prepayment_percent = 0.6

    def test_67b_approval_covers_what_was_seen(self):
        self.limit(self.partner, 8 * M)
        self.order.prepayment_percent = 0.5
        request = self.ask()
        request.with_user(self.boss).decide('approve', 'Setengah di muka')
        self.assertFalse(self.order.control_note)
        self.order.prepayment_percent = 0
        self.assertTrue(self.order.control_note)
        self.assertEqual(request.state, 'invalidated')

    def test_67_approval_opens_this_quote_only(self):
        self.invoice(6 * M, 0)
        request = self.ask()
        self.assertTrue(request.credit_needed)
        self.assertFalse(request.overdue_needed or request.terms_needed)
        seen = request.with_user(self.boss)
        self.assertEqual(seen.partner_credit_limit, self.order.amount_total + 5 * M)
        self.assertEqual(seen.partner_credit_used, self.order.amount_total + 6 * M)
        with self.assertRaises(AccessError):
            request.with_user(self.seller).read(['partner_credit_used'])
        seen.decide('approve', 'Pelanggan lama')
        self.assertFalse(self.order.control_note)
        self.order.action_quotation_sent()
        self.assertTrue(self.quote().control_note)

    def test_68_payment_closes_the_request(self):
        move = self.invoice(6 * M, 0)
        request = self.ask()
        self.pay(move)
        self.assertEqual(request.state, 'invalidated')

    def test_69_three_choices(self):
        self.invoice(6 * M, 0)
        company = self.control.company_id
        self.control.credit_mode = 'warn'
        self.env.invalidate_all()
        self.assertTrue(company.account_use_credit_limit)
        self.assertFalse(self.order.control_note)
        self.assertIn('batas kredit', self.order.with_user(self.seller).partner_credit_warning)
        self.assertNotRegex(self.order.with_user(self.seller).partner_credit_warning, r'\d{3}[.,]\d{3}')
        self.assertRegex(self.order.with_user(self.boss).partner_credit_warning, r'\d{3}[.,]\d{3}')
        self.control.credit_mode = 'off'
        self.env.invalidate_all()
        self.assertFalse(company.account_use_credit_limit)
        self.assertFalse(self.order.control_note or self.order.partner_credit_warning)
        company.account_use_credit_limit = True      # dinyalakan dari Pengaturan bawaan
        self.env.invalidate_all()
        self.assertEqual(self.control.credit_mode, 'warn')

    def test_70_default_limit_for_everyone(self):
        other = self.env['res.partner'].create({'name': 'Tanpa Batas Sendiri'})
        quote = self.quote(partner=other)
        self.assertFalse(quote.control_note)
        self.control.credit_default = 1
        self.env.invalidate_all()
        self.assertTrue(quote.control_note)

    def test_71_who_may_change_it(self):
        biller = new_test_user(self.env, 'penagih.kredit', groups='account.group_account_invoice,sales_team.group_sale_salesman_all_leads,base.group_partner_manager')
        with self.assertRaises(AccessError):
            self.control.with_user(self.seller).write({'credit_mode': 'off'})
        with self.assertRaises(AccessError):
            self.partner.with_user(biller).credit_limit = 999 * M
        with self.assertRaises(AccessError):
            self.partner.with_user(biller).use_partner_credit_limit = False
        with self.assertRaises(AccessError):
            self.env['res.partner'].with_user(biller).create({'name': 'Baru', 'credit_limit': 999 * M})
        self.control.credit_default = 25 * M
        with Form(self.env['res.partner'].with_user(biller)) as form:      # formulirnya terisi batas umum
            form.name = 'Pelanggan Baru Biasa'
        chief = new_test_user(self.env, 'kepala.keuangan', groups='account.group_account_manager,base.group_partner_manager')
        self.partner.with_user(chief).with_context(tracking_disable=False).credit_limit = 7 * M
        self.assertIn('7.000.000', self.partner.message_ids[0].body.replace(',', '.'))
        self.control.credit_mode = 'warn'
        self.partner.with_user(biller).credit_limit = 8 * M

    def test_72_confirmed_order_is_untouched(self):
        self.order.action_confirm()
        self.invoice(60 * M, 0)
        self.assertFalse(self.order.control_note)
        self.order.order_line[0].name = 'Catatan baru'

    def test_73_foreign_currency(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        self.env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': self.control.company_id.id, 'name': '2020-01-01', 'inverse_company_rate': 16000})
        self.limit(self.partner, 1 * M)
        quote = self.quote()
        quote.write({'currency_id': usd.id})
        quote.order_line.price_unit = 50 / sum(quote.order_line.mapped('product_uom_qty'))
        self.assertFalse(quote._control_issues()['credit'], '50 dolar = 800 ribu')
        quote.order_line.price_unit = 100 / sum(quote.order_line.mapped('product_uom_qty'))
        self.assertTrue(quote._control_issues()['credit'])


for _name in dir(test_control.TestSaleControl):
    if _name.startswith('test_') and callable(getattr(test_control.TestSaleControl, _name)):
        setattr(TestCreditLimit, _name, None)
