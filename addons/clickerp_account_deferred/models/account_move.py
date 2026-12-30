from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import settings_error

from .spread import month_end, remaining_after, spread

EXPENSE_TYPES = ('expense', 'expense_direct_cost', 'expense_depreciation', 'expense_other')
REVENUE_TYPES = ('income', 'income_other')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    deferred_start_date = fields.Date('Mulai Penangguhan', copy=False)
    deferred_end_date = fields.Date('Akhir Penangguhan', copy=False)

    def _clickerp_suggest_deferred_end(self, start):
        """Tanggal akhir dengan lama yang sama seperti penangguhan terakhir (produk yang sama, lalu akun yang sama)."""
        self.ensure_one()
        base = [('deferred_start_date', '!=', False), ('deferred_end_date', '!=', False), ('id', '!=', self._origin.id),
                ('company_id', '=', self.company_id.id), ('parent_state', '!=', 'cancel')]
        last = self.browse()
        for field in ('product_id', 'account_id'):
            if self[field]:
                last = self.search(base + [(field, '=', self[field].id)], order='id desc', limit=1)
            if last:
                break
        if not start or not last or last.deferred_end_date < last.deferred_start_date:
            return False
        first, after = last.deferred_start_date, last.deferred_end_date + relativedelta(days=1)
        if first.day == after.day:
            months = (after.year - first.year) * 12 + after.month - first.month
            return start + relativedelta(months=months, days=-1)
        return start + (last.deferred_end_date - first)

    @api.onchange('deferred_start_date')
    def _onchange_deferred_start_date(self):
        if self.deferred_start_date and not self.deferred_end_date:
            self.deferred_end_date = self._clickerp_suggest_deferred_end(self.deferred_start_date)

    def _clickerp_deferral_kind(self):
        """'expense' | 'revenue' | None sesuai jenis dokumen dan akun baris."""
        self.ensure_one()
        t = self.account_id.account_type
        if self.move_id.move_type in ('in_invoice', 'in_refund') and t in EXPENSE_TYPES:
            return 'expense'
        if self.move_id.move_type in ('out_invoice', 'out_refund') and t in REVENUE_TYPES:
            return 'revenue'
        return None


class AccountMove(models.Model):
    _inherit = 'account.move'

    deferred_original_move_ids = fields.Many2many('account.move', 'account_move_deferred_rel', 'deferred_id', 'original_id', 'Dokumen Asal', copy=False)
    deferred_move_ids = fields.Many2many('account.move', 'account_move_deferred_rel', 'original_id', 'deferred_id', 'Entri yang Didefer', copy=False)
    deferred_move_count = fields.Integer(compute='_compute_deferred_move_count')

    @api.depends('deferred_move_ids')
    def _compute_deferred_move_count(self):
        for m in self:
            m.deferred_move_count = len(m.deferred_move_ids)

    # ------------------------------------------------------------------ pengaturan
    def _clickerp_deferral_config(self, kind):
        c = self.company_id
        cfg = {'journal': c[f'deferred_{kind}_journal_id'], 'account': c[f'deferred_{kind}_account_id'],
               'generate': c[f'generate_deferred_{kind}_entries_method'], 'method': c[f'deferred_{kind}_amount_computation_method']}
        if not cfg['journal'] or not cfg['account']:
            raise settings_error(self.env, f'Atur jurnal dan akun penangguhan {"pengeluaran" if kind == "expense" else "pendapatan"} di Pengaturan ▸ Penagihan ▸ Pendapatan dan Beban Ditangguhkan.',
                                 'account', button='Buka Pengaturan')
        return cfg

    def _clickerp_deferred_lines(self):
        out = {'expense': self.env['account.move.line'], 'revenue': self.env['account.move.line']}
        for line in self.line_ids.filtered(lambda l: l.deferred_start_date and l.deferred_end_date and l.display_type == 'product'):
            kind = line._clickerp_deferral_kind()
            if kind:
                if line.deferred_end_date < line.deferred_start_date:
                    raise UserError(f'Baris “{line.name}”: tanggal akhir penangguhan sebelum tanggal mulai.')
                out[kind] |= line
        return out

    # ------------------------------------------------------------------ pembuatan entri
    def _post(self, soft=True):
        posted = super()._post(soft)
        for move in posted:
            lines = move._clickerp_deferred_lines()
            for kind, ls in lines.items():
                if ls and not move.deferred_move_ids and move._clickerp_deferral_config(kind)['generate'] == 'on_validation':
                    move._clickerp_generate_deferred(kind, ls)
        return posted

    def _clickerp_generate_deferred(self, kind, lines):
        """Satu entri penangguhan (tanggal dokumen) + satu entri pengakuan per bulan. Semuanya draf."""
        self.ensure_one()
        cfg = self._clickerp_deferral_config(kind)
        sign = 1 if kind == 'expense' else -1   # baris asal: beban = debit (+), pendapatan = kredit (−)
        defer_lines, month_amounts = [], {}
        for line in lines:
            total = abs(line.balance)
            if not total:
                continue
            direction = 1 if (line.balance * sign) > 0 else -1   # refund membalik arah
            defer_lines += [(line, total * direction)]
            for d, amt in spread(total, line.deferred_start_date, line.deferred_end_date, cfg['method'], self.currency_id.decimal_places):
                # bagian periode yang jatuh sebelum tanggal dokumen dibukukan pada tanggal dokumen (hindari periode yang sudah ditutup/dikunci)
                month_amounts.setdefault(max(d, self.date), []).append((line, amt * direction))
        label = f'Penangguhan {"beban" if kind == "expense" else "pendapatan"}: {self.name}'
        new = self.env['account.move']

        def vals_for(entries, date, ref, to_deferred):
            """to_deferred=True: pindahkan ke akun penangguhan; False: akui kembali ke akun asal."""
            ls = []
            for line, amt in entries:
                # beban: ke penangguhan = Dr penangguhan / Cr beban; pendapatan: ke penangguhan = Dr pendapatan / Cr penangguhan
                a_orig, a_def = line.account_id, cfg['account']
                to_def_debit_on_deferred = kind == 'expense'
                dr_acc, cr_acc = (a_def, a_orig) if (to_deferred == to_def_debit_on_deferred) else (a_orig, a_def)
                if amt < 0:
                    dr_acc, cr_acc = cr_acc, dr_acc
                for acc, debit, credit in ((dr_acc, abs(amt), 0.0), (cr_acc, 0.0, abs(amt))):
                    ls.append(Command.create({'name': ref, 'account_id': acc.id, 'debit': debit, 'credit': credit,
                                              'analytic_distribution': line.analytic_distribution if acc == a_orig else False,
                                              'partner_id': self.partner_id.id}))
            return {'move_type': 'entry', 'journal_id': cfg['journal'].id, 'date': date, 'ref': ref, 'line_ids': ls,
                    'deferred_original_move_ids': [Command.set(self.ids)], 'company_id': self.company_id.id}
        if defer_lines:
            new |= self.env['account.move'].create(vals_for(defer_lines, self.date, label, True))
            for d in sorted(month_amounts):
                new |= self.env['account.move'].create(vals_for(month_amounts[d], d, f'{label} ({d:%m/%Y})', False))
        return new

    def action_view_deferred_moves(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Entri-Entri yang Didefer', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', self.deferred_move_ids.ids)]}

    def button_draft(self):
        for move in self:
            if move.deferred_move_ids.filtered(lambda m: m.state == 'posted'):
                raise UserError('Sebagian entri penangguhan sudah diposting. Balik/batalkan entri itu terlebih dahulu.')
            move.deferred_move_ids.filtered(lambda m: m.state == 'draft').unlink()
        return super().button_draft()

    @api.model
    def _cron_post_deferred(self):
        due = self.search([('deferred_original_move_ids', '!=', False), ('state', '=', 'draft'), ('date', '<=', fields.Date.context_today(self))], order='date')
        for m in due:
            try:
                with self.env.cr.savepoint():
                    m.action_post()
            except UserError:
                continue

    # ------------------------------------------------------------------ mode manual & berkelompok
    @api.model
    def clickerp_generate_grouped_deferred(self, kind, date):
        """Entri akhir bulan `date`: pindahkan sisa yang belum diakui ke akun penangguhan + pembalikan di hari berikutnya."""
        date = month_end(fields.Date.to_date(date))
        company = self.env.company
        probe = self.new({'company_id': company.id})
        cfg = probe._clickerp_deferral_config(kind)
        ref = f'Penangguhan {"beban" if kind == "expense" else "pendapatan"} [{date}]'
        if self.search_count([('ref', '=', ref), ('company_id', '=', company.id), ('state', '!=', 'cancel')]):
            raise UserError(f'Entri penangguhan untuk {date} sudah dibuat.')
        types = EXPENSE_TYPES if kind == 'expense' else REVENUE_TYPES
        mt = ('in_invoice', 'in_refund') if kind == 'expense' else ('out_invoice', 'out_refund')
        lines = self.env['account.move.line'].search([
            ('move_id.state', '=', 'posted'), ('move_id.move_type', 'in', mt), ('account_id.account_type', 'in', types),
            ('deferred_start_date', '!=', False), ('deferred_end_date', '>', date), ('date', '<=', date), ('company_id', '=', company.id)])
        per_account = {}
        for l in lines:
            left = remaining_after(abs(l.balance), l.deferred_start_date, l.deferred_end_date, cfg['method'], date, company.currency_id.decimal_places)
            direction = 1 if (l.balance if kind == 'expense' else -l.balance) > 0 else -1
            per_account[l.account_id] = per_account.get(l.account_id, 0.0) + left * direction
        per_account = {a: v for a, v in per_account.items() if abs(v) >= 0.005}
        if not per_account:
            raise UserError('Tidak ada nilai yang perlu ditangguhkan pada tanggal tersebut.')

        def build(day, label, invert):
            ls = []
            for acc, amt in per_account.items():
                a_def = cfg['account']
                if kind == 'expense':
                    dr, cr = (a_def, acc) if not invert else (acc, a_def)
                else:
                    dr, cr = (acc, a_def) if not invert else (a_def, acc)
                if amt < 0:
                    dr, cr = cr, dr
                ls += [Command.create({'name': label, 'account_id': dr.id, 'debit': abs(amt), 'credit': 0.0}),
                       Command.create({'name': label, 'account_id': cr.id, 'debit': 0.0, 'credit': abs(amt)})]
            return {'move_type': 'entry', 'journal_id': cfg['journal'].id, 'date': day, 'ref': label, 'line_ids': ls, 'company_id': company.id}
        from datetime import timedelta  # noqa: PLC0415
        first = self.create(build(date, ref, False))
        rev = self.create(build(date + timedelta(days=1), f'Pembalikan {ref}', True))
        (first | rev).write({'deferred_original_move_ids': [Command.set(lines.move_id.ids)]})
        return first | rev
