import base64
import io
import os
from datetime import timedelta
from unittest.mock import patch

from PIL import Image

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.binary import BinaryBytes


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestMoneyControlRoles(TransactionCase):
    """Satu alur penuh dengan paket peran yang sebenarnya: Akuntan mencari, Staf Penjualan menjawab, Direktur membaca."""

    def _user(self, role):
        return self.env['res.users'].with_context(no_reset_password=True).create({'name': role, 'login': f'mc_{role}', 'email': f'{role}@example.com', 'group_ids': [(6, 0, self.env.ref(f'clickerp_roles.{role}').ids)]})

    def setUp(self):
        super().setUp()
        self.accountant, self.sales, self.director = map(self._user, ('role_accountant', 'role_sales', 'role_director'))
        self.journal = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        self.customer = self.env['res.partner'].create({'name': 'PT Pemilik Uang Uji', 'user_id': self.sales.id})
        self.today = fields.Date.context_today(self.customer)
        self.line = self.env['account.bank.statement.line'].create({'journal_id': self.journal.id, 'date': self.today, 'payment_ref': 'SETORAN TUNAI', 'amount': 1500000, 'account_number': '998877'})

    def _run(self, action, user, **values):
        wizard = self.env[action['res_model']].with_user(user).browse(action['res_id'])
        wizard.write(values)
        return wizard

    def _work(self, user):
        return [row for bucket in [self.env['clickerp.my.work'].with_user(user)._activities()] for row in bucket if row.get('model') == 'clickerp.fund.case']

    def test_from_unknown_money_to_a_paid_invoice(self):
        case = self.env['clickerp.fund.case'].browse(self.line.with_user(self.accountant).action_money_case()['res_id']).with_user(self.accountant)
        case.action_investigate()
        self.assertTrue(self._work(self.accountant), 'penyelidikannya tampil di Pekerjaan Saya')
        self._run(case.action_ask(), self.accountant, user_id=self.sales.id, note='Kenal?').action_confirm()
        self.assertTrue(self._work(self.sales), 'pertanyaannya tampil di Pekerjaan Saya sales')
        asked = case.with_user(self.sales)
        self.assertTrue(asked.can_answer and asked.get_view(view_type='form')['arch'])
        self._run(asked.action_answer(), self.sales, partner_id=self.customer.id).action_known()
        self.assertFalse(self._work(self.sales))
        invoice = self.env['account.move'].with_user(self.accountant).create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': self.today - timedelta(days=9), 'invoice_line_ids': [
            (0, 0, {'name': 'Jasa', 'quantity': 1, 'price_unit': 1500000, 'tax_ids': [(5,)]})]})
        invoice.action_post()
        self._run(case.action_owner(), self.accountant, basis='sales').action_confirm()
        self.assertFalse(self._work(self.accountant))
        receivable = invoice.line_ids.filtered(lambda aml: aml.account_id.account_type == 'asset_receivable')
        self.line.with_user(self.accountant).clickerp_reconcile([{'aml_id': receivable.id}])
        self.assertEqual((case.state, case.partner_id, invoice.payment_state in ('paid', 'in_payment')), ('closed', self.customer, True))
        self.assertTrue(case.with_user(self.director).read(['state', 'amount', 'sender_account']))
        self.assertFalse(self.env['clickerp.money.event']._verify(self.env.company))

    def test_menus_follow_the_role(self):
        visible = lambda user, name: self.env.ref(f'clickerp_money_control.{name}').id in self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()     # noqa: E731
        manager = self._user('role_finance_manager')
        self.assertEqual([visible(u, 'menu_fund_case') for u in (self.accountant, self.director, self.sales)], [True, True, False])
        self.assertEqual([visible(u, 'menu_setup') for u in (manager, self.accountant)], [True, False])
        self.assertEqual([visible(u, 'menu_refund_request') for u in (self.accountant, self.director, self.sales)], [True, True, False])
        self.assertEqual([visible(u, 'menu_refund_contact') for u in (self.accountant, self.director, self.sales)], [True, False, False])
        self.assertEqual([visible(u, 'menu_refund_type') for u in (manager, self.accountant)], [True, False])
        self.assertEqual([visible(u, 'menu_refund_rule') for u in (manager, self.accountant)], [True, False])

    def test_summary_follows_the_role(self):
        """Keuangan dan pimpinan membuka Ringkasan; polanya hanya untuk yang tidak mengerjakan pengajuannya."""
        menus = lambda user: self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()      # noqa: E731
        summary, manager = self.env.ref('clickerp_money_control.menu_summary').id, self._user('role_finance_manager')
        self.assertEqual([summary in menus(u) for u in (manager, self.director, self.accountant, self.sales)], [True, True, True, False])
        page = lambda user: self.env['clickerp.money.summary'].with_user(user).get_page({'period': 'all'})       # noqa: E731
        self.assertEqual([page(u)['sees_patterns'] for u in (manager, self.director, self.accountant)], [True, True, False])
        self.assertEqual(sum(len(section['cards']) for section in page(self.director)['sections']), 12)
        with self.assertRaises(AccessError):
            page(self.sales)
        Rule = self.env['clickerp.insight.rule']
        self.assertTrue(Rule.search([('code', '=', 'money_refund_attention')]), 'barisnya bisa diatur di Pengaturan Insights')
        admin = self._user('role_sales_admin')
        self.assertEqual([Rule.with_user(u)._summary_scope('money_refund_attention') is not None for u in (self.accountant, self.director, self.sales, admin)], [True, True, False, False])

    def test_refund_follows_the_role(self):
        """Akuntan mengundang dan memeriksa, Direktur hanya membaca, sales tidak melihat apa pun, dan portal tetap tertutup sampai Manajer Keuangan membukanya."""
        key = 'v1:' + base64.b64encode(b'r' * 32).decode()
        with patch.dict(os.environ, {'MONEY_ENCRYPTION_KEY': key}):
            self.customer.write({'email': 'pemilik.uang@example.com', 'is_company': False})
            Contact = self.env['clickerp.refund.contact']
            for user in (self.sales, self.director):
                with self.assertRaises(AccessError):
                    Contact.with_user(user)._invite(self.customer)
            self.env['clickerp.refund.invite'].with_user(self.accountant).create({'partner_id': self.customer.id}).action_confirm()
            portal = self.customer.user_ids
            self.assertTrue(portal._is_portal())
            self.assertFalse(Contact._for_user(portal), 'portalnya masih tertutup')
            self.env.company.money_portal_state = 'trial'
            contact = Contact._for_user(portal)
            refund = self.env['clickerp.refund.request'].with_user(portal)._portal_save(contact, {
                'type': str(self.env.ref('clickerp_money_control.refund_type_wrong_transfer').id), 'amount': '1.500.000', 'date': str(self.today), 'reason': 'Salah kirim', 'dest': 'new', 'bank': 'Bank',
                'number': '998877665', 'holder': self.customer.name})
            self.assertTrue(refund.with_user(self.director).read(['state', 'dest_last4', 'risk']))
            for user in (self.sales, self._user('role_hr_manager')):
                self.assertFalse(self.env['clickerp.refund.request'].with_user(user).has_access('read'))
            with self.assertRaises(AccessError):
                refund.with_user(self.director).action_show_account()
            self.assertIn('998877665', refund.with_user(self.accountant).action_show_account()['params']['message'])

    def test_refund_is_decided_by_the_director(self):
        """Dengan paket peran sebenarnya: Akuntan membuatkan, rekannya memastikan pelanggan, Manajer Keuangan memilih penyetuju, dan Direktur memutuskan dari Persetujuan."""
        manager, second = self._user('role_finance_manager'), self.accountant.copy({'login': 'mc_akuntan_dua', 'email': 'dua@example.com'})
        with patch.dict(os.environ, {'MONEY_ENCRYPTION_KEY': 'v1:' + base64.b64encode(b'r' * 32).decode()}):
            case = self.env['clickerp.fund.case'].browse(self.line.with_user(self.accountant).action_money_case()['res_id']).with_user(self.accountant)
            self._run(case.action_owner(), self.accountant, partner_id=self.customer.id, basis='proof', note='FT-1', treatment='credit').action_confirm()
            rule = self.env.ref('clickerp_money_control.refund_rule_small').with_user(manager)
            self._run(rule.action_open_approvers(), manager, line_ids=[(5, 0, 0), (0, 0, {'user_id': self.director.id})]).action_confirm()
            wizard = self.env['clickerp.refund.new'].with_user(self.accountant).create({'partner_id': self.customer.id})
            wizard.write({'source_move_id': self.line.move_id.id, 'type_id': self.env.ref('clickerp_money_control.refund_type_overpaid').id, 'reason': 'Lebih bayar'})
            refund = self.env['clickerp.refund.request'].browse(wizard.action_confirm()['res_id'])
            self._run(refund.with_user(second).action_manual_verify(), second, note='Ditelepon ke nomor lama').action_confirm()
            refund.with_user(self.accountant).action_request_approval()
            approval = refund.sudo()._approval_requests()[:1]
            self.assertEqual(approval.approver_ids.user_id, self.director)
            for person in (self.accountant, second, manager):
                with self.assertRaises(UserError):
                    approval.with_user(person).action_approve()
            self.assertTrue(approval.with_user(self.director).read(['reason', 'amount']))
            approval.with_user(self.director).action_approve()
            self.assertEqual(refund.state, 'approved')
            for person in (self.accountant, manager):
                with self.assertRaises(AccessError):
                    refund.with_user(person).action_pay()
            manager.group_ids = [(4, self.env.ref('clickerp_money_control.group_money_payer').id)]
            pay = self._run(refund.with_user(manager).action_pay(), manager, bank_date=self.today, bank_reference='TRX 001', proof_name='bukti.png', proof=BinaryBytes(self._picture()))
            pay.action_confirm()
            payment = refund.sudo().disbursement_ids.payment_id
            self.assertEqual((refund.state, refund.outcome, payment.amount), ('paid', 'waiting', 1500000))
            out = self.env['account.bank.statement.line'].create({'journal_id': payment.journal_id.id, 'date': self.today, 'payment_ref': f'TRF {refund.name}', 'amount': -1500000, 'account_number': '998877'})
            suggested = out.with_user(self.accountant).clickerp_suggest()
            self.assertIn(payment.move_id.name, str(suggested), 'berita transfernya dikenali Rekonsiliasi')
            line = payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.outstanding_account_id)
            out.with_user(self.accountant).clickerp_reconcile([{'aml_id': line.id}])
            self.assertEqual(refund.outcome, 'done')
            self.assertFalse(self.env['clickerp.money.event']._verify(self.env.company))

    def _picture(self):
        out = io.BytesIO()
        Image.new('RGB', (20, 20), (9, 90, 200)).save(out, 'PNG')
        return out.getvalue()
