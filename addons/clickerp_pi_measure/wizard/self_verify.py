from odoo import fields, models
from odoo.exceptions import UserError

from ..models.provenance import REASONS


class SelfVerifyWizard(models.TransientModel):
    _name = 'pi.self.verify.wizard'
    _description = 'Verifikasi Data yang Diisi Sendiri'

    res_model = fields.Char(required=True)
    res_ids = fields.Char(required=True)
    reason = fields.Selection(REASONS, 'Alasan', required=True, default='datasheet')
    note = fields.Char('Catatan (opsional)')

    def action_confirm(self):
        self.ensure_one()
        Model = self.env.get(self.res_model)
        if Model is None or not hasattr(Model, '_pi_self_verify') or not all(part.isdigit() for part in self.res_ids.split(',')):
            raise UserError(self.env._('Data yang diverifikasi tidak dikenal. Tutup jendela ini lalu ulangi.'))
        Model.browse(map(int, self.res_ids.split(','))).exists()._pi_self_verify(self.reason, self.note)
        return {'type': 'ir.actions.act_window_close'}
