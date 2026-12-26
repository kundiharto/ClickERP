from odoo import api, fields, models
from odoo.exceptions import UserError


class BillNumber(models.TransientModel):
    """Muncul saat Konfirmasi bila tagihan dari order belum bernomor. Nomornya diisi di sini, tanpa kembali ke formulir."""
    _name = 'clickerp.bill.number'
    _description = 'Nomor Tagihan Pemasok'

    move_id = fields.Many2one('account.move', 'Tagihan', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='move_id.partner_id')
    ref = fields.Char('Referensi Tagihan', help='Nomor yang tercetak di tagihan atau invoice pemasok.')
    duplicate_note = fields.Text('Tagihan Serupa', compute='_compute_duplicate_note')

    @api.depends('ref')
    def _compute_duplicate_note(self):
        for window in self:
            bill = window.move_id._origin
            matches = bill.new({'ref': window.ref}, origin=bill)._duplicate_sorted()
            items = [bill._duplicate_item(match) for match in matches]
            window.duplicate_note = '\n'.join(f"{item['name']} ({item['info']})" for item in items) or False

    def action_confirm(self):
        self.ensure_one()
        if not (self.ref or '').strip():
            raise UserError(self.env._('Isi Referensi Tagihan, atau klik Konfirmasi Tanpa Nomor bila pemasok memang tidak memberi nomor.'))
        self.move_id.ref = self.ref.strip()
        return self._post()

    def action_confirm_without(self):
        self.ensure_one()
        result = self._post()
        self.move_id.message_post(body=self.env._('Dikonfirmasi tanpa nomor tagihan pemasok.'))
        return result

    def _post(self):
        return self.move_id.action_post() or {'type': 'ir.actions.act_window_close'}
