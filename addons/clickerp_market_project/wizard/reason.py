from odoo import fields, models
from odoo.exceptions import UserError


class MarketReason(models.TransientModel):
    """Satu jendela untuk tindakan yang perlu alasan."""
    _name = 'clickerp.market.reason'
    _description = 'Alasan'

    project_id = fields.Many2one('clickerp.market.project', required=True)
    kind = fields.Selection([('cancelled', 'Batal'), ('dormant', 'Tidur'), ('owner', 'Ganti PJ')], required=True)
    new_owner_id = fields.Many2one('res.users', 'PJ Baru', domain="[('share', '=', False)]")
    reason = fields.Char('Alasan', required=True)

    def action_confirm(self):
        self.ensure_one()
        project, reason = self.project_id, (self.reason or '').strip()
        project._work()
        if not reason:
            raise UserError(self.env._('Tulis alasannya.'))
        if self.kind == 'owner':
            if not self.new_owner_id:
                raise UserError(self.env._('Pilih PJ barunya.'))
            made = self.env['clickerp.market.handover']._start(project, self.new_owner_id, reason)
            text = self.env._('Pengajuannya dikirim ke Manajer Penjualan.') if made.state == 'pending' else self.env._('PJ proyek sudah berganti.')
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': text, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
        if self.kind == 'dormant':
            if project.stage not in ('registered', 'qualified', 'development', 'procurement'):
                raise UserError(self.env._('Proyek di tahap ini tidak ditidurkan.'))
            project._sleep(self.env._('Ditidurkan %(u)s: %(r)s', u=self.env.user.name, r=reason))
        else:
            project._go('cancelled', self.env._('Dibatalkan: %s', reason))
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
