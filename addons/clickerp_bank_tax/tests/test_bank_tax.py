from datetime import date

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.binary import BinaryBytes

D = date(2032, 3, 10)


@tagged('post_install', '-at_install', 'clickerp_bank_tax')
class TestBankTax(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.user = new_test_user(cls.env, 'rekon_pph', 'base.group_user,account.group_account_user', email='rekon_pph@example.com')
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        cls.prepaid = cls.env['account.account'].create({'code': '998201', 'name': 'PPh Dibayar Dimuka Uji', 'account_type': 'asset_prepayments'})
        cls.env['clickerp.tax.config']._get(cls.company).withheld_account_id = cls.prepaid
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan Pemotong'})
        cls.tax = cls.env['account.tax'].create({'name': 'PPN 11 Uji', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'sale'})
        cls.service = cls.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'taxes_id': [(5,)]})
        cls.goods = cls.env['product.product'].create({'name': 'Barang Uji', 'type': 'consu', 'taxes_id': [(5,)]})

    def invoice(self, service=0, goods=0):
        lines = [(0, 0, {'product_id': product.id, 'name': product.name, 'quantity': 1, 'price_unit': amount, 'tax_ids': [(6, 0, self.tax.ids)]})
                 for product, amount in ((self.service, service), (self.goods, goods)) if amount]
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.customer.id, 'invoice_date': D, 'date': D, 'invoice_line_ids': lines})
        move.action_post()
        return move

    def line(self, amount):
        return self.env['account.bank.statement.line'].create({'journal_id': self.bank.id, 'date': D, 'payment_ref': 'transfer', 'amount': amount,
                                                               'partner_id': self.customer.id}).with_user(self.user)

    def apply(self, st, combo):
        return st.clickerp_reconcile([{'aml_id': item['id'], 'full': True} for item in combo['items']], combo['deduction'])

    def test_01_three_invoices_less_two_percent(self):
        moves = self.invoice(1_000_000) | self.invoice(2_000_000) | self.invoice(500_000)
        st = self.line(3_500_000 * 1.11 - 70_000)
        result = st.clickerp_combos()
        combo = result['combos'][0]
        self.assertEqual((combo['kind'], combo['gap'], len(combo['items']), combo['deduction']['label']), ('tax', 70_000, 3, 'PPh Pasal 23 2%'))
        self.apply(st, combo)
        self.assertTrue(st.is_reconciled)
        self.assertFalse(any(moves.mapped('amount_residual')))
        self.assertEqual(st.move_id.line_ids.filtered(lambda l: l.account_id == self.prepaid).debit, 70_000)
        withheld = self.env['clickerp.tax.withheld'].search([('move_id', '=', st.move_id.id)])
        self.assertEqual((withheld.state, withheld.amount, withheld.base, withheld.partner_id, withheld.invoice_ids), ('waiting', 70_000, 3_500_000, self.customer, moves))
        with self.assertRaises(UserError):
            withheld.unlink()
        withheld.with_user(self.user).write({'file': BinaryBytes(b'pdf'), 'name': 'BP-1'})
        self.assertEqual(withheld.state, 'received')

    def test_02_undo_cancels_the_record(self):
        move = self.invoice(1_000_000)
        st = self.line(1_110_000 - 20_000)
        self.apply(st, st.clickerp_combos()['combos'][0])
        withheld = self.env['clickerp.tax.withheld'].search([('move_id', '=', st.move_id.id)])
        st.clickerp_undo()
        self.assertEqual((withheld.state, move.amount_residual), ('cancel', 1_110_000))
        self.assertFalse(st.move_id.line_ids.filtered(lambda l: l.account_id == self.prepaid))

    def test_03_only_the_service_part(self):
        self.invoice(1_000_000, 4_000_000)
        combo = self.line(5_550_000 - 20_000).clickerp_combos()['combos'][0]
        self.assertEqual((combo['kind'], combo['gap']), ('tax', 20_000))
        self.assertEqual(self.line(5_550_000 - 60_000).clickerp_combos()['combos'][0]['deduction']['label'], 'PPh Pasal 22 1.5%')
        self.assertFalse(self.line(5_550_000 - 45_000).clickerp_combos()['combos'], 'potongan yang tidak cocok tidak dikarang')

    def test_04_server_recomputes(self):
        self.invoice(1_000_000)
        st = self.line(1_110_000 - 90_000)
        good = self.line(1_110_000 - 20_000).clickerp_combos()['combos'][0]
        with self.assertRaisesRegex(UserError, 'tidak lagi sama'):
            self.apply(st, good)
        self.assertFalse(self.env['clickerp.tax.withheld'].search([('partner_id', '=', self.customer.id)]))

    def test_05_partly_paid_invoice_is_not_guessed(self):
        self.invoice(1_000_000)
        part = self.line(500_000)
        part.clickerp_reconcile([{'aml_id': part.clickerp_suggest()[0]['id']}])
        self.assertFalse(self.line(610_000 - 20_000).clickerp_combos()['combos'])
