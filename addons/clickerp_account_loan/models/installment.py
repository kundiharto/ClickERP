"""Angsuran pinjaman: uang yang keluar dibukukan tepat sekali.

Bila rekening pembayarnya memakai mutasi bank, mutasi itulah pembukuannya. Entri angsuran yang diposting sendiri pada jatuh tempo akan membuat uang yang sama
tercatat dua kali, jadi angsurannya menunggu: mutasi yang dicocokkan dibukukan ke pokok DAN bunganya, menjadi entri angsuran itu, dan entri drafnya dibuang.
Pencocokan yang dibatalkan mengembalikan angsurannya ke keadaan menunggu. Kas dan rekening tanpa mutasi tetap diposting sendiri pada jatuh tempo.

Pembukuan langsung dari Rekonsiliasi dikenali hanya bila pokoknya (atau seluruh angsurannya) persis sama dan tepat satu pinjaman yang cocok."""
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import format_date, formatLang

EARLY_DAYS = 5         # bank mendebit lebih awal bila jatuh temponya hari libur
USAGE = 'loan_installment'


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_loan_wait_days = fields.Integer('Ingatkan Angsuran Menunggu (hari)', default=3)
    _clickerp_loan_wait_days_positive = models.Constraint('CHECK(clickerp_loan_wait_days >= 0)', 'Jumlah hari pengingat angsuran tidak boleh negatif. Isi 0 untuk mematikannya.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_loan_wait_days = fields.Integer(related='company_id.clickerp_loan_wait_days', readonly=False)


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    technical_usage = fields.Selection(selection_add=[(USAGE, 'Angsuran Menunggu Mutasi')], ondelete={USAGE: 'set default'})


class AccountLoanLine(models.Model):
    _inherit = 'account.loan.line'

    def _open(self):
        """Angsuran yang entrinya masih draf. Mutasi bank yang sedang disetel ke draf bukan entri angsuran."""
        return self.filtered(lambda l: l.move_id.state == 'draft' and not l.move_id.statement_line_id and l.loan_id.state == 'running')

    def _drop_entry(self):
        """Entri drafnya tidak boleh bisa diposting lagi. Yang pernah diposting dibatalkan saja, supaya nomornya tidak hilang."""
        entries = self.move_id.filtered(lambda m: m.state == 'draft' and not m.statement_line_id)
        self.move_id = False
        entries.filtered('posted_before').button_cancel()
        entries.filtered(lambda m: not m.posted_before).unlink()

    def _release(self):
        """Pencocokannya dibatalkan: angsurannya kembali punya entri draf dan menunggu lagi."""
        today = fields.Date.context_today(self)
        for line in self:
            loan = line.loan_id
            line.move_id.loan_id = False
            line.write({'move_id': loan._create_installment_entry(line).id, 'waiting': line.date <= today and loan._disbursement_waits_for_bank()})
            if loan.state == 'closed':
                loan.state = 'running'
            loan.message_post(body=self.env._('Pencocokan mutasi untuk angsuran %s dibatalkan. Angsurannya menunggu mutasi bank lagi.', line.sequence))

    def _check_open(self):
        self.ensure_one()
        if not self._open():
            raise UserError(self.env._('Angsuran %(no)s “%(loan)s” sudah dibukukan, atau pinjamannya tidak sedang berjalan. Muat ulang halamannya.', no=self.sequence, loan=self.loan_id.name))

    def action_book_without_mutation(self):
        """Uangnya tidak akan datang lewat mutasi bank: posting entri angsurannya."""
        for line in self:
            line._check_open()
            line.move_id.with_context(clickerp_loan_entry=True).action_post()
            line.waiting = False
        self.loan_id._installments_settled()
        return True

    def action_mark_booked(self):
        """Uangnya sudah ada di pembukuan dengan jumlah lain, mis. karena bunganya mengambang: tutup tanpa entri baru."""
        for line in self:
            line._check_open()
            line._drop_entry()
            line.write({'booked_before': True, 'waiting': False})
            line.loan_id.message_post(body=self.env._('Angsuran %s ditandai sudah dibukukan. Tidak ada entri baru yang dibuat.', line.sequence))
        self.loan_id._installments_settled()
        return True


class AccountLoan(models.Model):
    _inherit = 'account.loan'

    installment_pending = fields.Boolean(compute='_compute_installment', search='_search_installment_pending')
    installment_note = fields.Char('Angsuran Menunggu', compute='_compute_installment')
    installment_mutation_ids = fields.Many2many('account.bank.statement.line', string='Mutasi Angsuran yang Cocok', compute='_compute_installment')

    @api.depends('state', 'line_ids.state', 'payment_account_id', 'loan_account_id')
    def _compute_installment(self):
        self.installment_pending = self.installment_note = self.installment_mutation_ids = False
        for loan in self.filtered(lambda l: l.state == 'running'):
            saved = loan._origin
            lines = saved._waiting_installments()
            mutations = saved._installment_mutations()
            if not lines and not mutations:
                continue
            loan.installment_pending = True
            loan.installment_mutation_ids = mutations
            first = lines[:1] or saved._installment_for(mutations[0])
            loan.installment_note = self.env._(
                'Angsuran %(no)s (jatuh tempo %(date)s, %(amount)s) menunggu mutasi bank', no=first.sequence, date=format_date(self.env, first.date),
                amount=formatLang(self.env, first.payment, currency_obj=loan.currency_id)) if len(lines) < 2 else self.env._(
                '%(count)s angsuran menunggu mutasi bank, seluruhnya %(amount)s', count=len(lines), amount=formatLang(self.env, sum(lines.mapped('payment')), currency_obj=loan.currency_id))

    def _search_installment_pending(self, operator, value):
        if operator != 'in':
            return NotImplemented
        pending = self.search([('state', '=', 'running')]).filtered('installment_pending')
        return [('id', 'in' if True in value else 'not in', pending.ids)]

    # ------------------------------------------------------------------ mengenali uangnya
    def _waiting_installments(self):
        """Yang sudah jatuh tempo dan uangnya akan datang lewat mutasi."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        lines = self.line_ids._open().filtered(lambda l: l.date <= today)
        return lines if lines and self._disbursement_waits_for_bank() else lines.browse()

    @api.model
    def _mutation_debt(self, mutation, account):
        """Yang dibukukan mutasi ini ke akun utangnya: (jumlah ke utang, seluruhnya ke utang?)."""
        _liquidity, suspense, other = mutation._seek_for_lines()
        debt = other.filtered(lambda l: l.account_id == account)
        return sum(debt.mapped('balance')), bool(debt) and debt == other and not suspense

    def _installment_for(self, mutation, strict=False):
        """Angsuran yang dibayar mutasi ini, atau kosong. Jumlahnya bisa sama tiap bulan, jadi yang dipilih jatuh tempo terakhir sebelum uangnya keluar.
        `strict`: jangan mundur ke bulan lain bila angsuran bulan itu sudah dibukukan dengan cara lain."""
        self.ensure_one()
        same = lambda a, b: not self.currency_id.compare_amounts(a, b)
        lines = self.line_ids.filtered(lambda l: l.date <= mutation.date + timedelta(days=EARLY_DAYS) and not l.move_id.statement_line_id)
        if not strict:
            lines = lines._open()
        booked, whole = self._mutation_debt(mutation, self.loan_account_id)
        if booked:
            found = lines.filtered(lambda l: same(l.principal, booked)) or (lines.filtered(lambda l: same(l.payment, booked)) if whole else lines.browse())
        else:
            found = lines.filtered(lambda l: same(l.payment, -mutation.amount))
        return found.sorted('date')[-1:]._open()

    def _installment_mutations(self):
        """Mutasi keluar yang jumlahnya pas dengan satu angsuran: yang belum dicocokkan, atau yang sudah dibukukan orang ke akun utangnya."""
        self.ensure_one()
        Mutation, today = self.env['account.bank.statement.line'], fields.Date.context_today(self)
        lines = self.line_ids._open().filtered(lambda l: l.date <= today + timedelta(days=EARLY_DAYS))
        if not lines:
            return Mutation
        amounts, unit = lines.mapped('payment'), self.currency_id.rounding
        base = [('company_id', '=', self.company_id.id), ('foreign_currency_id', '=', False), ('amount', '<', 0), ('move_id.loan_id', '=', False),
                ('move_id.state', '=', 'posted'), ('date', '>=', min(lines.mapped('date')) - timedelta(days=EARLY_DAYS))]
        found = Mutation.search(Domain(base) & Domain([('is_reconciled', '=', False), ('amount', '>=', -max(amounts) - unit), ('amount', '<=', -min(amounts) + unit)]), order='date, id', limit=200)
        found = found.filtered(lambda m: not m._seek_for_lines()[2])   # sebagian sudah dibukukan ke yang lain
        found |= Mutation.search(Domain(base) & Domain('move_id.line_ids', 'any', [('account_id', '=', self.loan_account_id.id), ('balance', '>', 0)]), order='date, id', limit=200)
        found = found.filtered(lambda m: (m.journal_id.currency_id or self.currency_id) == self.currency_id and self._installment_for(m))
        return found.sorted(lambda m: (m.journal_id.default_account_id != self.payment_account_id, m.date, m.id))[:5]

    @api.model
    def _recognise_installments(self, mutations):
        """Mutasi yang dibukukan orang dari Rekonsiliasi ke akun utang pinjaman. Bila lebih dari satu pinjaman cocok, orang yang memilih di pinjamannya."""
        for mutation in mutations:
            if mutation.amount >= 0 or not mutation.is_reconciled or mutation.move_id.loan_id or mutation._clickerp_currency() != mutation.company_id.currency_id:
                continue
            accounts = mutation._seek_for_lines()[2].filtered(lambda l: l.balance > 0).account_id
            loans = self.search([('state', '=', 'running'), ('loan_account_id', 'in', accounts.ids), ('company_id', '=', mutation.company_id.id)])
            hits = loans.filtered(lambda l: l._installment_for(mutation, strict=True))
            if len(hits) > 1 and mutation.partner_id:
                hits = hits.filtered(lambda l: l.partner_id.commercial_partner_id == mutation.partner_id.commercial_partner_id)
            if len(hits) == 1:
                hits._book_installment(mutation, hits._installment_for(mutation, strict=True))

    # ------------------------------------------------------------------ membukukan
    def _create_installment_entry(self, line):
        self.ensure_one()
        partner = self.partner_id.id
        return self.env['account.move'].create({
            'move_type': 'entry', 'journal_id': self.journal_id.id, 'date': line.date, 'ref': f'Angsuran {line.sequence}/{self.duration} {self.name}', 'loan_id': self.id,
            'line_ids': [Command.create({'account_id': self.loan_account_id.id, 'debit': line.principal, 'credit': 0.0, 'name': f'Pokok {self.name}', 'partner_id': partner}),
                         Command.create({'account_id': self.interest_account_id.id, 'debit': line.interest, 'credit': 0.0, 'name': f'Bunga {self.name}', 'partner_id': partner}),
                         Command.create({'account_id': self.payment_account_id.id, 'debit': 0.0, 'credit': line.payment, 'name': f'Angsuran {self.name}', 'partner_id': partner})]})

    def _book_installment(self, mutation, line):
        """Mutasi ini menjadi entri angsurannya: pokok ke akun utang, bunga ke akun beban, dalam satu jurnal."""
        self.ensure_one()
        booked, _whole = self._mutation_debt(mutation, self.loan_account_id)
        if self.currency_id.compare_amounts(booked, line.principal):
            if mutation.is_reconciled:
                mutation.action_undo_reconciliation()
            if self.partner_id and not mutation.partner_id:
                mutation.partner_id = self.partner_id
            liquidity, suspense, _other = mutation._seek_for_lines()
            rows = [mutation._clickerp_vals(f'{label} angsuran {line.sequence}/{self.duration} {self.name}', account, liquidity.partner_id, self.currency_id, amount, amount)
                    for label, account, amount in (('Pokok', self.loan_account_id, line.principal), ('Bunga', self.interest_account_id, line.interest)) if amount]
            mutation.with_context(force_delete=True, skip_readonly_check=True).write(
                {'line_ids': [Command.delete(old.id) for old in suspense] + [Command.create(vals) for vals in rows]})
        line._drop_entry()
        line.write({'move_id': mutation.move_id.id, 'waiting': False})
        mutation.move_id.loan_id = self
        self._installments_settled()
        self.message_post(body=self.env._('Angsuran %(no)s dibukukan dari mutasi %(ref)s.', no=line.sequence, ref=mutation.move_id._get_html_link(title=mutation.payment_ref or mutation.move_id.name)))

    def _installments_settled(self):
        """Tidak ada lagi yang menunggu: tugas pengingatnya selesai."""
        self.invalidate_recordset(['installment_pending', 'installment_note', 'installment_mutation_ids'])
        for loan in self.sudo():
            if not loan.line_ids.filtered(lambda l: l.state == 'waiting' and l.reminded):
                loan.activity_ids.filtered(lambda a: a.technical_usage == USAGE).unlink()

    def action_book_installments(self):
        """Catat Tanpa Mutasi untuk semua yang menunggu, kecuali yang mutasinya sudah ada."""
        for loan in self:
            matched = self.env['account.loan.line'].union(*(loan._installment_for(m) for m in loan._installment_mutations()))
            lines = loan._waiting_installments() - matched
            if not lines:
                raise UserError(self.env._('Mutasi untuk angsuran yang menunggu sudah ada. Klik “Cocokkan” pada mutasinya, supaya uangnya tidak tercatat dua kali.') if matched
                                else self.env._('Tidak ada angsuran yang menunggu. Muat ulang halamannya.'))
            lines.action_book_without_mutation()
        return True

    # ------------------------------------------------------------------ harian
    @api.model
    def _cron_post_installments(self):
        today = fields.Date.context_today(self)
        loans = self.search([('state', '=', 'running')])
        loans._installments_check()
        for loan in loans:
            for mutation in loan._installment_mutations().filtered('is_reconciled'):
                try:
                    with self.env.cr.savepoint():
                        self._recognise_installments(mutation)
                except UserError:       # mis. periodenya sudah dikunci: tetap ditawarkan di pinjamannya, jadwal harian yang lain tetap berjalan
                    self.env.invalidate_all()
            due = loan.line_ids._open().filtered(lambda l: l.date <= today)
            if not due:
                continue
            if loan._disbursement_waits_for_bank():
                due.waiting = True
                loan._remind_installments(today)
            else:
                due.waiting = False
                for line in due:
                    line.move_id.action_post()

    def _installments_check(self):
        """Mutasi yang baris utangnya sudah diubah orang bukan lagi pembayaran angsuran itu."""
        for loan in self:
            loan.line_ids.filtered(lambda l: l.move_id.statement_line_id and loan.currency_id.compare_amounts(
                loan._mutation_debt(l.move_id.statement_line_id, loan.loan_account_id)[0], l.principal))._release()

    def _remind_installments(self, today):
        """Satu tugas per pinjaman, dan satu angsuran hanya diingatkan sekali."""
        self.ensure_one()
        days = self.company_id.clickerp_loan_wait_days
        late = self.line_ids.filtered(lambda l: l.state == 'waiting' and not l.reminded and l.date <= today - timedelta(days=days)) if days else self.line_ids.browse()
        if not late:
            return
        late.reminded = True
        user = self._installment_accountant()
        if user and not self.activity_ids.filtered(lambda a: a.technical_usage == USAGE):
            self.activity_schedule('mail.mail_activity_data_todo', user_id=user.id, technical_usage=USAGE, date_deadline=today,
                                   summary=self.env._('Cocokkan angsuran %s dengan mutasi banknya', self.name),
                                   note=self.env._('Sudah jatuh tempo lebih dari %s hari dan mutasinya belum dicocokkan. Impor mutasi banknya, lalu klik “Cocokkan” di pinjaman ini.', days))

    def _installment_accountant(self):
        """Pembuat pinjamannya bila ia masih memegang pembukuan; selain itu akuntan pertama di perusahaannya."""
        able = lambda u: u.active and not u.share and self.company_id in u.company_ids and u.has_group('account.group_account_user')
        if able(self.create_uid) and self.create_uid != self.env.ref('base.user_root'):
            return self.create_uid
        return self.env['res.users'].search([('all_group_ids', 'in', self.env.ref('account.group_account_user').id), ('company_ids', 'in', self.company_id.id), ('share', '=', False)], order='id', limit=1)


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    def action_book_loan_installment(self):
        """Tombol di pinjaman: mutasi ini membayar angsurannya."""
        self.ensure_one()
        loan = self.env['account.loan'].browse(self.env.context.get('loan_id')).exists()
        if not loan:
            raise UserError(self.env._('Buka pinjamannya, lalu klik “Cocokkan” di sana.'))
        loan.check_access('write')
        if self not in loan._installment_mutations():
            raise UserError(self.env._('Mutasi ini sudah dicocokkan atau jumlahnya tidak lagi sama dengan angsurannya. Muat ulang halamannya.'))
        loan._book_installment(self, loan._installment_for(self))
        return True

    def clickerp_reconcile(self, matches=None, writeoff=None, model_id=None):
        result = super().clickerp_reconcile(matches=matches, writeoff=writeoff, model_id=model_id)
        # Akibat dari pembukuan yang baru saja boleh dilakukan pengguna ini; jadwal pinjamannya tidak perlu bisa ia ubah sendiri.
        loans = self.env['account.loan'].sudo()
        loans._recognise_installments(self.sudo())
        return self.clickerp_line_info() if self.sudo().move_id.loan_id else result

    def _loan_installments(self):
        return self.env['account.loan.line'].sudo().search([('move_id', 'in', self.move_id.ids)]) if self.move_id else self.env['account.loan.line']

    def write(self, vals):
        """Membatalkan rekonsiliasi, atau mengganti jumlah dan mitranya, melepas mutasi ini dari angsurannya."""
        result = super().write(vals)
        if vals.keys() & {'line_ids', 'amount', 'partner_id', 'payment_ref', 'amount_currency', 'foreign_currency_id'}:
            self._loan_installments().loan_id._installments_check()
        return result

    def unlink(self):
        self._loan_installments()._release()
        return super().unlink()


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _post(self, soft=True):
        """Entri angsuran yang uangnya akan datang lewat mutasi bank tidak ikut terposting, mis. saat entri draf diposting massal di akhir bulan."""
        if not self.env.context.get('clickerp_loan_entry'):
            for entry in self.filtered(lambda m: m.loan_id.state == 'running' and not m.statement_line_id):
                line = entry.loan_id.line_ids.filtered(lambda l: l.move_id == entry)
                if line and entry.loan_id._disbursement_waits_for_bank():
                    raise UserError(self.env._('Angsuran %(no)s “%(loan)s” dibayar dari rekening yang memakai mutasi bank, jadi entrinya tidak diposting sendiri supaya uangnya tidak tercatat dua kali. '
                                               'Buka pinjamannya: klik “Cocokkan” pada mutasinya, atau “Catat Tanpa Mutasi”.', no=line.sequence, loan=entry.loan_id.name))
        return super()._post(soft=soft)
