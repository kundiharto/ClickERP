"""Penutupan buku: per tahun, dan per bulan bila dinyalakan perusahaan.

Keduanya memakai satu tanggal kunci perusahaan (`fiscalyear_lock_date`), jadi mengunci suatu bulan juga mengunci semua tanggal sebelumnya.
Akuntan menyiapkan penutupan bulan; mengunci dan membuka kembali hanya oleh Administrator Akuntansi, dan membuka kembali selalu beralasan."""
import ast
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date
from odoo.tools.date_utils import end_of, start_of

from odoo.addons.clickerp_guide.navigation import guide_error, settings_error

MANAGER = 'account.group_account_manager'
DECIDED = ('validated', 'submitted')
MONTHS = ('Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember')


class ClickerpClosing(models.Model):
    _name = 'clickerp.closing'
    _description = 'Penutupan Buku'
    _inherit = ['mail.thread']
    _order = 'date_to desc'

    name = fields.Char('Nama', compute='_compute_name', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    kind = fields.Selection([('year', 'Tahunan'), ('month', 'Bulanan')], 'Jenis', required=True, default=lambda s: 'month' if s.env.company.clickerp_month_closing else 'year')
    month_enabled = fields.Boolean(related='company_id.clickerp_month_closing')
    date_from = fields.Date('Dari Tanggal', required=True, default=lambda s: s._default_period()['date_from'])
    date_to = fields.Date('Sampai Tanggal', required=True, default=lambda s: s._default_period()['date_to'])
    lock_date = fields.Date('Buku Terkunci Sampai', compute='_compute_lock_date', compute_sudo=True,
                            help='Dokumen bertanggal sampai hari ini tidak dapat diubah lagi. Dokumen baru dicatat ke bulan yang masih terbuka.')
    previous_lock_date = fields.Date('Tanggal Kunci Sebelumnya', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draf'), ('reviewed', 'Ditinjau'), ('validated', 'Divalidasi'), ('submitted', 'Dikunci')], 'Status',
                             default='draft', required=True, tracking=True, copy=False)
    check_ids = fields.One2many('clickerp.closing.check', 'closing_id', 'Pemeriksaan', readonly=True)
    closing_move_id = fields.Many2one('account.move', 'Entri Penutup', readonly=True, copy=False)
    journal_id = fields.Many2one('account.journal', 'Jurnal', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]")
    receivable_total = fields.Monetary('Total Piutang', compute='_compute_totals', currency_field='currency_id')
    payable_total = fields.Monetary('Total Hutang', compute='_compute_totals', currency_field='currency_id')
    profit = fields.Monetary('Laba/Rugi Periode Ini', compute='_compute_totals', currency_field='currency_id')
    has_errors = fields.Boolean(compute='_compute_has_errors')

    @api.model
    def _last_fiscal_year(self):
        """Tahun buku terakhir yang sudah berakhir: itulah yang ditutup."""
        company = self.env.company
        return company.compute_fiscalyear_dates(company.compute_fiscalyear_dates(fields.Date.context_today(self))['date_from'] - timedelta(days=1))

    @api.model
    def _next_month(self):
        """Bulan berikutnya yang belum terkunci dan sudah berakhir; tanpa tanggal kunci, bulan lalu."""
        last = start_of(fields.Date.context_today(self), 'month') - relativedelta(months=1)
        lock = self.env.company.sudo().fiscalyear_lock_date
        first = min(start_of(lock + timedelta(days=1), 'month'), last) if lock else last
        return {'date_from': first, 'date_to': end_of(first, 'month')}

    @api.model
    def _default_period(self):
        kind = self.env.context.get('default_kind') or ('month' if self.env.company.clickerp_month_closing else 'year')
        return self._next_month() if kind == 'month' else self._last_fiscal_year()

    @api.onchange('kind')
    def _onchange_kind(self):
        self.update(self._next_month() if self.kind == 'month' else self._last_fiscal_year())

    @api.onchange('date_from')
    def _onchange_date_from(self):
        if self.kind == 'month' and self.date_from:
            self.date_from, self.date_to = start_of(self.date_from, 'month'), end_of(self.date_from, 'month')

    @api.depends('kind', 'date_to')
    def _compute_name(self):
        for c in self:
            if c.kind == 'month':
                c.name = f'Penutupan {MONTHS[c.date_to.month - 1]} {c.date_to.year}' if c.date_to else 'Penutupan Bulanan'
            else:
                c.name = f'Penutupan Tahunan {c.date_to.year}' if c.date_to else 'Penutupan Tahunan'

    @api.depends('company_id.fiscalyear_lock_date', 'company_id.hard_lock_date')
    def _compute_lock_date(self):
        for c in self:
            c.lock_date = max(filter(None, (c.company_id.fiscalyear_lock_date, c.company_id.hard_lock_date)), default=False)

    @api.constrains('kind', 'date_from', 'date_to', 'company_id')
    def _check_dates(self):
        for c in self:
            if c.date_to < c.date_from:
                raise ValidationError('Tanggal akhir tidak boleh sebelum tanggal awal.')
            if c.kind == 'month' and (c.date_from != start_of(c.date_from, 'month') or c.date_to != end_of(c.date_from, 'month')):
                raise ValidationError('Penutupan bulanan mencakup satu bulan penuh, dari tanggal 1 sampai hari terakhirnya.')

    @api.constrains('kind', 'company_id')
    def _check_month_enabled(self):
        if any(c.kind == 'month' and not c.company_id.sudo().clickerp_month_closing for c in self):
            raise settings_error(self.env, 'Tutup bulan belum dinyalakan. Nyalakan di Pengaturan ▸ Penagihan ▸ Tutup Buku.',
                                 'account', 'clickerp_month_closing', 'Buka Tutup Buku', kind=ValidationError)

    def _check_manager(self):
        if not self.env.su and not self.env.user.has_group(MANAGER):
            raise AccessError('Mengunci dan membuka kembali pembukuan hanya dapat dilakukan Administrator Akuntansi.')

    # Diperiksa di sini, bukan di @api.constrains: constraint dijalankan sebagai sistem, jadi tidak mengenal pengguna yang menyimpan.
    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('state', 'draft') in DECIDED for vals in vals_list):
            self._check_manager()
        return super().create(vals_list)

    def write(self, vals):
        locked = {'state', 'kind', 'date_from', 'date_to', 'company_id'} & set(vals) and any(c.state == 'submitted' for c in self)
        if locked or vals.get('state') in DECIDED:   # Akuntan hanya menyiapkan
            self._check_manager()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_locked(self):
        if any(c.state == 'submitted' for c in self):
            raise UserError('Penutupan yang sudah dikunci tidak dapat dihapus. Klik “Buka Kembali” dulu.')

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
        co = [('company_id', '=', self.company_id.id)]
        month = self.kind == 'month'
        period, label = ('bulan', 'bulan ini') if month else ('tahun', 'tahun buku ini')
        # Mengunci bulan ikut mengunci semua tanggal sebelumnya, jadi sisa bulan-bulan lama ikut diperiksa.
        within = [('date', '<=', self.date_to)] if month else [('date', '>=', self.date_from), ('date', '<=', self.date_to)]
        checks = []

        def add(seq, name, count, amount, model, domain, severity='warning', note=''):
            checks.append({'sequence': seq, 'name': name, 'count': count, 'amount': amount, 'res_model': model, 'domain': repr(domain),
                           'state': 'ok' if not count else severity, 'note': note})

        d = Move.search(co + [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', self.date_to)])
        add(10, f'Piutang Berumur (jatuh tempo pada akhir {period})', len(d), sum(d.mapped('amount_residual_signed')), 'account.move', [('id', 'in', d.ids)], note='Tinjau penagihan atau penghapusan piutang.')
        d = Move.search(co + [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', self.date_to)])
        add(20, f'Hutang Berumur (jatuh tempo pada akhir {period})', len(d), sum(d.mapped('amount_residual_signed')), 'account.move', [('id', 'in', d.ids)])
        sl = self.env['account.bank.statement.line'].search(co + within + [('is_reconciled', '=', False)])
        add(30, 'Rekonsiliasi Bank (transaksi belum direkonsiliasi)', len(sl), sum(sl.mapped('amount')), 'account.bank.statement.line', [('id', 'in', sl.ids)], 'error',
            f'Semua transaksi bank sampai akhir {period} harus direkonsiliasi sebelum dikunci.')
        dr = Move.search(co + within + [('state', '=', 'draft')])
        add(40, 'Entri Draf (belum diposting)', len(dr), sum(dr.mapped('amount_total_signed')), 'account.move', [('id', 'in', dr.ids)], 'error',
            f'Posting atau hapus entri draf sampai akhir {label}.')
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
        if not month:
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
            if c.kind != 'year' or c.state != 'reviewed':
                raise UserError('Tinjau pemeriksaan terlebih dahulu.')
            c._run_checks()
            if c.has_errors:
                raise UserError('Masih ada pemeriksaan bertanda Galat: ' + ', '.join(c.check_ids.filtered(lambda k: k.state == 'error').mapped('name')))
            c.state = 'validated'

    def action_submit(self):
        """Mengunci tahun buku (fiscalyear_lock_date) setelah divalidasi."""
        for c in self:
            c._check_year_lock()
        missing = self.filtered(lambda c: c._lacks_closing_entry())
        if missing:
            if len(self) > 1:
                raise UserError('Kunci satu per satu: %s belum punya entri penutup.' % ', '.join(missing.mapped('name')))
            return self._open_lock_wizard('Kunci Tahun Buku')
        for c in self:
            c._lock_books()
        return True

    def _check_year_lock(self):
        """Pemeriksaannya diulang saat mengunci: entri penutup biasanya baru dibuat sesudah Validasi, dan yang masih draf akan bergeser ke tahun berikutnya."""
        self.ensure_one()
        self._check_manager()
        if self.kind != 'year' or self.state != 'validated':
            raise UserError('Hanya penutupan tahunan yang sudah divalidasi yang bisa dikunci.')
        self._run_checks()
        if self.closing_move_id.state == 'draft':
            raise UserError('Entri penutup tahun ini masih draf. Buka lewat “Entri Penutup” di formulir ini, posting, lalu kunci lagi.')
        self._raise_errors()

    def _raise_errors(self):
        errors = self.check_ids.filtered(lambda k: k.state == 'error')
        if errors:
            raise UserError('Selesaikan dulu temuan ini, lalu coba lagi:\n' + '\n'.join(f'• {k.name}: {k.count}' for k in errors))

    def _lacks_closing_entry(self):
        """Masih ada saldo laba rugi dan tidak ada entri penutup yang memindahkannya."""
        self.ensure_one()
        return self.kind == 'year' and self.closing_move_id.state != 'posted' and not self.currency_id.is_zero(self.profit)

    def _lock_books(self):
        self.ensure_one()
        company = self.company_id.sudo()
        before = company.fiscalyear_lock_date
        if not before or before < self.date_to:   # bulan sesudahnya boleh sudah dikunci lebih dulu; tanggal kunci tidak pernah mundur di sini
            company.fiscalyear_lock_date = self.date_to
        self.write({'state': 'submitted', 'previous_lock_date': before})
        self.message_post(body=f'Pembukuan dikunci sampai {format_date(self.env, company.fiscalyear_lock_date)}.')

    def action_lock(self):
        """Bulanan: pratinjau dulu, lalu dikunci dari jendelanya."""
        self.ensure_one()
        self._check_month_lock()
        return self._open_lock_wizard('Kunci Bulan Ini')

    def _lock_warnings(self):
        """Yang tidak menghalangi, tetapi perlu diketahui sebelum dikunci."""
        self.ensure_one()
        texts = [f'{k.name}: {k.count}' for k in self.check_ids if k.state == 'warning']
        if self.kind == 'year':
            return ['Belum ada entri penutup. Laba tahun ini tidak dipindahkan ke Laba Ditahan lewat jurnal.'] + texts
        if not self.lock_date or self.lock_date < self.date_from - timedelta(days=1):
            texts.insert(0, 'Semua bulan sebelumnya ikut terkunci.')
        if self.date_to == self.company_id.compute_fiscalyear_dates(self.date_to)['date_to']:
            texts.insert(0, 'Ini bulan terakhir tahun buku. Bila memakai entri penutup, posting dulu dari Penutupan Tahunan.')
        return texts

    def _open_lock_wizard(self, title):
        wizard = self.env['clickerp.closing.lock'].create({'closing_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}

    def _check_month_lock(self):
        self._check_manager()
        if self.kind != 'month' or self.state != 'reviewed':
            raise UserError('Klik “Tinjau” dulu, lalu kunci bulannya.')
        if self.date_to >= fields.Date.context_today(self):
            raise UserError('Bulan ini belum berakhir, jadi belum bisa dikunci.')
        if self.lock_date and self.lock_date >= self.date_to:
            raise UserError(f'Bulan ini sudah terkunci. Pembukuan terkunci sampai {format_date(self.env, self.lock_date)}.')
        self._run_checks()
        self._raise_errors()

    def action_reopen(self):
        self.ensure_one()
        self._check_reopen()
        return self._open_lock_wizard('Buka Kembali')

    def _check_reopen(self):
        self._check_manager()
        if self.state != 'submitted':
            raise UserError('Penutupan ini belum dikunci.')
        lock = self.company_id.sudo().fiscalyear_lock_date
        if lock and lock > self.date_to:
            raise UserError(f'Pembukuan sudah terkunci sampai {format_date(self.env, lock)}. Buka kembali periode yang lebih baru dulu.')
        year = self.kind == 'month' and self.search([('kind', '=', 'year'), ('state', '=', 'submitted'), ('company_id', '=', self.company_id.id),
                                                     ('date_from', '<=', self.date_from), ('date_to', '>=', self.date_to)], limit=1)
        if year:
            raise UserError(f'{year.name} sudah dikunci. Buka kembali penutupan tahunan itu dulu.')

    def _reopened_lock_date(self):
        """Tanggal kunci setelah dibuka kembali: hanya periode ini yang terbuka, yang lebih lama tetap terkunci."""
        lock = self.company_id.sudo().fiscalyear_lock_date
        if not lock or lock < self.date_to:
            return lock
        return max(self.date_from - timedelta(days=1), self.previous_lock_date or self.date_from - timedelta(days=1))

    def _reopen_books(self, reason):
        self._check_reopen()
        reason = (reason or '').strip()
        if not reason:
            raise UserError('Tulis alasan membuka kembali pembukuan.')
        company = self.company_id.sudo()
        before, after = company.fiscalyear_lock_date, self._reopened_lock_date()
        if after != before:
            company.fiscalyear_lock_date = after
        self.write({'state': 'draft', 'previous_lock_date': False})
        show = lambda day: format_date(self.env, day) if day else '-'
        self.message_post(body=f'Dibuka kembali. Tanggal kunci {show(before)} menjadi {show(after)}. Alasan: {reason}')

    def action_reset(self):
        for c in self:
            if c.state == 'submitted':
                raise UserError('Penutupan ini sudah dikunci. Klik “Buka Kembali”.')
            c.state = 'draft'

    def action_closing_entry(self):
        """Entri penutup manual 'Annual Closing [TAHUN]': memindahkan saldo akun pendapatan/beban ke akun laba ditahan."""
        self.ensure_one()
        if self.kind == 'month':
            raise UserError('Entri penutup hanya dibuat di penutupan tahunan.')
        if self.lock_date and self.lock_date >= self.date_to:   # diposting ke periode terkunci, tanggalnya akan bergeser ke tahun berikutnya
            raise UserError(f'Pembukuan sudah terkunci sampai {format_date(self.env, self.lock_date)}. Buka kembali bulan terakhirnya dulu, buat entri penutup, lalu kunci lagi.')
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
            raise guide_error(self.env, 'Belum ada jurnal bertipe Lain-lain. Tambahkan di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal.',
                              'account.action_account_journal_form', 'Buka Jurnal', {'default_type': 'general'}, operation='create')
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
    _description = 'Pemeriksaan Penutupan Buku'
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


class ClickerpClosingLock(models.TransientModel):
    _name = 'clickerp.closing.lock'
    _description = 'Kunci atau Buka Kembali Pembukuan'

    closing_id = fields.Many2one('clickerp.closing', required=True, readonly=True, ondelete='cascade')
    reopening = fields.Boolean(compute='_compute_preview')
    kind = fields.Selection(related='closing_id.kind')
    currency_id = fields.Many2one(related='closing_id.currency_id')
    current_lock_date = fields.Date('Sekarang Terkunci Sampai', compute='_compute_preview')
    new_lock_date = fields.Date('Menjadi Terkunci Sampai', compute='_compute_preview')
    entry_count = fields.Integer('Dokumen Tercatat', compute='_compute_preview', help='Dokumen terposting di periode ini.')
    profit = fields.Monetary(related='closing_id.profit')
    warnings = fields.Text('Perlu Diketahui', compute='_compute_preview')
    reason = fields.Char('Alasan')

    @api.depends('closing_id')
    def _compute_preview(self):
        for wizard in self:
            c = wizard.closing_id
            wizard.reopening = c.state == 'submitted'
            wizard.current_lock_date = c.lock_date
            wizard.new_lock_date = c._reopened_lock_date() if wizard.reopening else c.date_to
            wizard.entry_count = self.env['account.move'].search_count(c._base_domain() + [('state', '=', 'posted')])
            wizard.warnings = False if wizard.reopening else '\n'.join(c._lock_warnings()) or False

    def action_confirm(self):
        self.ensure_one()
        closing = self.closing_id
        if closing.state == 'submitted':
            closing._reopen_books(self.reason)
        else:
            closing._check_year_lock() if closing.kind == 'year' else closing._check_month_lock()
            closing._lock_books()
            if closing._lacks_closing_entry():
                closing.message_post(body='Dikunci tanpa entri penutup.')
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
