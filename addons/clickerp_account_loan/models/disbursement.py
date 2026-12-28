"""Pencairan pinjaman: uang yang masuk dibukukan tepat sekali ke akun utangnya.

Bila rekening penerimanya memakai mutasi bank, mutasi itulah pembukuannya. Entri pencairan dari Validasi akan membuat uang yang sama tercatat dua kali, jadi
Validasi menunggu dan pinjamannya bertanda "Pencairan belum dicatat". Kas dan rekening tanpa mutasi tetap langsung dibukukan saat Validasi.

Yang dianggap pencairan hanya kredit di akun utangnya yang bukan entri angsuran dan tidak dibalik: yang tertaut ke pinjamannya, atau yang jumlahnya pas."""
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

EARLY_DAYS = 60   # bank kadang mencairkan sebelum tanggal mulai angsuran; lebih awal dari ini dianggap milik pinjaman lain


class AccountLoan(models.Model):
    _inherit = 'account.loan'

    disbursement_before = fields.Boolean('Pencairan Sudah Dicatat', copy=False, tracking=True,
                                         help='Centang untuk pinjaman lama yang uang masuknya sudah ada di saldo awal atau dibukukan sebelum aplikasi ini dipakai. '
                                              'Validasi tidak membukukan pencairannya lagi.')
    disbursement_pending = fields.Boolean(compute='_compute_disbursement', search='_search_disbursement_pending')
    disbursement_note = fields.Char('Pencairan', compute='_compute_disbursement')
    disbursement_mutation_ids = fields.Many2many('account.bank.statement.line', string='Mutasi yang Cocok', compute='_compute_disbursement')

    @api.depends('state', 'amount', 'loan_account_id', 'disbursement_before', 'line_ids.move_id.state')
    def _compute_disbursement(self):
        self.disbursement_pending = self.disbursement_note = self.disbursement_mutation_ids = False
        for loan in self.filtered(lambda l: l.state == 'running' and not l.disbursement_before):
            saved = loan._origin      # di formulir yang sedang diubah, uangnya tetap dicari untuk pinjaman yang tersimpan
            left = saved._disbursement_left() if saved else 0.0
            if not left:
                continue
            loan.disbursement_pending = True
            loan.disbursement_note = self.env._('Pencairan belum dicatat') if left == loan.amount else self.env._(
                'Pencairan baru dicatat %(done)s dari %(all)s', done=formatLang(self.env, loan.amount - left, currency_obj=loan.currency_id),
                all=formatLang(self.env, loan.amount, currency_obj=loan.currency_id))
            loan.disbursement_mutation_ids = saved._disbursement_mutations(left)

    def _search_disbursement_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        pending = self.search([('state', '=', 'running'), ('disbursement_before', '=', False)]).filtered('disbursement_pending')
        return [('id', 'in' if True in value else 'not in', pending.ids)]

    # ------------------------------------------------------------------ mengenali uangnya
    def _disbursement_credits(self, linked):
        """Kredit di akun utang yang bisa berarti uang masuk. Angsuran yang dibalik juga mengkredit akun ini, jadi pembalikan tidak dihitung."""
        self.ensure_one()
        domain = [('account_id', '=', self.loan_account_id.id), ('parent_state', '=', 'posted'), ('balance', '<', 0), ('company_id', '=', self.company_id.id),
                  ('move_id.reversed_entry_id', '=', False)]
        if linked:
            domain += [('move_id.loan_id', '=', self.id), ('move_id', 'not in', self.line_ids.move_id.ids)]
        else:
            domain += [('move_id.loan_id', '=', False), ('date', '>=', self.date - timedelta(days=EARLY_DAYS))]
        return self.env['account.move.line'].search(domain, order='date, id').filtered(
            lambda l: 'posted' not in l.move_id.reversal_move_ids.mapped('state'))

    def _disbursement_left(self):
        """Pencairan yang belum dibukukan. Uang yang pas untuk beberapa pinjaman hanya diberikan ke satu, menurut tanggalnya."""
        self.ensure_one()
        if not self.loan_account_id:
            return self.amount
        used = self.env['account.move.line']
        peers = self.search([('loan_account_id', '=', self.loan_account_id.id), ('company_id', '=', self.company_id.id),
                             ('state', 'in', ('running', 'closed')), ('disbursement_before', '=', False)], order='date, id')
        for loan in peers | self:
            left = loan.currency_id.round(loan.amount + sum(loan._disbursement_credits(True).mapped('balance')))
            if loan.currency_id.compare_amounts(left, 0) > 0:
                free = loan._disbursement_credits(False) - used
                match = free.filtered(lambda l: not loan.currency_id.compare_amounts(-l.balance, left))[:1]
                if not match and not loan.currency_id.compare_amounts(-sum(free.mapped('balance')), left):
                    match = free   # cair bertahap, dan jumlah seluruhnya pas
                if match:
                    used |= match
                    left = 0.0
            if loan == self:
                return max(left, 0.0)

    def _disbursement_mutations(self, amount):
        currency = self.currency_id
        lines = self.env['account.bank.statement.line'].search([
            ('company_id', '=', self.company_id.id), ('is_reconciled', '=', False), ('foreign_currency_id', '=', False),
            ('amount', '>=', amount - currency.rounding), ('amount', '<=', amount + currency.rounding),
            ('date', '>=', self.date - timedelta(days=EARLY_DAYS)), ('move_id.loan_id', 'in', (False, self.id))], order='date, id', limit=20)
        lines = lines.filtered(lambda l: (l.journal_id.currency_id or currency) == currency and not currency.compare_amounts(l.amount, amount))
        return lines.sorted(lambda l: l.journal_id.default_account_id != self.payment_account_id)[:5]

    def _disbursement_waits_for_bank(self):
        """Rekeningnya memakai mutasi bank, jadi uangnya (pencairan maupun angsuran) akan datang lewat mutasi."""
        self.ensure_one()
        journals = self.env['account.journal'].search([('type', 'in', ('bank', 'credit')), ('default_account_id', '=', self.payment_account_id.id), ('company_id', '=', self.company_id.id)])
        return bool(journals and self.env['account.bank.statement.line'].search_count([('journal_id', 'in', journals.ids)], limit=1))

    # ------------------------------------------------------------------ membukukan
    def _book_disbursement(self, amount):
        self.ensure_one()
        label = f'Pencairan {self.name}'
        move = self.env['account.move'].create({
            'move_type': 'entry', 'journal_id': self.journal_id.id, 'date': self.date, 'ref': label, 'loan_id': self.id,
            'line_ids': [Command.create({'account_id': self.payment_account_id.id, 'debit': amount, 'credit': 0.0, 'name': label, 'partner_id': self.partner_id.id}),
                         Command.create({'account_id': self.loan_account_id.id, 'debit': 0.0, 'credit': amount, 'name': label, 'partner_id': self.partner_id.id})]})
        move.action_post()
        self._disbursement_refresh()
        return move

    def _disburse_on_confirm(self):
        self.ensure_one()
        if self.disbursement_before:
            return
        left = self._disbursement_left()
        if not left:
            self.message_post(body=self.env._('Uang masuknya sudah dibukukan ke akun utang, jadi pencairannya tidak dibukukan lagi.'))
        elif self._disbursement_waits_for_bank():
            self.message_post(body=self.env._('Pencairan menunggu mutasi bank, supaya uangnya tidak tercatat dua kali.'))
        else:
            self._book_disbursement(left)

    def _disbursement_refresh(self):
        self.invalidate_recordset(['disbursement_pending', 'disbursement_note', 'disbursement_mutation_ids'])

    def _check_disbursement_open(self):
        self.ensure_one()
        self._disbursement_refresh()
        if not self.disbursement_pending:
            raise UserError(self.env._('Pencairan “%s” sudah dicatat, atau pinjamannya tidak sedang berjalan. Muat ulang halamannya.', self.name))

    def action_book_disbursement(self):
        """Uangnya tidak akan datang lewat mutasi bank: bukukan ke akun bank/kas pinjamannya."""
        for loan in self:
            loan._check_disbursement_open()
            loan._book_disbursement(loan._disbursement_left())
        return True

    def action_disbursement_before(self):
        for loan in self:
            loan._check_disbursement_open()
            loan.disbursement_before = True
        return True

    def action_open_bank_matching(self):
        return self.env['ir.actions.actions']._for_xml_id('clickerp_bank_reconcile.action_clickerp_bank_matching')


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    def action_book_loan_disbursement(self):
        """Tombol di pinjaman: bukukan mutasi ini ke akun utang pinjaman yang sedang dibuka."""
        self.ensure_one()
        loan = self.env['account.loan'].browse(self.env.context.get('loan_id')).exists()
        if not loan:
            raise UserError(self.env._('Buka pinjamannya, lalu klik “Cocokkan” di sana.'))
        loan.check_access('write')
        loan._check_disbursement_open()
        if self not in loan._disbursement_mutations(loan._disbursement_left()):
            raise UserError(self.env._('Mutasi ini sudah dicocokkan atau jumlahnya tidak lagi sama dengan pencairannya. Muat ulang halamannya.'))
        if loan.partner_id and not self.partner_id:
            self.partner_id = loan.partner_id
        self.clickerp_set_account(loan.loan_account_id.id, f'Pencairan {loan.name}')
        self.move_id.loan_id = loan
        loan._disbursement_refresh()
        loan.message_post(body=self.env._('Pencairan dibukukan dari mutasi %(ref)s.', ref=self.move_id._get_html_link(title=self.payment_ref or self.move_id.name)))
        return True
