from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_account_reports')
class TestPrint(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.env['res.lang']._activate_lang('id_ID')
        cls.env.user.lang = 'id_ID'
        cls.journal = cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', company.id)], limit=1)
        cls.a, cls.b = cls.env['account.account'].search([('account_type', 'in', ('expense', 'income')), ('company_ids', 'in', company.id)], limit=2)
        cls.partner = cls.env['res.partner'].create({'name': 'Dinas Uji', 'lang': 'id_ID'})

    def html(self, report, record):
        return str(self.env['ir.actions.report'].with_context(lang='id_ID')._render_qweb_html(report, record.ids)[0], 'utf-8')

    def entry(self, amount=1250000):
        return self.env['account.move'].create({'move_type': 'entry', 'journal_id': self.journal.id, 'date': '2026-12-01', 'ref': 'Koreksi sewa', 'line_ids': [
            Command.create({'name': 'Beban sewa', 'account_id': self.a.id, 'debit': amount}), Command.create({'name': 'Kas', 'account_id': self.b.id, 'credit': amount})]})

    def test_01_journal_voucher(self):
        move = self.entry()
        text = self.html('clickerp_account_reports.report_journal_voucher', move)
        self.assertIn('DRAF, BELUM DIBUKUKAN', text)
        move.action_post()
        text = self.html('clickerp_account_reports.report_journal_voucher', move)
        for part in (move.name, 'Koreksi sewa', self.a.code, self.b.code, 'Beban sewa', 'Dibuat', 'Diperiksa', 'Disetujui'):
            self.assertIn(part, text)
        self.assertNotIn('BELUM DIBUKUKAN', text)
        if self.env.company.currency_id.name == 'IDR':
            self.assertIn('satu juta dua ratus lima puluh ribu rupiah', text.lower())

    def test_02_several_and_from_the_menu(self):
        moves = self.entry() | self.entry(5000)
        text = self.html('clickerp_account_reports.report_journal_voucher', moves)
        self.assertEqual(text.count('Bukti Jurnal'), 2)
        action = self.env.ref('clickerp_account_reports.action_report_journal_voucher')
        self.assertEqual((action.binding_model_id.model, action.binding_type), ('account.move', 'report'))

    def test_03_receipt_in_words(self):
        bank = self.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        payment = self.env['account.payment'].create({'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': self.partner.id, 'amount': 2500000, 'journal_id': bank.id})
        payment.action_post()
        for on in (True, False):
            self.env.company.display_invoice_amount_total_words = on
            text = self.html('account.report_payment_receipt', payment)
            self.assertEqual('Terbilang' in text, on)
            self.assertIn('border-top: 1px solid #999', text)
