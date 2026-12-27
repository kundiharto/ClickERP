from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.date_utils import start_of

from .closing import MONTHS


class AccountMove(models.Model):
    _inherit = 'account.move'

    clickerp_past_month = fields.Char(compute='_compute_clickerp_past_month')
    clickerp_this_month = fields.Char(compute='_compute_clickerp_past_month')

    @api.depends('date', 'state', 'move_type')
    def _compute_clickerp_past_month(self):
        """Bulan lampau tempat draf tagihan atau faktur ini akan dicatat; kosong bila sudah di bulan berjalan."""
        today = fields.Date.context_today(self)
        first = start_of(today, 'month')
        for move in self:
            past = move.state == 'draft' and move.is_invoice(include_receipts=True) and move.date and move.date < first
            move.clickerp_past_month = f'{MONTHS[move.date.month - 1]} {move.date.year}' if past else False
            move.clickerp_this_month = f'{MONTHS[today.month - 1]} {today.year}'

    def action_clickerp_book_this_month(self):
        """Pindahkan tanggal akuntansi saja; tanggal di tagihan atau faktur tetap seperti aslinya."""
        for move in self:
            if not move.clickerp_past_month:
                raise UserError(self.env._('Dokumen ini sudah dicatat di bulan berjalan, atau sudah diposting.'))
            move.date = fields.Date.context_today(self)
        return True
