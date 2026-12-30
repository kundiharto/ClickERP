"""Deposit sewa: titipan pelanggan. Diterima ke akun titipan, dan dikembalikan lewat jalur pengembalian yang sudah ada."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_money_control.models.statement_line import FINANCE

from .rental import MONEY

STATES = [('waiting', 'Belum Diterima'), ('held', 'Dititipkan'), ('due', 'Harus Dikembalikan'), ('done', 'Sudah Dikembalikan')]


class Rental(models.Model):
    _inherit = 'clickerp.rental'

    deposit_payment_id = fields.Many2one('account.payment', 'Penerimaan Deposit', readonly=True, copy=False, ondelete='restrict', groups=MONEY)
    deposit_back_id = fields.Many2one('account.payment', 'Pengembalian Tunai', readonly=True, copy=False, ondelete='set null', groups=MONEY)
    deposit_state = fields.Selection(STATES, 'Status Deposit', compute='_compute_deposit_state', store=True, compute_sudo=True, index='btree_not_null')

    def _deposit_line(self):
        payment = self.sudo().deposit_payment_id
        return payment.move_id.line_ids.filtered(lambda aml: aml.account_id == payment.destination_account_id)

    @api.depends('deposit', 'state', 'deposit_payment_id.state', 'deposit_payment_id.move_id.state', 'deposit_payment_id.move_id.line_ids.amount_residual')
    def _compute_deposit_state(self):
        for rental in self:
            line = rental._deposit_line().filtered(lambda aml: aml.parent_state == 'posted')
            if not line:
                rental.deposit_state = 'waiting' if rental.deposit and rental.state != 'cancelled' else False
            elif all(line.company_currency_id.is_zero(aml.amount_residual) for aml in line):
                rental.deposit_state = 'done'
            else:
                rental.deposit_state = 'due' if rental.state in ('returned', 'cancelled') else 'held'

    def _need_finance(self):
        if not self.env.su and not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Deposit dicatat oleh Keuangan.'))

    def action_receive_deposit(self):
        self.ensure_one()
        self._need_finance()
        rental = self.sudo()
        if rental.deposit_state != 'waiting':
            raise UserError(self.env._('Deposit sewa ini sudah dicatat, atau sewanya tidak memakai deposit.'))
        if not rental.company_id.money_deposit_account_id:
            raise guide_error(self.env, self.env._('Akun titipan belum dipilih. Isi di Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengaturan.'),
                              'clickerp_money_control.action_setup_open', self.env._('Buka Pengaturan'))
        wizard = self.env['clickerp.rental.deposit'].create({'rental_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Catat Deposit Masuk'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _receive_deposit(self, journal, day, amount):
        self._need_finance()
        rental = self._lock_state('reserved', 'out', 'returned')
        if rental.deposit_state != 'waiting':
            raise UserError(self.env._('Deposit sewa ini sudah dicatat.'))
        if rental.currency_id.compare_amounts(amount, 0) <= 0:
            raise UserError(self.env._('Isi jumlah deposit yang diterima.'))
        payment = self.env['account.payment'].create({
            'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': rental.partner_id.commercial_partner_id.id, 'amount': amount, 'currency_id': rental.currency_id.id, 'date': day,
            'journal_id': journal.id, 'memo': self.env._('Deposit %s', rental.name), 'destination_account_id': rental.company_id.money_deposit_account_id.id})
        payment.action_post()
        rental.deposit_payment_id = payment
        if not rental._deposit_line():
            raise guide_error(self.env, self.env._('Penerimaan di %s tidak membentuk jurnal. Isi akun perantaranya di jurnal itu, tab Pembayaran Masuk.', journal.name),
                              'account.action_account_journal_form', self.env._('Buka Jurnalnya'), res_id=journal.id)
        return payment

    def action_return_deposit(self):
        """Yang masuk lewat bank diajukan sebagai pengembalian; yang tunai dibuatkan pembayaran keluarnya."""
        self.ensure_one()
        self._need_finance()
        rental, _ = self.sudo(), self.env._
        if rental.deposit_state != 'due':
            raise UserError(_('Deposit dikembalikan setelah alatnya kembali.'))
        payment, partner = rental.deposit_payment_id, rental.partner_id.commercial_partner_id
        if payment.journal_id.type == 'cash':
            back = rental.deposit_back_id.filtered(lambda p: p.state != 'canceled')
            if not back:
                back = self.env['account.payment'].create({
                    'payment_type': 'outbound', 'partner_type': 'customer', 'partner_id': partner.id, 'amount': abs(sum(rental._deposit_line().mapped('amount_residual_currency'))),
                    'currency_id': payment.currency_id.id, 'journal_id': payment.journal_id.id, 'memo': _('Pengembalian deposit %s', rental.name), 'destination_account_id': payment.destination_account_id.id})
                rental.deposit_back_id = back
            return {'type': 'ir.actions.act_window', 'name': _('Pengembalian Deposit'), 'res_model': 'account.payment', 'res_id': back.id, 'view_mode': 'form', 'views': [(False, 'form')]}
        if self.env['clickerp.refund.request'].sudo()._limit(payment.move_id, partner) <= 0:
            raise guide_error(self.env, _('Deposit ini belum bisa diajukan: penerimaannya belum cocok dengan mutasi bank, atau pengembaliannya sudah diajukan. Cocokkan dulu di Akuntansi ▸ Rekonsiliasi, atau lihat Pengajuan Pengembalian.'),
                              'clickerp_bank_reconcile.action_clickerp_bank_matching', _('Buka Rekonsiliasi'), operation='read')
        return {'type': 'ir.actions.act_window', 'name': _('Kembalikan Deposit'), 'res_model': 'clickerp.refund.new', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_partner_id': partner.id, 'default_source_move_id': payment.move_id.id, 'default_reason': _('Pengembalian deposit sewa %s', rental.name)}}


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def action_post(self):
        result = super().action_post()
        for rental in self.env['clickerp.rental'].sudo().search([('deposit_back_id', 'in', self.ids)]):
            back = rental.deposit_back_id
            lines = (rental._deposit_line() | back.move_id.line_ids.filtered(lambda aml: aml.account_id == back.destination_account_id)).filtered(lambda aml: not aml.reconciled)
            if back.move_id.state == 'posted' and len(lines) > 1:
                lines.reconcile()
        return result
