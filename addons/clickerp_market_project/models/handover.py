from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .project import MANAGER


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('market_project', 'Proyek Pasar')], ondelete={'market_project': 'cascade'})


class MarketHandover(models.Model):
    """Penggantian PJ proyek. Penemu dan kontribusi lamanya tidak ikut berubah."""
    _name = 'clickerp.market.handover'
    _description = 'Pergantian PJ Proyek'
    _inherit = ['mail.thread', 'pi.sourcing.approvable']
    _order = 'id desc'

    project_id = fields.Many2one('clickerp.market.project', 'Proyek', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='project_id.company_id', store=True)
    old_id = fields.Many2one('res.users', 'PJ Sekarang', readonly=True)
    new_id = fields.Many2one('res.users', 'PJ Baru', required=True, readonly=True)
    reason = fields.Text('Alasan', readonly=True)
    decision_note = fields.Text('Catatan Keputusan')
    state = fields.Selection([('pending', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan')], default='pending', required=True, readonly=True, tracking=True)

    @api.depends('project_id', 'new_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.project_id.sudo().name} → {rec.new_id.sudo().name}'

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Klik “Ganti PJ” di proyeknya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and set(vals) - {'decision_note', 'message_follower_ids', 'message_ids', 'message_main_attachment_id'}:
            raise AccessError(self.env._('Pengajuannya tidak dapat diubah.'))
        return super().write(vals)

    @api.model
    def _start(self, project, new, reason):
        project.check_access('write')
        old = project.sudo().user_id
        if new == old:
            raise UserError(self.env._('%s sudah menjadi PJ-nya.', new.name))
        if new.share or not new.active:
            raise UserError(self.env._('PJ baru harus karyawan yang akunnya aktif.'))
        if self.sudo().search_count([('project_id', '=', project.id), ('state', '=', 'pending')], limit=1):
            raise UserError(self.env._('Pergantian PJ proyek ini masih menunggu keputusan.'))
        rec = internal(self.sudo()).create({'project_id': project.id, 'old_id': old.id, 'new_id': new.id, 'reason': reason, 'submitter_id': self.env.uid})
        free = self.env['clickerp.market.rule']._for(project.company_id).pj_change == 'free'
        if free or self.env.user.has_group(MANAGER) and self.env.user not in old | new:
            rec._run(self.env.user)
        else:
            rec.with_env(self.env)._submit_approval()
        return rec.with_env(self.env)

    def _approval_group(self):
        return MANAGER

    def _approval_category(self):
        return 'clickerp_market_project.category_handover'

    def _approval_pending_state(self):
        return 'pending'

    def _submit_approval(self, only=None):
        able = self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids) - (self.old_id | self.new_id | self.env.user)
        return super()._submit_approval(only=able)

    def _on_approved(self, request, actor):
        if actor in self.old_id | self.new_id:
            raise UserError(self.env._('Anda PJ lama atau calon PJ-nya, jadi keputusannya diambil orang lain.'))
        if self.project_id.user_id != self.old_id:
            raise UserError(self.env._('PJ proyek ini sudah berganti sejak diajukan.'))
        self._run(actor, request)

    def _run(self, actor, request=None):
        rec = internal(self.sudo())
        rec.write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
        rec.project_id.with_context(ownership_reason=rec.reason).write({'user_id': rec.new_id.id, 'member_ids': [(4, rec.old_id.id)]})
        self.env['pi.decision']._log('market_project', rec, 'approved', self.env._('PJ proyek %(p)s: %(a)s → %(b)s', p=rec.project_id.name, a=rec.old_id.name, b=rec.new_id.name), reason=rec.reason, approval=request, user=actor)
        rec.project_id.message_post(body=self.env._('PJ proyek sekarang %(b)s, menggantikan %(a)s. Penemunya tetap %(f)s.', a=rec.old_id.name, b=rec.new_id.name, f=rec.project_id.first_touch_user_id.name or '-'),
                                    partner_ids=((rec.old_id | rec.new_id | rec.submitter_id) - actor).partner_id.ids)

    def _on_refused(self, request, actor):
        internal(self).write({'state': 'rejected', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
        self.project_id.message_post(body=self.env._('Pergantian PJ ke %(b)s ditolak %(u)s.', b=self.new_id.name, u=actor.name), partner_ids=self.submitter_id.partner_id.ids)

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def _market_handovers(self):
        return self.env['clickerp.market.handover'].sudo().browse(self.filtered(lambda r: r.res_model == 'clickerp.market.handover').mapped('res_id')).exists()

    def action_withdraw(self):
        if self._market_handovers().filtered(lambda h: h.state != 'pending'):
            raise UserError(self.env._('Pergantian PJ ini sudah diputuskan. Ajukan yang baru bila perlu.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._market_handovers():
            raise UserError(self.env._('Ajukan ulang lewat “Ganti PJ” di proyeknya.'))
        return super().action_draft()

    def action_cancel(self):
        rows = self._market_handovers()
        if rows.filtered(lambda h: h.state != 'pending'):
            raise UserError(self.env._('Pergantian PJ ini sudah diputuskan.'))
        res = super().action_cancel()
        for row in rows:
            row._on_cancelled(row.approval_request_id)
        return res
