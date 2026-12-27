from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def action_archive(self):
        self._release_approvals()       # sebelum tugas-tugasnya dilepas
        return super().action_archive()

    def write(self, vals):
        if 'active' in vals and not vals['active']:
            self._release_approvals()
        return super().write(vals)

    def _release_approvals(self):
        """Permintaan yang masih menunggu akun yang akan dimatikan diteruskan ke atasannya. Yang sudah diputuskan tetap atas namanya."""
        leaving = self.filtered('active')
        if not leaving:
            return
        lines = self.env['clickerp.approval.approver'].sudo().search([('user_id', 'in', leaving.ids), ('status', 'in', ['new', 'pending']), ('request_id.state', '=', 'pending')])
        for line in lines:
            above = self.env['clickerp.approval.category']._superiors(line.user_id, line.request_id.company_id) - leaving
            line._hand_over(above, self.env._('Akun %s sudah tidak aktif, jadi keputusannya diteruskan ke atasannya.', line.user_id.name))
