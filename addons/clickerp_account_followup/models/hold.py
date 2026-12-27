"""Tunda Penagihan: satu faktur yang sedang dipersoalkan dilewati pengingat, faktur lainnya tetap ditagih."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

HOLDERS = 'account.group_account_user'


class AccountMove(models.Model):
    _inherit = 'account.move'

    followup_hold_until = fields.Date('Penagihan Ditunda Sampai', copy=False, readonly=True, help='Sampai tanggal ini faktur tidak ikut di pengingat pembayaran.')
    followup_hold_reason = fields.Char('Alasan Ditunda', copy=False, readonly=True)
    followup_held = fields.Boolean(compute='_compute_followup_held')

    @api.depends('followup_hold_until', 'payment_state')
    def _compute_followup_held(self):
        today = fields.Date.context_today(self)
        for move in self:
            move.followup_held = bool(move.followup_hold_until and move.followup_hold_until >= today and move.payment_state in ('not_paid', 'partial'))

    def write(self, vals):
        if {'followup_hold_until', 'followup_hold_reason'} & set(vals) and not self.env.su and not self.env.user.has_group(HOLDERS):
            raise AccessError(self.env._('Penagihan hanya ditunda oleh Akuntan.'))
        return super().write(vals)

    def action_clickerp_followup_hold(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tunda Penagihan'), 'res_model': 'clickerp.followup.hold', 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'new', 'context': {'default_move_ids': self.ids}}

    def action_clickerp_followup_resume(self):
        for move in self.filtered('followup_hold_until'):
            move.write({'followup_hold_until': False, 'followup_hold_reason': False})
            move.message_post(body=self.env._('Penagihan dilanjutkan.'))


class FollowupHold(models.TransientModel):
    _name = 'clickerp.followup.hold'
    _description = 'Tunda Penagihan'

    move_ids = fields.Many2many('account.move', string='Faktur', required=True)
    reason = fields.Char('Alasan', required=True)
    until = fields.Date('Sampai Tanggal', required=True, default=lambda s: fields.Date.context_today(s) + timedelta(days=14))

    def action_hold(self):
        self.ensure_one()
        if self.until < fields.Date.context_today(self):
            raise UserError(self.env._('Pilih tanggal hari ini atau sesudahnya.'))
        wrong = self.move_ids.filtered(lambda m: m.move_type != 'out_invoice' or m.state != 'posted' or m.payment_state not in ('not_paid', 'partial'))
        if wrong:
            raise UserError(self.env._('%s bukan faktur pelanggan yang masih harus dibayar.', wrong[0].display_name))
        self.move_ids.write({'followup_hold_until': self.until, 'followup_hold_reason': self.reason.strip()})
        for move in self.move_ids:
            move.message_post(body=self.env._('Penagihan ditunda sampai %(day)s: %(why)s', day=format_date(self.env, self.until, date_format='d MMMM y'), why=self.reason.strip()))
        return {'type': 'ir.actions.act_window_close'}
