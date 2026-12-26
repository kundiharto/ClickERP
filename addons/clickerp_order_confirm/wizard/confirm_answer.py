from odoo import api, fields, models
from odoo.exceptions import UserError


class OrderConfirmAnswer(models.TransientModel):
    _name = 'clickerp.order.confirm.answer'
    _description = 'Catatan Konfirmasi Order'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection([('revision', 'Perlu Direvisi'), ('bypassed', 'Lewati Konfirmasi Order')], required=True, readonly=True)
    note = fields.Text('Catatan')

    @api.model
    def _open(self, order, kind):
        wizard = self.create({'order_id': order.id, 'kind': kind})
        return {'type': 'ir.actions.act_window', 'name': dict(self._fields['kind'].selection)[kind], 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_save(self):
        self.ensure_one()
        note = (self.note or '').strip()
        if not note:
            raise UserError(self.env._('Tulis yang perlu diperbaiki, supaya sales tahu harus mengubah apa.') if self.kind == 'revision'
                            else self.env._('Tulis alasannya. Alasan ini tercatat di riwayat pesanan.'))
        if self.kind == 'revision':
            self.order_id._order_confirm_revision(note)
        else:
            self.order_id._order_confirm_bypass(note)
        return {'type': 'ir.actions.act_window_close'}
