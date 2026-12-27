"""Pesanan yang sudah ditagih atau dibayar tidak dibatalkan diam-diam: sales memilih nasib uangnya, dan Keuangan melihatnya sampai selesai.

Selesai dihitung dari dokumennya (nota kredit terbit dan uangnya kembali atau dipakai), bukan dari tanda yang dicentang orang.
Kecuali uang muka yang ditahan sesuai perjanjian: itu ditutup Keuangan setelah memeriksa perjanjiannya."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

FINANCE = 'account.group_account_invoice'
CHOICES = [('refund', 'Dikembalikan ke pelanggan'), ('move', 'Dipakai untuk pesanan lain'), ('keep', 'Ditahan sesuai perjanjian')]
VOID = ('void', 'Fakturnya dibatalkan, belum ada uang masuk')
STATES = [*CHOICES, VOID, ('undecided', 'Belum diputuskan')]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    dp_cancel_ask = fields.Boolean(compute='_compute_dp_cancel_ask', compute_sudo=True)
    dp_cancel_decision = fields.Selection(STATES, 'Uang Pesanan yang Batal', readonly=True, copy=False, tracking=True)
    dp_cancel_settled = fields.Boolean('Uang Muka Ditahan, Sudah Diperiksa', readonly=True, copy=False)
    dp_cancel_open = fields.Boolean('Uang Pesanan Batal Belum Selesai', compute='_compute_dp_cancel_open', store=True, compute_sudo=True, index='btree_not_null')
    dp_cancel_amount = fields.Monetary('Uang yang Belum Selesai', compute='_compute_dp_cancel_amount', compute_sudo=True)

    def _dp_money(self):
        """(masih ditagih, masih dipegang) setelah dikurangi nota kreditnya."""
        self.ensure_one()
        _required, billed, paid = self._dp_figures()
        return billed, paid

    @api.depends('state', 'transaction_ids.state', 'order_line.invoice_lines.parent_state', 'order_line.invoice_lines.move_id.amount_residual')
    def _compute_dp_cancel_ask(self):
        for order in self:
            order.dp_cancel_ask = order.state == 'sale' and any(order.currency_id.compare_amounts(amount, 0) > 0 for amount in order._dp_money())

    @api.depends('state', 'dp_cancel_decision', 'dp_cancel_settled', 'transaction_ids.state', 'order_line.invoice_lines.parent_state',
                 'order_line.invoice_lines.move_id.amount_residual')
    def _compute_dp_cancel_open(self):
        for order in self:
            order.dp_cancel_open = order.state == 'cancel' and bool(order.dp_cancel_decision) and not order.dp_cancel_settled and any(
                order.currency_id.compare_amounts(amount, 0) > 0 for amount in order._dp_money())

    @api.depends('dp_cancel_open')
    def _compute_dp_cancel_amount(self):
        for order in self:
            order.dp_cancel_amount = max(order._dp_money()) if order.dp_cancel_open else 0.0

    def _action_cancel(self):
        """Juga untuk pembatalan dari daftar, impor, atau kode lain: uangnya tetap sampai ke Keuangan walau belum ada keputusannya."""
        asked = self.filtered('dp_cancel_ask')
        result = super()._action_cancel()
        for order in asked.filtered(lambda order: order.state == 'cancel').sudo():
            order.write({'dp_cancel_decision': self.env.context.get('dp_cancel_decision') or 'undecided', 'dp_cancel_settled': False})
        return result

    def action_draft(self):
        result = super().action_draft()
        self.filtered('dp_cancel_decision').sudo().write({'dp_cancel_decision': False, 'dp_cancel_settled': False})
        return result

    def action_cancel_dp(self):
        self.ensure_one()
        self.check_access('write')
        wizard = self.env['clickerp.sale.cancel.dp'].create({'order_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Batalkan Pesanan'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new'}

    def action_dp_credit_note(self):
        """Nota kredit untuk faktur pesanan yang batal, siap diperiksa. Yang sudah ada dibuka lagi."""
        self.ensure_one()
        self.env['account.move'].check_access('create')
        invoices = self.invoice_ids.filtered(lambda move: move.state == 'posted' and move.move_type == 'out_invoice')
        notes = invoices.reversal_move_ids.filtered(lambda move: move.state != 'cancel')
        for invoice in invoices.filtered(lambda move: not move.reversal_move_ids.filtered(lambda note: note.state != 'cancel')):
            wizard = self.env['account.move.reversal'].with_context(active_model='account.move', active_ids=invoice.ids).create({
                'journal_id': invoice.journal_id.id, 'reason': self.env._('Pesanan %s dibatalkan', self.name)})
            wizard.refund_moves()
            notes |= wizard.new_move_ids
        if not notes:
            raise UserError(self.env._('Tidak ada faktur terbit yang perlu dibuatkan nota kredit.'))
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Nota Kredit'), 'res_model': 'account.move', 'context': {'default_move_type': 'out_refund'}}
        if len(notes) == 1:
            return {**action, 'res_id': notes.id, 'view_mode': 'form', 'views': [(False, 'form')]}
        return {**action, 'domain': [('id', 'in', notes.ids)], 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')]}

    def action_dp_settled(self):
        """Keuangan sudah memeriksa perjanjiannya: uang muka memang boleh ditahan."""
        if not self.env.su and not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._('Hanya Keuangan yang dapat menutupnya, setelah memeriksa perjanjiannya.'))
        self.check_access('read')
        for order in self.filtered(lambda order: order.dp_cancel_open and order.dp_cancel_decision == 'keep').sudo():
            order.dp_cancel_settled = True
            order.message_post(body=self.env._('Uang muka ditahan sesuai perjanjian. Sudah diperiksa Keuangan.'), author_id=self.env.user.partner_id.id)


class SaleCancelDp(models.TransientModel):
    _name = 'clickerp.sale.cancel.dp'
    _description = 'Batalkan Pesanan yang Sudah Ditagih'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='order_id.currency_id')
    received = fields.Monetary('Uang yang Sudah Diterima', compute='_compute_money', compute_sudo=True)
    billed = fields.Monetary('Masih Ditagih', compute='_compute_money', compute_sudo=True)
    decision = fields.Selection(CHOICES, 'Uangnya')
    note = fields.Char('Catatan')

    @api.depends('order_id')
    def _compute_money(self):
        for wizard in self:
            billed, received = wizard.order_id._dp_money() if wizard.order_id else (0.0, 0.0)
            wizard.received, wizard.billed = received, max(billed - received, 0.0)

    def action_confirm(self):
        self.ensure_one()
        order, note = self.order_id, (self.note or '').strip()
        order.check_access('write')
        received = self.received > 0
        if received and not self.decision:
            raise UserError(self.env._('Pilih dulu uangnya dikembalikan, dipakai untuk pesanan lain, atau ditahan.'))
        decision = self.decision if received else VOID[0]
        if decision == 'keep' and not note:
            raise UserError(self.env._('Tulis dasar perjanjiannya di Catatan, supaya Keuangan bisa memeriksanya.'))
        label = dict(order._fields['dp_cancel_decision']._description_selection(self.env))[decision]
        result = order.with_context(dp_cancel_decision=decision).action_cancel()
        order.message_post(body=self.env._('Pesanan dibatalkan. Uangnya: %(what)s.%(note)s', what=label.lower(), note=f' {note}' if note else ''))
        return result if isinstance(result, dict) else {'type': 'ir.actions.act_window_close'}
