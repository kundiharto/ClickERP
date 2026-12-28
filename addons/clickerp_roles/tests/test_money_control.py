from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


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
