from odoo import api, fields, models

TEAM_MODELS = ('hr.leave', 'hr.overtime.request', 'hcm.attendance.correction')


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    hcm_for_user_id = fields.Many2one('res.users', 'Mewakili', readonly=True, copy=False, index='btree_not_null', ondelete='set null')


class ApprovalDelegation(models.Model):
    _inherit = 'clickerp.approval.delegation'

    def _sync_lines(self):
        """Selain permintaan persetujuan, tugas memutuskan cuti, lembur, dan koreksi absen bawahan ikut berpindah selama penggantian."""
        res = super()._sync_lines()
        Activity, todo = self.env['mail.activity'].sudo(), [('res_model', 'in', TEAM_MODELS), ('active', '=', True)]
        for rec in self.sudo():
            person = self._resolve(rec.user_id)[0]
            moved = Activity.search(todo + [('hcm_for_user_id', '=', rec.user_id.id), ('user_id', '!=', person.id)])
            moved.write({'user_id': person.id, 'hcm_for_user_id': rec.user_id.id if person != rec.user_id else False})
            if person != rec.user_id:
                Activity.search(todo + [('user_id', '=', rec.user_id.id), ('hcm_for_user_id', '=', False)]).write({'user_id': person.id, 'hcm_for_user_id': rec.user_id.id})
        return res


class HrOvertimeRequest(models.Model):
    _inherit = 'hr.overtime.request'

    hcm_acting = fields.Boolean(compute='_compute_hcm_acting', search='_search_hcm_acting')

    @api.depends_context('uid')
    def _compute_hcm_acting(self):
        acting = self.env['clickerp.approval.delegation']._acting_for(self.env.user)
        for rec in self:
            rec.hcm_acting = rec.sudo().approver_id in acting

    def _search_hcm_acting(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domain = fields.Domain('approver_id', 'in', self.env['clickerp.approval.delegation']._acting_for(self.env.user).ids)
        return domain if True in value else ~domain

    @api.depends_context('uid')
    @api.depends('employee_id', 'approver_id', 'state')
    def _compute_can_approve(self):
        super()._compute_can_approve()
        for rec in self.filtered(lambda r: not r.can_approve and r.state in ('draft', 'submitted') and r.hcm_acting):
            rec.can_approve = rec.employee_id.sudo().user_id != self.env.user
