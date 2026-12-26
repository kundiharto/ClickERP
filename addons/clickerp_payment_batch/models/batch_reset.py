from odoo import fields, models
from odoo.exceptions import UserError


class AccountBatchPaymentReset(models.TransientModel):
    _name = 'account.batch.payment.reset'
    _description = 'Kembalikan Batch ke Draf'

    batch_id = fields.Many2one('account.batch.payment', 'Pembayaran Batch', required=True, readonly=True, ondelete='cascade')
    export_filename = fields.Char(related='batch_id.export_filename')
    reason = fields.Char('Alasan')
    not_processed = fields.Boolean('Bank belum memproses file ini')

    def action_confirm(self):
        self.ensure_one()
        if not (self.reason or '').strip():
            raise UserError(self.env._('Isi alasan batch ini dikembalikan ke draf.'))
        if not self.not_processed:
            raise UserError(self.env._('Pastikan dulu di internet banking bahwa bank belum memproses file ini, lalu centang pernyataannya.'))
        self.batch_id._check_reset()
        self.batch_id._back_to_draft(self.reason.strip().rstrip('.'))
        return {'type': 'ir.actions.act_window_close'}
