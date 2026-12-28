from odoo import Command, fields
from odoo.tests import TransactionCase, new_test_user

J = 1_000_000
KEYS = ('payment', 'batch', 'entry', 'credit')


class ControlCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env.user)
        cls.env['clickerp.finance.control'].search([]).unlink()
        cls.control = cls.env['clickerp.finance.control'].create({'company_id': cls.env.company.id})
        cls.payer = new_test_user(cls.env, 'pembayar.uji', groups='clickerp_roles.role_finance_manager,base.group_partner_manager', name='Staf Keuangan', email='pembayar@example.com')
        cls.boss = new_test_user(cls.env, 'penyetuju.uji', groups='base.group_user', name='Penyetuju Uang', email='penyetuju@example.com')
        cls.category = cls.env.ref('clickerp_roles.category_transaction')
        cls.category.write({'manager_approval': False, 'sequential': False, 'approval_minimum': 1, 'approver_ids': [Command.clear(), Command.create({'user_id': cls.boss.id})]})
        cls.control.write({f'{key}_on': False for key in KEYS} | {f'{key}_min': 0 for key in KEYS} | {'payment_days': 0})
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.bank.bank_account_id = cls.env['res.partner.bank'].create({'account_number': '9990001234', 'partner_id': cls.env.company.partner_id.id, 'bank_name': 'Bank Uji'})
        cls.vendor, cls.other = cls.env['res.partner'].create([{'name': 'Pemasok Satu'}, {'name': 'Pemasok Dua'}])
        cls.account, cls.account2 = cls.env['res.partner.bank'].create([
            {'account_number': f'777000{n}', 'partner_id': vendor.id, 'bank_name': 'Bank Uji'} for n, vendor in enumerate((cls.vendor, cls.other))])
        cls.expense = cls.env['account.account'].search([('account_type', '=', 'expense'), ('company_ids', 'in', cls.env.company.id)], limit=1)
        cls.income = cls.env['account.account'].search([('account_type', '=', 'income'), ('company_ids', 'in', cls.env.company.id)], limit=1)
        cls.general = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.env.company.id)], limit=1)
        cls.Request = cls.env['clickerp.approval.request']

    @classmethod
    def bill(cls, amount, partner=None, move_type='in_invoice'):
        move = cls.env['account.move'].create({'move_type': move_type, 'partner_id': (partner or cls.vendor).id, 'invoice_date': cls.today, 'invoice_date_due': cls.today, 'invoice_payment_term_id': False,
                                               'ref': f'INV-{cls.env["account.move"].search_count([])}', 'invoice_line_ids': [Command.create({'name': 'Barang', 'price_unit': amount, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def register(self, bills, user=None, **vals):
        return self.env['account.payment.register'].with_user(user or self.payer).with_context(active_model='account.move', active_ids=bills.ids).create({'journal_id': self.bank.id, **vals})

    def pay(self, bills, **vals):
        return self.register(bills, **vals)._create_payments()

    def direct(self, amount, partner=None, **vals):
        partner = partner or self.vendor
        return self.env['account.payment'].with_user(self.payer).create({
            'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': partner.id, 'amount': amount, 'journal_id': self.bank.id, 'date': self.today,
            'partner_bank_id': partner.bank_ids[:1].id, **vals})

    def approve(self, record):
        request = record._approval_requests()[:1]
        self.assertEqual(request.state, 'pending')
        request.with_user(self.boss).action_approve()
        self.env.invalidate_all()
        return request

    def refuse(self, record):
        record._approval_requests()[:1].with_user(self.boss).action_refuse('Belum perlu')
        self.env.invalidate_all()
