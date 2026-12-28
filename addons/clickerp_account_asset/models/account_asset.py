from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date, formatLang

from .depreciation import compute_board, month_end

METHODS = [('linear', 'Garis Lurus'), ('degressive', 'Menurun'), ('degressive_then_linear', 'Menurun Lalu Garis Lurus'), ('no', 'Tanpa Penyusutan')]
PRORATA = [('none', 'Tanpa Prorata'), ('constant_periods', 'Periode Konstan'), ('daily_computation', 'Berdasarkan hari per periode')]


class AccountAsset(models.Model):
    _name = 'account.asset'
    _description = 'Aset / Model Penyusutan'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin', 'clickerp.smartfill.mixin']
    _order = 'acquisition_date desc, id desc'

    # Preset sengaja tidak dipakai: Model Penyusutan sudah berperan sebagai preset aset.
    _zf_ui_tier = {'name': 'primary', 'original_value': 'primary', 'acquisition_date': 'primary', 'model_id': 'primary', 'salvage_value': 'secondary',
                   'method': 'secondary', 'method_number': 'secondary', 'method_period': 'secondary', 'account_asset_id': 'secondary',
                   'account_depreciation_id': 'secondary', 'account_depreciation_expense_id': 'secondary', 'journal_id': 'secondary',
                   'prorata_date': 'advanced', 'prorata_computation_type': 'advanced', 'method_progress_factor': 'advanced', 'company_id': 'advanced'}
    _zf_required_on_stage = {'confirm': ['account_asset_id', 'account_depreciation_id', 'account_depreciation_expense_id', 'journal_id']}
    _zf_derived = {f: 'model penyusutan' for f in ('method', 'method_number', 'method_period', 'account_asset_id', 'account_depreciation_id',
                                                   'account_depreciation_expense_id', 'journal_id')}

    name = fields.Char('Nama Aset', required=True, tracking=True)
    active = fields.Boolean(default=True)
    state = fields.Selection([('model', 'Model'), ('draft', 'Draf'), ('open', 'Berjalan'), ('paused', 'Ditahan'),
                              ('close', 'Ditutup'), ('cancelled', 'Dibatalkan')], default='draft', required=True, tracking=True, index=True,
                             string='Status')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', store=True)
    model_id = fields.Many2one('account.asset', 'Model Penyusutan', domain="[('state', '=', 'model')]")
    code = fields.Char('Kode Aktiva Tetap')
    # nilai
    original_value = fields.Monetary('Nilai Aset', tracking=True)
    salvage_value = fields.Monetary('Nilai yang Tidak Dapat Disusutkan', tracking=True)
    acquisition_date = fields.Date('Tanggal', default=fields.Date.context_today, tracking=True)
    prorata_date = fields.Date('Tanggal Prorata', help='Tanggal mulai perhitungan prorata; bawaan = tanggal perolehan.')
    # metode
    method = fields.Selection(METHODS, 'Metode', default='linear', required=True)
    method_number = fields.Integer('Durasi', default=5, help='Jumlah periode (sesuai satuan di sebelahnya).')
    method_period = fields.Selection([('1', 'Bulan'), ('12', 'Tahun')], 'Satuan Durasi', default='12', required=True)
    method_progress_factor = fields.Float('Faktor Menurun', default=0.3)
    prorata_computation_type = fields.Selection(PRORATA, 'Penghitungan', default='none', required=True)
    # akuntansi
    account_asset_id = fields.Many2one('account.account', 'Akun Aset', domain="[('account_type', 'in', ('asset_fixed', 'asset_non_current'))]")
    account_depreciation_id = fields.Many2one('account.account', 'Akun Penyusutan (Akumulasi)')
    account_depreciation_expense_id = fields.Many2one('account.account', 'Akun Beban Penyusutan')
    journal_id = fields.Many2one('account.journal', 'Jurnal', domain="[('type', '=', 'general')]")
    analytic_distribution = fields.Json('Analitik')
    # hasil
    depreciation_move_ids = fields.One2many('account.move', 'asset_id', 'Entri Penyusutan', readonly=True)
    original_move_line_ids = fields.Many2many('account.move.line', 'account_asset_move_line_rel', 'asset_id', 'line_id', 'Item Jurnal Asal', copy=False)
    depreciated_value = fields.Monetary('Disusutkan', compute='_compute_values', store=True)
    value_residual = fields.Monetary('Sisa Nilai Disusutkan', compute='_compute_values', store=True)
    book_value = fields.Monetary('Nilai Buku', compute='_compute_values', store=True)
    disposal_date = fields.Date('Tanggal Pelepasan', readonly=True)
    note = fields.Text('Catatan')

    @api.depends('original_value', 'salvage_value', 'depreciation_move_ids.state', 'depreciation_move_ids.amount_total', 'depreciation_move_ids.asset_move_type')
    def _compute_values(self):
        for a in self:
            dep = sum(m.amount_total for m in a.depreciation_move_ids if m.state == 'posted' and m.asset_move_type == 'depreciation')
            a.depreciated_value = dep
            a.value_residual = (a.original_value or 0.0) - (a.salvage_value or 0.0) - dep
            a.book_value = a.value_residual + (a.salvage_value or 0.0)

    @api.constrains('salvage_value', 'original_value')
    def _check_values(self):
        for a in self:
            if a.state != 'model' and (a.salvage_value or 0) > (a.original_value or 0) + 1e-6:
                raise ValidationError('Nilai yang tidak dapat disusutkan tidak boleh melebihi nilai aset.')

    # ------------------------------------------------------------------ model → aset
    applied_model_id = fields.Many2one('account.asset', store=False)   # model terakhir yang diterapkan di form

    @api.onchange('model_id')
    def _onchange_model_id(self):
        """Isi hanya field yang belum diubah pengguna: kosong, masih bawaan, atau masih nilai model sebelumnya."""
        m = self.model_id
        if m:
            names = ['method', 'method_number', 'method_period', 'method_progress_factor', 'prorata_computation_type', 'account_asset_id',
                     'account_depreciation_id', 'account_depreciation_expense_id', 'journal_id', 'analytic_distribution']
            defaults = self.default_get(names)
            previous = self.applied_model_id or self._origin.model_id
            untouched = [f for f in names if not self[f] or (previous and self[f] == previous[f]) or (
                f in defaults and self._fields[f].convert_to_cache(defaults[f], self) == self._fields[f].convert_to_cache(self[f], self))]
            if not {'method_number', 'method_period'} <= set(untouched):   # "7 tahun" yang diketik orang tidak boleh menjadi "7 bulan"
                untouched = [f for f in untouched if f not in ('method_number', 'method_period')]
            for f in untouched:
                self[f] = m[f]
            self.applied_model_id = m

    def _model_vals(self, model):
        return {f: (model[f].id if model._fields[f].type == 'many2one' else model[f]) for f in (
            'method', 'method_number', 'method_period', 'method_progress_factor', 'prorata_computation_type', 'account_asset_id',
            'account_depreciation_id', 'account_depreciation_expense_id', 'journal_id', 'analytic_distribution')}

    def _with_model(self, vals, model):
        """Isian model di atas isian baris tagihannya. Analitik milik barisnya tetap dipakai."""
        return {**vals, **self._model_vals(model), 'model_id': model.id, 'analytic_distribution': vals.get('analytic_distribution') or model.analytic_distribution or False}

    # ------------------------------------------------------------------ papan penyusutan
    def _periods_months(self):
        self.ensure_one()
        return int(self.method_period)

    def _board(self, total, number, first_date, prorata=None, prorata_date=None):
        self.ensure_one()
        return compute_board(total, self.method, number, self._periods_months(), first_date, prorata or self.prorata_computation_type,
                             self.method_progress_factor, self.currency_id.decimal_places, prorata_date or self.prorata_date or self.acquisition_date)

    def _posted_depreciation(self):
        return self.depreciation_move_ids.filtered(lambda m: m.state == 'posted' and m.asset_move_type == 'depreciation')

    def _draft_depreciation(self):
        return self.depreciation_move_ids.filtered(lambda m: m.state == 'draft' and m.asset_move_type == 'depreciation')

    def _check_accounts(self):
        for a in self:
            missing = a.zf_missing('confirm')
            if missing:
                raise UserError(f'Aset “{a.name}”: lengkapi {", ".join(missing)} (atau pilih Model Penyusutan).')

    def _move_vals(self, date, amount):
        self.ensure_one()
        label = f'{self.name}: Penyusutan'
        return {'move_type': 'entry', 'journal_id': self.journal_id.id, 'date': date, 'ref': label, 'asset_id': self.id,
                'asset_move_type': 'depreciation', 'company_id': self.company_id.id,
                'line_ids': [Command.create({'name': label, 'account_id': self.account_depreciation_expense_id.id, 'debit': amount, 'credit': 0.0,
                                             'analytic_distribution': self.analytic_distribution or False}),
                             Command.create({'name': label, 'account_id': self.account_depreciation_id.id, 'debit': 0.0, 'credit': amount})]}

    def compute_depreciation_board(self):
        """Buat ulang entri draf. Entri yang sudah diposting dipertahankan; sisanya dihitung dari sisa nilai."""
        for a in self:
            if a.state in ('close', 'cancelled', 'model'):
                continue
            a._check_accounts()
            a._draft_depreciation().unlink()
            posted = a._posted_depreciation()
            total_periods = a.method_number
            if not posted:
                board = a._board(a.original_value - a.salvage_value, total_periods, a.acquisition_date)
            else:
                last = max(posted.mapped('date'))
                left = max(total_periods - len(posted), 1)
                board = a._board(a.value_residual, left, last + timedelta(days=1), prorata='none')
            moves = a.env['account.move'].create([a._move_vals(d, amt) for d, amt in board])
            a.message_post(body=f'Papan penyusutan dihitung: {len(moves)} entri draf.')
        return True

    # ------------------------------------------------------------------ siklus hidup
    def validate(self):
        for a in self:
            if a.state != 'draft':
                continue
            if a.original_value <= 0:
                raise UserError('Nilai aset harus lebih dari nol.')
            a._check_accounts()
            a.state = 'open'
            a.compute_depreciation_board()
        return True

    def action_set_to_draft(self):
        for a in self:
            if a._posted_depreciation():
                raise UserError('Aset sudah memiliki entri penyusutan yang diposting. Batalkan/balik entri itu terlebih dahulu.')
            a._draft_depreciation().unlink()
            a.state = 'draft'

    def action_cancel(self):
        for a in self:
            if a._posted_depreciation():
                raise UserError('Aset sudah memiliki entri penyusutan yang diposting; gunakan pelepasan.')
            a._draft_depreciation().unlink()
            a.state = 'cancelled'

    def action_pause(self):
        for a in self:
            if a.state != 'open':
                raise UserError('Hanya aset berjalan yang dapat ditahan.')
            a._draft_depreciation().unlink()
            a.state = 'paused'
            a.message_post(body='Penyusutan ditahan.')

    def action_resume(self):
        for a in self:
            if a.state != 'paused':
                raise UserError('Aset tidak sedang ditahan.')
            a.state = 'open'
            posted = a._posted_depreciation()
            left = max(a.method_number - len(posted), 1)
            today = fields.Date.context_today(a)
            board = a._board(a.value_residual, left, max(today, (max(posted.mapped('date')) if posted else today)), prorata='none')
            a.env['account.move'].create([a._move_vals(d, amt) for d, amt in board])
            a.message_post(body='Penyusutan dilanjutkan.')

    def action_post_due(self):
        """Posting entri draf yang jatuh tempo (<= hari ini)."""
        today = fields.Date.context_today(self)
        for a in self.filtered(lambda x: x.state == 'open'):
            due = a._draft_depreciation().filtered(lambda m: m.date <= today).sorted('date')
            if due:
                due.action_post()
        return True

    @api.model
    def _cron_post_depreciation(self):
        self.search([('state', '=', 'open')]).action_post_due()

    # ------------------------------------------------------------------ pelepasan / penjualan
    def _dispose(self, date, invoice_line=None, gain_account=None, loss_account=None):
        self.ensure_one()
        if self.state not in ('open', 'paused'):
            raise UserError('Hanya aset berjalan atau ditahan yang dapat dijual/dilepas.')
        for m in self._draft_depreciation().filtered(lambda m: m.date <= date).sorted('date'):
            m.action_post()
        self._draft_depreciation().unlink()
        cur = self.currency_id
        depreciated = self.depreciated_value
        proceeds = 0.0
        if invoice_line:
            if invoice_line.account_id != self.account_asset_id:
                raise UserError(f'Akun baris faktur harus {self.account_asset_id.display_name} (akun aset), agar penjualan mengurangi nilai aset.')
            proceeds = cur.round(-invoice_line.balance)
        book = cur.round(self.original_value - depreciated)
        diff = cur.round(book - proceeds)  # >0 rugi, <0 laba
        lines = []
        if depreciated:
            lines.append((self.account_depreciation_id, depreciated))                     # debit akumulasi
        asset_balance = -cur.round(self.original_value - proceeds)                          # kredit aset
        lines.append((self.account_asset_id, asset_balance))
        if diff > 0:
            if not loss_account:
                raise UserError('Pilih akun kerugian.')
            lines.append((loss_account, diff))
        elif diff < 0:
            if not gain_account:
                raise UserError('Pilih akun keuntungan.')
            lines.append((gain_account, diff))
        label = f'{self.name}: ' + ('Penjualan' if invoice_line else 'Pelepasan')
        move = self.env['account.move'].create({
            'move_type': 'entry', 'journal_id': self.journal_id.id, 'date': date, 'ref': label, 'asset_id': self.id, 'asset_move_type': 'disposal',
            'line_ids': [Command.create({'name': label, 'account_id': acc.id, 'debit': max(bal, 0.0), 'credit': max(-bal, 0.0)}) for acc, bal in lines]})
        move.action_post()
        self.write({'state': 'close', 'disposal_date': date})
        self.message_post(body=f'{label} pada {format_date(self.env, date)}. Nilai buku {formatLang(self.env, book, currency_obj=self.currency_id)}, hasil {formatLang(self.env, proceeds, currency_obj=self.currency_id)}.')
        return move

    def _modify(self, date, new_number, new_salvage):
        self.ensure_one()
        if self.state != 'open':
            raise UserError('Hanya aset berjalan yang dapat diubah penyusutannya.')
        for m in self._draft_depreciation().filtered(lambda m: m.date <= date).sorted('date'):
            m.action_post()
        self._draft_depreciation().unlink()
        posted = self._posted_depreciation()
        self.write({'salvage_value': new_salvage, 'method_number': len(posted) + new_number})
        residual = self.value_residual
        if residual > 0 and new_number > 0:
            board = self._board(residual, new_number, date + timedelta(days=1), prorata='none')
            self.env['account.move'].create([self._move_vals(d, a) for d, a in board])
        self.message_post(body=f'Penyusutan diubah pada {format_date(self.env, date)}: sisa durasi {new_number}, nilai tak tersusutkan {formatLang(self.env, new_salvage, currency_obj=self.currency_id)}.')
        return True

    # ------------------------------------------------------------------ pembuatan dari item jurnal
    @api.model
    def clickerp_create_from_lines(self, lines, model=None, validate=False):
        """Buat aset (satu per baris) dari item jurnal bertipe debit. Tanpa `model`, dipilih dari akun barisnya."""
        assets = self
        for line in lines:
            vals = {'name': line.name or line.move_id.name, 'original_value': line.debit - line.credit, 'acquisition_date': line.move_id.date,
                    'account_asset_id': line.account_id.id, 'company_id': line.company_id.id,
                    'original_move_line_ids': [Command.set(line.ids)], 'analytic_distribution': line.analytic_distribution or False}
            used = model or self._model_for(line.account_id, line.company_id)
            if used:
                vals = self._with_model(vals, used)
            asset = self.create(vals)
            assets |= asset
            if validate:
                asset.validate()
        return assets - self
