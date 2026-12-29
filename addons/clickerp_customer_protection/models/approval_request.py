from odoo import fields, models
from odoo.exceptions import UserError

MODEL = 'clickerp.customer.transfer'


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('customer_owner', 'Pergantian PJ Pelanggan')], ondelete={'customer_owner': 'cascade'})


class ApprovalRequest(models.Model):
    """Pergantian PJ juga bisa diputuskan dari halaman Persetujuan."""
    _inherit = 'clickerp.approval.request'

    def _owner_transfers(self):
        return self.env[MODEL].sudo().browse(self.filtered(lambda r: r.res_model == MODEL).mapped('res_id')).exists()

    def action_cancel(self):
        transfers = self._owner_transfers()
        if transfers.filtered(lambda t: t.state != 'pending'):
            raise UserError(self.env._('Pergantian PJ ini sudah diputuskan. Ajukan pergantian baru bila perlu.'))
        res = super().action_cancel()
        for transfer in transfers:
            transfer._on_cancelled(transfer.approval_request_id)
        return res

    def action_withdraw(self):
        if self._owner_transfers().filtered(lambda t: t.state != 'pending'):
            raise UserError(self.env._('Keputusan sudah tercatat. Ajukan pergantian baru bila perlu.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._owner_transfers():
            raise UserError(self.env._('Ajukan ulang dari kontak pelanggannya.'))
        return super().action_draft()
