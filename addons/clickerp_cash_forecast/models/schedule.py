"""Rencana bayar per tagihan. Sumbernya perkiraan sendiri di Prakiraan Arus Kas (`clickerp.cash.change`), jadi memindahkan tanggal di salah satu layar
langsung terbaca di layar satunya. Kolom di baris tagihan hanya salinannya, supaya bisa dikelompokkan per minggu."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import sql

from odoo.addons.clickerp_guide.navigation import guide_error

from .plan import EDITOR
from .sources import month_end

PREFIX = 'account.move.line,'


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    pay_on = fields.Date('Rencana Bayar', compute='_compute_pay_on', inverse='_inverse_pay_on', store=True, index='btree_not_null', copy=False,
                         help='Mengikuti jatuh temponya sampai dipindahkan. Tagihannya sendiri tidak berubah.')
    pay_left = fields.Monetary('Harus Dibayar', compute='_compute_pay_left', store=True, currency_field='company_currency_id')
    pay_moved = fields.Boolean('Dipindahkan', compute='_compute_pay_moved', search='_search_pay_moved')
    pay_late = fields.Boolean(compute='_compute_pay_moved')
    pay_private = fields.Boolean(compute='_compute_pay_private', search='_search_pay_private', help='Gaji dan hak akhir. Dibayar dari dokumennya sendiri, jadi nama dan nilainya tidak ikut di jadwal.')

    def _auto_init(self):
        """Diisi lewat SQL saat dipasang. Menghitungnya baris per baris terlalu lama untuk pembukuan yang sudah berjalan."""
        cr, fresh = self.env.cr, not sql.column_exists(self.env.cr, 'account_move_line', 'pay_on')
        if fresh:
            cr.execute('ALTER TABLE account_move_line ADD COLUMN pay_on date, ADD COLUMN pay_left numeric')
            cr.execute("""UPDATE account_move_line l SET pay_on = COALESCE(l.date_maturity, l.date), pay_left = GREATEST(-l.amount_residual, 0) FROM account_account a
                           WHERE a.id = l.account_id AND a.account_type = 'liability_payable' AND l.parent_state = 'posted' AND l.reconciled IS NOT TRUE AND l.amount_residual < 0""")
        return super()._auto_init()

    def _to_pay(self):
        return self.account_id.account_type == 'liability_payable' and self.parent_state == 'posted' and not self.reconciled and self.amount_residual < 0

    @api.model
    def _refresh_schedule(self):
        """Setelah dipasang atau diperbarui: tanggal yang dulu sudah dipindahkan dan batas setor pajak menyusul isi SQL di atas."""
        lines = self.sudo().search([('pay_on', '!=', False)])
        self.env.add_to_compute(self._fields['pay_on'], lines)
        lines.flush_recordset(['pay_on'])

    def _pay_due(self):
        """{baris: batas bayarnya}. PPN memakai batas setornya, sama seperti di prakiraan."""
        due = {}
        for company, lines in self.grouped('company_id').items():
            vat = self.env['clickerp.cash.sources'].sudo()._vat_accounts(company)[1] if company else ()
            for line in lines:
                day = line.date_maturity or line.date
                due[line] = max(day, month_end(line.date + relativedelta(months=1))) if day and line.account_id in vat else day
        return due

    def _compute_pay_private(self):
        private = self._private_moves()
        for line in self:
            line.pay_private = line.move_id in private

    @api.model
    def _private_moves(self):
        Sources = self.env['clickerp.cash.sources'].sudo()
        return self.env['account.move'].sudo().union(*(Sources._slip_moves(company) for company in self.env.companies))

    def _search_pay_private(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('move_id', 'in' if True in value else 'not in', self._private_moves().ids)]

    @api.depends('date_maturity', 'date', 'parent_state', 'reconciled', 'amount_residual', 'account_id')
    def _compute_pay_on(self):
        due = self.filtered(lambda line: line._to_pay())
        (self - due).pay_on = False
        if due:
            moved = {change.key: change.date for change in self.env['clickerp.cash.change'].sudo().search([('key', 'in', [f'{PREFIX}{line.id}' for line in due._origin]), ('date', '!=', False)])}
            for line, day in due._pay_due().items():
                line.pay_on = moved.get(f'{PREFIX}{line._origin.id}') or day

    @api.depends('parent_state', 'reconciled', 'amount_residual', 'account_id')
    def _compute_pay_left(self):
        for line in self:
            line.pay_left = -line.amount_residual if line._to_pay() else 0.0

    @api.depends('pay_on', 'date_maturity')
    def _compute_pay_moved(self):
        today, planned = fields.Date.context_today(self), self.filtered('pay_on')
        due = planned._pay_due()
        for line in self:
            line.pay_moved = line in due and line.pay_on != due[line]
            line.pay_late = bool(line.pay_on) and line.pay_on < today

    def _search_pay_moved(self, operator, value):
        if operator != 'in':
            return NotImplemented
        keys = self.env['clickerp.cash.change'].sudo().search([('key', '=like', PREFIX + '%'), ('date', '!=', False)]).mapped('key')
        return [('id', 'in' if True in value else 'not in', [int(key[len(PREFIX):]) for key in keys]), ('pay_on', '!=', False)]

    def _inverse_pay_on(self):
        if not (self.env.su or self.env.user.has_group(EDITOR)):
            raise AccessError(self.env._('Hanya bagian Keuangan yang bisa mengatur rencana bayar.'))
        Change, today = self.env['clickerp.cash.change'].sudo(), fields.Date.context_today(self)
        for line in self:
            if not line._to_pay():
                raise UserError(self.env._('%s sudah lunas atau bukan tagihan yang harus dibayar.', line.move_id.name or line.name or '-'))
            day, key = line.pay_on, f'{PREFIX}{line.id}'
            found = Change.search([('company_id', '=', line.company_id.id), ('key', '=', key)])
            if not day or day == line._pay_due()[line]:      # dikosongkan berarti kembali ke jatuh temponya
                found.unlink()
                self.env.add_to_compute(self._fields['pay_on'], line)
                continue
            if day < today:
                raise UserError(self.env._('Rencana bayar paling cepat hari ini.'))
            vals = {'date': day, 'user_id': self.env.uid}
            found.write(vals) if found else Change.create({'company_id': line.company_id.id, 'key': key, **vals})

    def action_pay_selected(self):
        """Bayar yang dipilih lewat jendela Bayar yang biasa."""
        lines = self.filtered(lambda line: line._to_pay())
        if not lines:
            raise UserError(self.env._('Pilih tagihan yang belum lunas.'))
        return lines.action_register_payment()

    def action_open_bill(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class CashChange(models.Model):
    _inherit = 'clickerp.cash.change'

    def _planned_lines(self):
        ids = [int(change.key[len(PREFIX):]) for change in self if change.key.startswith(PREFIX) and change.key[len(PREFIX):].isdigit()]
        return self.env['account.move.line'].sudo().browse(ids).exists()

    def _refresh_lines(self, lines):
        if lines:
            self.env.add_to_compute(lines._fields['pay_on'], lines)

    @api.model_create_multi
    def create(self, vals_list):
        changes = super().create(vals_list)
        self._refresh_lines(changes._planned_lines())
        return changes

    def write(self, vals):
        result = super().write(vals)
        self._refresh_lines(self._planned_lines())
        return result

    def unlink(self):
        lines = self._planned_lines()
        result = super().unlink()
        self._refresh_lines(lines)
        return result


class AccountMove(models.Model):
    _inherit = 'account.move'

    pay_on = fields.Date('Rencana Bayar', compute='_compute_pay_on', inverse='_inverse_pay_on', help='Mengikuti jatuh tempo sampai Anda memindahkannya. Terbaca di Prakiraan Arus Kas.')

    @api.depends('line_ids.pay_on')
    def _compute_pay_on(self):
        for move in self:
            move.pay_on = min(filter(None, move.line_ids.mapped('pay_on')), default=False)

    def _inverse_pay_on(self):
        for move in self:
            lines = move.line_ids.filtered(lambda line: line._to_pay())
            if len(lines) > 1:
                raise guide_error(self.env, self.env._('Tagihan ini dibayar bertahap. Atur tiap tahapnya di Keuangan & Akuntansi ▸ Vendor ▸ Jadwal Pembayaran.'),
                                  'clickerp_cash_forecast.action_pay_schedule', self.env._('Buka Jadwal Pembayaran'))
            lines.pay_on = move.pay_on
