from odoo import fields, models


class WaForgetLog(models.TransientModel):
    _name = 'clickerp.wa.forget.log'
    _description = 'Hapus Pesan dari Riwayat'

    log_id = fields.Many2one('clickerp.wa.dispatch.log', 'Pesan', required=True, readonly=True)
    reason = fields.Char('Alasan', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.log_id._soft_delete(self.reason)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
