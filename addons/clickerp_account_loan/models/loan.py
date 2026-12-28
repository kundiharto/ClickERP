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
    _inherit = ['mail.thread', 'mail.activity.mixin', 'clickerp.smartfill.mixin']
    _order = 'date desc, id desc'

    _zf_ui_tier = {'name': 'primary', 'amount': 'primary', 'interest_rate': 'primary', 'duration': 'primary', 'partner_id': 'primary',
                   'date': 'primary', 'method': 'secondary', 'journal_id': 'secondary', 'loan_account_id': 'secondary',
                   'interest_account_id': 'secondary', 'payment_account_id': 'secondary', 'disbursement_before': 'advanced'}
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

    @api.depends('line_ids.interest', 'line_ids.principal', 'line_ids.move_id.state', 'line_ids.booked_before')
    def _compute_totals(self):
        for l in self:
            l.total_interest = sum(l.line_ids.mapped('interest'))
            l.total_payment = sum(l.line_ids.mapped('payment'))
            paid = sum(x.principal for x in l.line_ids if x.move_id.state == 'posted' or x.booked_before)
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
        """Validasi: catat pencairannya (lihat `disbursement.py`) dan buat entri angsuran draf; pada jatuh tempo diposting atau menunggu mutasi bank (lihat `installment.py`)."""
        for l in self:
            if l.state != 'draft':
                raise UserError('Hanya pinjaman Draf yang bisa divalidasi.')
            l.zf_check_stage('confirm')
            if not l.line_ids:
                l.action_compute()
            l._disburse_on_confirm()
            for line in l.line_ids:
                line.move_id = l._create_installment_entry(line)
            l.state = 'running'
            l._waiting_installments().waiting = True

    def action_close(self):
        """Tutup: pinjaman lunas / diselesaikan lebih awal. Angsuran draf yang tersisa dihapus; sisa pokok harus nol."""
        for l in self:
            if l.state != 'running':
                raise UserError('Hanya pinjaman Berjalan yang bisa ditutup.')
            pending = l.line_ids.filtered(lambda x: x.move_id.state == 'draft')
            if pending:
                raise UserError('Masih ada angsuran yang belum dibukukan. Cocokkan dengan mutasi banknya, catat tanpa mutasi, atau hapus entri drafnya terlebih dahulu.')
            l.state = 'closed'

    def action_draft(self):
        for l in self:
            if l.state not in ('running', 'canceled'):
                continue
            moves = l.line_ids.move_id | self.env['account.move'].search([('loan_id', '=', l.id)])
            if 'posted' in l.line_ids.mapped('state') or any(m.state == 'posted' and m.ref and m.ref.startswith('Angsuran') for m in moves):
                raise UserError('Ada angsuran yang sudah diposting; pinjaman tidak bisa disetel ke Draf.')
            mutations = moves.statement_line_id   # mutasi bank bukan milik pinjaman: dilepas, tidak dihapus
            mutations.action_undo_reconciliation()
            mutations.move_id.loan_id = False
            moves -= mutations.move_id
            moves.filtered(lambda m: m.state == 'posted').button_draft()
            kept = moves.filtered(lambda m: m.posted_before and m.company_id.restrictive_audit_trail)     # jejak auditnya menyala: dibatalkan, tidak dihapus
            kept.button_cancel()
            l.line_ids.filtered(lambda line: line.move_id in kept).move_id = False
            kept.loan_id = False
            (moves - kept).unlink()
            l.line_ids.write({'waiting': False, 'booked_before': False, 'reminded': False})
            l._installments_settled()
            l.state = 'draft'

    def action_cancel(self):
        self.filtered(lambda l: l.state == 'draft').write({'state': 'canceled'})

    def action_view_moves(self):
        return {'type': 'ir.actions.act_window', 'name': 'Entri Pinjaman', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('loan_id', 'in', self.ids)]}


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
    waiting = fields.Boolean('Menunggu Mutasi', readonly=True, copy=False)
    booked_before = fields.Boolean('Sudah Ada di Pembukuan', readonly=True, copy=False)
    reminded = fields.Boolean(readonly=True, copy=False)
    state = fields.Selection([('planned', 'Direncanakan'), ('draft', 'Draf'), ('waiting', 'Menunggu mutasi bank'), ('posted', 'Diposting'), ('before', 'Sudah dibukukan')],
                             compute='_compute_state', store=True)
    loan_state = fields.Selection(related='loan_id.state', store=True)

    @api.depends('principal', 'interest')
    def _compute_payment(self):
        for x in self:
            x.payment = x.principal + x.interest

    @api.depends('move_id.state', 'waiting', 'booked_before')
    def _compute_state(self):
        for x in self:
            if x.move_id.state == 'posted':
                x.state = 'posted'
            elif x.move_id:
                x.state = 'waiting' if x.waiting else 'draft'
            else:
                x.state = 'before' if x.booked_before else 'planned'


class AccountMove(models.Model):
    _inherit = 'account.move'

    loan_id = fields.Many2one('account.loan', 'Pinjaman', copy=False, index='btree_not_null', readonly=True)
