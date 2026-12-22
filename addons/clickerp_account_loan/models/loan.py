from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError


def compute_schedule(amount, annual_rate, months, start, method='annuity'):
    """Jadwal angsuran bulanan. Mengembalikan list dict(date, principal, interest, remaining).
    Angsuran pertama jatuh sebulan setelah `start`. Baris terakhir menyerap pembulatan sehingga sisa = 0."""
    if months <= 0:
        return []
    r = annual_rate / 100.0 / 12.0
    rows, balance = [], round(amount, 2)
    if method == 'annuity':
        pay = balance / months if not r else balance * r / (1 - (1 + r) ** -months)
    for i in range(1, months + 1):
        interest = round(balance * r, 2)
        if method == 'annuity':
            principal = round(pay - interest, 2)
        else:
            principal = round(amount / months, 2)
        if i == months:
            principal = balance
        balance = round(balance - principal, 2)
        rows.append({'date': start + relativedelta(months=i), 'principal': principal, 'interest': interest, 'remaining': balance})
    return rows


class AccountLoan(models.Model):
    _name = 'account.loan'
    _description = 'Pinjaman'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']
    _order = 'date desc, id desc'

    _zf_ui_tier = {'name': 'primary', 'amount': 'primary', 'interest_rate': 'primary', 'duration': 'primary', 'partner_id': 'primary',
                   'date': 'primary', 'method': 'secondary', 'journal_id': 'secondary', 'loan_account_id': 'secondary',
                   'interest_account_id': 'secondary', 'payment_account_id': 'secondary'}
    _zf_required_on_stage = {'confirm': ['loan_account_id', 'interest_account_id', 'payment_account_id']}
    _zf_derived = {'loan_account_id': 'pinjaman terakhir', 'interest_account_id': 'pinjaman terakhir', 'payment_account_id': 'pinjaman terakhir'}
    _zf_preset_fields = ['method', 'duration', 'journal_id', 'loan_account_id', 'interest_account_id', 'payment_account_id']

    def _zf_preset_scope(self):
        return {'partner_id': self.partner_id.id}

    name = fields.Char('Nama Pinjaman', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    state = fields.Selection([('draft', 'Draf'), ('running', 'Berjalan'), ('closed', 'Ditutup'), ('canceled', 'Dibatalkan')], 'Status',
                             default='draft', required=True, tracking=True, copy=False)
    date = fields.Date('Tanggal Mulai', required=True, default=fields.Date.context_today)
    amount = fields.Monetary('Jumlah Pinjaman', required=True, currency_field='currency_id')
    interest_rate = fields.Float('Bunga (% per tahun)', required=True, digits=(5, 2))
    duration = fields.Integer('Durasi (bulan)', required=True, default=12)
    method = fields.Selection([('annuity', 'Anuitas (angsuran tetap)'), ('fixed_principal', 'Pokok Tetap')], 'Metode', required=True, default='annuity')
    partner_id = fields.Many2one('res.partner', 'Pemberi Pinjaman')
    journal_id = fields.Many2one('account.journal', 'Jurnal', required=True, domain="[('type', '=', 'general'), ('company_id', '=', company_id)]",
                                 default=lambda s: s.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', s.env.company.id)], limit=1))
    loan_account_id = fields.Many2one('account.account', 'Akun Hutang Pinjaman', default=lambda s: s._last_used('loan_account_id'), domain="[('account_type', 'in', ('liability_non_current', 'liability_current'))]")
    interest_account_id = fields.Many2one('account.account', 'Akun Beban Bunga', default=lambda s: s._last_used('interest_account_id'), domain="[('account_type', 'in', ('expense', 'expense_other'))]")
    payment_account_id = fields.Many2one('account.account', 'Akun Pembayaran (Bank/Kas)', default=lambda s: s._last_used('payment_account_id'),
                                         domain="[('account_type', 'in', ('asset_cash', 'liability_credit_card'))]")
    line_ids = fields.One2many('account.loan.line', 'loan_id', 'Jadwal Angsuran', copy=False)
    total_interest = fields.Monetary('Total Bunga', compute='_compute_totals', currency_field='currency_id')
    total_payment = fields.Monetary('Total Pembayaran', compute='_compute_totals', currency_field='currency_id')
    outstanding = fields.Monetary('Sisa Pokok', compute='_compute_totals', currency_field='currency_id')
    move_count = fields.Integer(compute='_compute_move_count')

    @api.model
    def _last_used(self, field):
        """Akun dari pinjaman terakhir perusahaan ini yang sudah divalidasi."""
        return self.search([('company_id', '=', self.env.company.id), ('state', 'in', ('running', 'closed')), (field, '!=', False)],
                           order='id desc', limit=1)[field]

    @api.constrains('amount', 'duration', 'interest_rate')
    def _check_values(self):
        for l in self:
            if l.amount <= 0 or l.duration <= 0 or l.interest_rate < 0:
                raise ValidationError('Jumlah dan durasi harus positif, bunga tidak boleh negatif.')

    @api.depends('line_ids.interest', 'line_ids.principal', 'line_ids.move_id.state')
    def _compute_totals(self):
        for l in self:
            l.total_interest = sum(l.line_ids.mapped('interest'))
            l.total_payment = sum(l.line_ids.mapped('payment'))
            paid = sum(x.principal for x in l.line_ids if x.move_id.state == 'posted')
            l.outstanding = l.amount - paid if l.state != 'draft' else l.amount

    def _compute_move_count(self):
        for l in self:
            l.move_count = len(l.line_ids.move_id)

    # ------------------------------------------------------------------ tombol
    def action_compute(self):
        """Hitung: bangun ulang jadwal angsuran (hanya saat Draf)."""
        for l in self:
            if l.state != 'draft':
                raise UserError('Jadwal hanya bisa dihitung ulang pada status Draf.')
            rows = compute_schedule(l.amount, l.interest_rate, l.duration, l.date, l.method)
            l.line_ids = [Command.clear()] + [Command.create({**r, 'sequence': i}) for i, r in enumerate(rows, 1)]

    def action_confirm(self):
        """Validasi: buat entri pencairan (posted) dan entri angsuran (draf, otomatis diposting pada jatuh tempo oleh cron)."""
        for l in self:
            if l.state != 'draft':
                raise UserError('Hanya pinjaman Draf yang bisa divalidasi.')
            l.zf_check_stage('confirm')
            if not l.line_ids:
                l.action_compute()
            disb = self.env['account.move'].create({
                'move_type': 'entry', 'journal_id': l.journal_id.id, 'date': l.date, 'ref': f'Pencairan {l.name}', 'loan_id': l.id,
                'line_ids': [Command.create({'account_id': l.payment_account_id.id, 'debit': l.amount, 'credit': 0.0, 'name': f'Pencairan {l.name}', 'partner_id': l.partner_id.id}),
                             Command.create({'account_id': l.loan_account_id.id, 'debit': 0.0, 'credit': l.amount, 'name': f'Pencairan {l.name}', 'partner_id': l.partner_id.id})]})
            disb.action_post()
            for line in l.line_ids:
                line.move_id = l.env['account.move'].create({
                    'move_type': 'entry', 'journal_id': l.journal_id.id, 'date': line.date, 'ref': f'Angsuran {line.sequence}/{l.duration} {l.name}', 'loan_id': l.id,
                    'line_ids': [Command.create({'account_id': l.loan_account_id.id, 'debit': line.principal, 'credit': 0.0, 'name': f'Pokok {l.name}', 'partner_id': l.partner_id.id}),
                                 Command.create({'account_id': l.interest_account_id.id, 'debit': line.interest, 'credit': 0.0, 'name': f'Bunga {l.name}', 'partner_id': l.partner_id.id}),
                                 Command.create({'account_id': l.payment_account_id.id, 'debit': 0.0, 'credit': line.payment, 'name': f'Angsuran {l.name}', 'partner_id': l.partner_id.id})]})
            l.state = 'running'

    def action_close(self):
        """Tutup: pinjaman lunas / diselesaikan lebih awal. Angsuran draf yang tersisa dihapus; sisa pokok harus nol."""
        for l in self:
            if l.state != 'running':
                raise UserError('Hanya pinjaman Berjalan yang bisa ditutup.')
            pending = l.line_ids.filtered(lambda x: x.move_id.state == 'draft')
            if pending:
                raise UserError('Masih ada angsuran yang belum diposting. Posting atau hapus entri draf terlebih dahulu.')
            l.state = 'closed'

    def action_draft(self):
        for l in self:
            if l.state not in ('running', 'canceled'):
                continue
            moves = l.line_ids.move_id | self.env['account.move'].search([('loan_id', '=', l.id)])
            if any(m.state == 'posted' and m.ref and m.ref.startswith('Angsuran') for m in moves):
                raise UserError('Ada angsuran yang sudah diposting; pinjaman tidak bisa disetel ke Draf.')
            moves.filtered(lambda m: m.state == 'posted').button_draft()
            moves.unlink()
            l.state = 'draft'

    def action_cancel(self):
        self.filtered(lambda l: l.state == 'draft').write({'state': 'canceled'})

    def action_view_moves(self):
        return {'type': 'ir.actions.act_window', 'name': 'Entri Pinjaman', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('loan_id', 'in', self.ids)]}

    @api.model
    def _cron_post_installments(self):
        today = fields.Date.context_today(self)
        due = self.env['account.move'].search([('loan_id.state', '=', 'running'), ('state', '=', 'draft'), ('date', '<=', today)])
        for m in due:
            m.action_post()


class AccountLoanLine(models.Model):
    _name = 'account.loan.line'
    _description = 'Angsuran Pinjaman'
    _order = 'loan_id, sequence'

    loan_id = fields.Many2one('account.loan', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='loan_id.company_id', store=True)
    currency_id = fields.Many2one(related='loan_id.currency_id')
    sequence = fields.Integer('No.')
    date = fields.Date('Tanggal', required=True)
    principal = fields.Monetary('Pokok', currency_field='currency_id')
    interest = fields.Monetary('Bunga', currency_field='currency_id')
    payment = fields.Monetary('Angsuran', compute='_compute_payment', store=True, currency_field='currency_id')
    remaining = fields.Monetary('Sisa Pokok', currency_field='currency_id')
    move_id = fields.Many2one('account.move', 'Entri', readonly=True, copy=False, ondelete='set null')
    state = fields.Selection([('planned', 'Direncanakan'), ('draft', 'Draf'), ('posted', 'Diposting')], compute='_compute_state', store=True)
    loan_state = fields.Selection(related='loan_id.state', store=True)

    @api.depends('principal', 'interest')
    def _compute_payment(self):
        for x in self:
            x.payment = x.principal + x.interest

    @api.depends('move_id.state')
    def _compute_state(self):
        for x in self:
            x.state = 'planned' if not x.move_id else ('posted' if x.move_id.state == 'posted' else 'draft')


class AccountMove(models.Model):
    _inherit = 'account.move'

    loan_id = fields.Many2one('account.loan', 'Pinjaman', copy=False, index='btree_not_null', readonly=True)
