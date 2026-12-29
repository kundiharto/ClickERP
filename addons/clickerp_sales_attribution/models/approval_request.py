from odoo import fields, models
from odoo.exceptions import UserError

MODEL = 'clickerp.attribution'


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('attribution', 'Pembagian Kontribusi Penjualan')], ondelete={'attribution': 'cascade'})


class ApprovalRequest(models.Model):
    """Pembagian kontribusi juga bisa diputuskan dari halaman Persetujuan."""
    _inherit = 'clickerp.approval.request'

    def _attributions(self):
        return self.env[MODEL].sudo().browse(self.filtered(lambda r: r.res_model == MODEL).mapped('res_id')).exists()

    def action_cancel(self):
        found = self._attributions()
        if found.filtered(lambda a: a.state in ('approved', 'rejected') and a.approval_request_id in self):
            raise UserError(self.env._('Pembagian ini sudah diputuskan. Minta tinjau ulang dari catatan kontribusinya.'))
        res = super().action_cancel()
        for rec in found.filtered(lambda a: a.state == 'pending' and a.approval_request_id in self):      # permintaan lama tidak menyentuh yang baru
            rec._on_cancelled(rec.approval_request_id)
        return res

    def action_withdraw(self):
        if self._attributions().filtered(lambda a: a.state != 'pending' or a.approval_request_id not in self):
            raise UserError(self.env._('Keputusan sudah tercatat. Minta tinjau ulang dari catatan kontribusinya.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._attributions():
            raise UserError(self.env._('Ajukan ulang dari catatan kontribusinya.'))
        return super().action_draft()
