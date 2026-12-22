import ast
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError


class ClickerpClosing(models.Model):
    _name = 'clickerp.closing'
    _description = 'Penutupan Tahunan'
    _inherit = ['mail.thread']
    _order = 'date_to desc'

    name = fields.Char('Nama', compute='_compute_name', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date('Awal Tahun Buku', required=True, default=lambda s: s._last_fiscal_year()['date_from'])
    date_to = fields.Date('Akhir Tahun Buku', required=True, default=lambda s: s._last_fiscal_year()['date_to'])
    state = fields.Selection([('draft', 'Draf'), ('reviewed', 'Ditinjau'), ('validated', 'Divalidasi'), ('submitted', 'Diajukan')], 'Status',
                             default='draft', required=True, tracking=True, copy=False)
    check_ids = fields.One2many('clickerp.closing.check', 'closing_id', 'Pemeriksaan', readonly=True)
    closing_move_id = fields.Many2one('account.move', 'Entri Penutup', readonly=True, copy=False)
    journal_id = fields.Many2one('account.journal', 'Jurnal', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]")
    receivable_total = fields.Monetary('Total Piutang', compute='_compute_totals', currency_field='currency_id')
    payable_total = fields.Monetary('Total Hutang', compute='_compute_totals', currency_field='currency_id')
    profit = fields.Monetary('Laba/Rugi Tahun Berjalan', compute='_compute_totals', currency_field='currency_id')
    has_errors = fields.Boolean(compute='_compute_has_errors')

    @api.model
    def _last_fiscal_year(self):
        """Tahun buku terakhir yang sudah berakhir: itulah yang ditutup."""
        company = self.env.company
        return company.compute_fiscalyear_dates(company.compute_fiscalyear_dates(fields.Date.context_today(self))['date_from'] - timedelta(days=1))

    @api.depends('date_to')
    def _compute_name(self):
        for c in self:
            c.name = f'Penutupan Tahunan {c.date_to.year}' if c.date_to else 'Penutupan Tahunan'

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for c in self:
            if c.date_to < c.date_from:
                raise ValidationError('Akhir tahun buku tidak boleh sebelum awal tahun buku.')

    _period_unique = models.Constraint('unique(company_id, date_from, date_to)', 'Penutupan untuk periode ini sudah ada.')

    @api.depends('check_ids.state')
    def _compute_has_errors(self):
        for c in self:
            c.has_errors = any(k.state == 'error' for k in c.check_ids)

    def _base_domain(self):
        self.ensure_one()
        return [('company_id', '=', self.company_id.id), ('date', '>=', self.date_from), ('date', '<=', self.date_to)]

    def _balance(self, extra):
        self.ensure_one()
        data = self.env['account.move.line']._read_group(self._base_domain() + [('parent_state', '=', 'posted')] + extra, [], ['balance:sum'])
        return data[0][0] or 0.0

    @api.depends('date_from', 'date_to', 'company_id')
    def _compute_totals(self):
        for c in self:
            if not (c.date_from and c.date_to and c.company_id):
                c.receivable_total = c.payable_total = c.profit = 0.0
                continue
            Line = self.env['account.move.line']
            end = [('company_id', '=', c.company_id.id), ('date', '<=', c.date_to), ('parent_state', '=', 'posted'), ('reconciled', '=', False)]
            rec = Line._read_group(end + [('account_id.account_type', '=', 'asset_receivable')], [], ['amount_residual:sum'])
            pay = Line._read_group(end + [('account_id.account_type', '=', 'liability_payable')], [], ['amount_residual:sum'])
            c.receivable_total = rec[0][0] or 0.0
            c.payable_total = -(pay[0][0] or 0.0)
            c.profit = -c._balance([('account_id.internal_group', 'in', ('income', 'expense'))])

    # ------------------------------------------------------------------ pemeriksaan
    def _run_checks(self):
        self.ensure_one()
        Move, Line = self.env['account.move'], self.env['account.move.line']
        today = fields.Date.context_today(self)
        co = [('company_id', '=', self.company_id.id)]
        checks = []

        def add(seq, name, count, amount, model, domain, severity='warning', note=''):
            checks.append({'sequence': seq, 'name': name, 'count': count, 'amount': amount, 'res_model': model, 'domain': repr(domain),
                           'state': 'ok' if not count else severity, 'note': note})

        d = Move.search(co + [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', self.date_to)])
        add(10, 'Piutang Berumur (jatuh tempo pada akhir tahun)', len(d), sum(d.mapped('amount_residual_signed')), 'account.move', [('id', 'in', d.ids)], note='Tinjau penagihan atau penghapusan piutang.')
        d = Move.search(co + [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', self.date_to)])
        add(20, 'Hutang Berumur (jatuh tempo pada akhir tahun)', len(d), sum(d.mapped('amount_residual_signed')), 'account.move', [('id', 'in', d.ids)])
        sl = self.env['account.bank.statement.line'].search(co + [('date', '>=', self.date_from), ('date', '<=', self.date_to), ('is_reconciled', '=', False)])
        add(30, 'Rekonsiliasi Bank (transaksi belum direkonsiliasi)', len(sl), sum(sl.mapped('amount')), 'account.bank.statement.line', [('id', 'in', sl.ids)], 'error',
            'Semua transaksi bank tahun ini harus direkonsiliasi sebelum penutupan.')
        dr = Move.search(co + [('state', '=', 'draft'), ('date', '>=', self.date_from), ('date', '<=', self.date_to)])
        add(40, 'Entri Draf (belum diposting)', len(dr), sum(dr.mapped('amount_total_signed')), 'account.move', [('id', 'in', dr.ids)], 'error',
            'Posting atau hapus entri draf pada tahun buku ini.')
        if 'asset_id' in Move._fields:
            ad = self.env['account.asset'].search(co + [('state', '=', 'draft')])
            add(50, 'Aset Tetap (aset Draf belum divalidasi)', len(ad), sum(ad.mapped('original_value')), 'account.asset', [('id', 'in', ad.ids)])
            pend = Move.search(co + [('asset_id', '!=', False), ('state', '=', 'draft'), ('date', '<=', self.date_to)])
            add(55, 'Penyusutan Aset belum diposting', len(pend), sum(pend.mapped('amount_total_signed')), 'account.move', [('id', 'in', pend.ids)], 'error')
        if 'deferred_original_move_ids' in Move._fields:
            df = Move.search(co + [('state', '=', 'draft'), ('deferred_original_move_ids', '!=', False), ('date', '<=', self.date_to)])
            add(60, 'Entri Ditangguhkan (belum diposting)', len(df), sum(df.mapped('amount_total_signed')), 'account.move', [('id', 'in', df.ids)], 'error')
        man = Move.search(co + [('journal_id.type', '=', 'general'), ('state', '=', 'posted'), ('date', '>=', self.date_from), ('date', '<=', self.date_to),
                                ('asset_id', '=', False) if 'asset_id' in Move._fields else ('id', '!=', 0)])
        add(70, 'Penyesuaian Manual (entri jurnal umum)', len(man), sum(man.mapped('amount_total_signed')), 'account.move', [('id', 'in', man.ids)], 'warning',
            'Pastikan entri manual sudah ditinjau.')
        if 'loan_id' in Move._fields:
            lo = Move.search(co + [('loan_id', '!=', False), ('state', '=', 'draft'), ('date', '<=', self.date_to)])
            add(80, 'Pinjaman (angsuran belum diposting)', len(lo), sum(lo.mapped('amount_total_signed')), 'account.move', [('id', 'in', lo.ids)], 'error')
        ea = self.company_id.get_unaffected_earnings_account()
        add(90, 'Alokasi Laba Ditahan (akun tersedia)', 0 if ea else 1, 0.0, 'account.account', [('id', '=', ea.id)] if ea else [], 'error')
        self.check_ids.unlink()
        self.write({'check_ids': [Command.create(c) for c in checks]})

    # ------------------------------------------------------------------ alur
    def action_review(self):
        for c in self:
            if c.state != 'draft':
                raise UserError('Peninjauan hanya dari status Draf.')
            c._run_checks()
            c.state = 'reviewed'

    def action_refresh_checks(self):
        for c in self:
            if c.state in ('draft', 'reviewed'):
                c._run_checks()

    def action_validate(self):
        for c in self:
            if c.state != 'reviewed':
                raise UserError('Tinjau pemeriksaan terlebih dahulu.')
            c._run_checks()
            if c.has_errors:
                raise UserError('Masih ada pemeriksaan bertanda Galat: ' + ', '.join(c.check_ids.filtered(lambda k: k.state == 'error').mapped('name')))
            c.state = 'validated'

    def action_submit(self):
        """Ajukan: kunci tahun buku (fiscalyear_lock_date) setelah divalidasi."""
        for c in self:
            if c.state != 'validated':
                raise UserError('Hanya penutupan Divalidasi yang bisa diajukan.')
            if c.company_id.fiscalyear_lock_date and c.company_id.fiscalyear_lock_date > c.date_to:
                raise UserError('Tanggal kunci perusahaan sudah melewati akhir tahun buku ini.')
            c.company_id.sudo().fiscalyear_lock_date = c.date_to
            c.state = 'submitted'
            c.message_post(body=f'Tahun buku dikunci sampai {c.date_to}.')

    def action_reset(self):
        for c in self:
            if c.state == 'submitted':
                raise UserError('Penutupan yang sudah diajukan tidak bisa disetel ulang; ubah tanggal kunci lewat Pengaturan Akuntansi.')
            c.state = 'draft'

    def action_closing_entry(self):
        """Entri penutup manual 'Annual Closing [TAHUN]': memindahkan saldo akun pendapatan/beban ke akun laba ditahan."""
        self.ensure_one()
        if self.closing_move_id:
            raise UserError('Entri penutup sudah dibuat.')
        Line = self.env['account.move.line']
        data = Line._read_group(self._base_domain() + [('parent_state', '=', 'posted'), ('account_id.internal_group', 'in', ('income', 'expense'))],
                                ['account_id'], ['balance:sum'])
        rows = [(acc, bal) for acc, bal in data if not self.currency_id.is_zero(bal)]
        if not rows:
            raise UserError('Tidak ada saldo pendapatan/beban untuk ditutup.')
        ea = self.company_id.get_unaffected_earnings_account()
        journal = self.journal_id or self.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', self.company_id.id)], limit=1)
        if not journal:
            raise UserError('Tidak ada jurnal bertipe Lain-lain (general).')
        lines = [Command.create({'account_id': acc.id, 'debit': -bal if bal < 0 else 0.0, 'credit': bal if bal > 0 else 0.0, 'name': f'Penutupan {acc.display_name}'}) for acc, bal in rows]
        total = sum(b for _a, b in rows)
        lines.append(Command.create({'account_id': ea.id, 'debit': total if total > 0 else 0.0, 'credit': -total if total < 0 else 0.0, 'name': 'Alokasi laba/rugi ke laba ditahan'}))
        move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'date': self.date_to, 'ref': f'Annual Closing {self.date_to.year}', 'line_ids': lines})
        self.closing_move_id = move
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': move.id, 'views': [[False, 'form']]}

    def action_open_checks(self):
        return {'type': 'ir.actions.act_window', 'name': 'Pemeriksaan', 'res_model': 'clickerp.closing.check', 'view_mode': 'list', 'domain': [('closing_id', 'in', self.ids)]}


class ClickerpClosingCheck(models.Model):
    _name = 'clickerp.closing.check'
    _description = 'Pemeriksaan Penutupan Tahunan'
    _order = 'closing_id, sequence'

    closing_id = fields.Many2one('clickerp.closing', required=True, ondelete='cascade')
    sequence = fields.Integer()
    name = fields.Char('Pemeriksaan', required=True)
    state = fields.Selection([('ok', 'Baik'), ('warning', 'Perlu Ditinjau'), ('error', 'Galat')], 'Status', required=True)
    count = fields.Integer('Jumlah')
    amount = fields.Float('Nilai')
    note = fields.Char('Catatan')
    res_model = fields.Char()
    domain = fields.Char()

    def action_open(self):
        self.ensure_one()
        if not self.res_model:
            return False
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': self.res_model, 'view_mode': 'list,form', 'domain': ast.literal_eval(self.domain or '[]')}
