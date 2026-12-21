"""Pola persetujuan bersama untuk objek Sourcing (pemasok, analisis biaya): memakai mesin `clickerp_approvals`,
pemohon tidak boleh menjadi penyetuju, persetujuan paksa tidak berlaku, dan setiap keputusan dicatat di `pi.decision`."""
from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.util import internal


class ApprovableMixin(models.AbstractModel):
    _name = 'pi.sourcing.approvable'
    _description = 'Pola Persetujuan Sourcing'

    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False, ondelete='restrict')
    submitter_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)

    # --- titik penyesuaian per model
    def _approval_group(self):
        """Grup (xmlid) yang boleh menyetujui."""
        raise NotImplementedError

    def _approval_category(self):
        """xmlid kategori persetujuan."""
        raise NotImplementedError

    def _approval_amount(self):
        return 0.0

    def _approval_pending_state(self):
        return 'in_review'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada penyetuju selain Anda. Minta Administrator menambahkan pengguna ke peran "%s".',
                          self.env.ref(self._approval_group()).name)

    def _on_approved(self, request, actor):
        raise NotImplementedError

    def _on_refused(self, request, actor):
        raise NotImplementedError

    def _on_cancelled(self, request):
        raise NotImplementedError

    # --- alur
    def _submit_approval(self):
        """Buat permintaan persetujuan; penyetuju = anggota grup selain pemohon (satu persetujuan cukup)."""
        self.ensure_one()
        rec = self
        approvers = self.env.ref(rec._approval_group()).sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and u.id != self.env.uid and rec.company_id in u.company_ids)
        if not approvers:
            raise UserError(rec._approval_missing_approver_message())
        request = self.env['clickerp.approval.request'].sudo().create({
            'category_id': self.env.ref(rec._approval_category()).id, 'name': '%s: %s' % (rec._description, rec.display_name),
            'request_owner_id': self.env.uid, 'res_model': rec._name, 'res_id': rec.id, 'amount': rec._approval_amount(),
            'reference': rec.display_name, 'company_id': rec.company_id.id,
            'approver_ids': [(0, 0, {'user_id': u.id}) for u in approvers]})
        request.action_confirm()
        internal(rec.sudo()).write({'state': rec._approval_pending_state(), 'approval_request_id': request.id,
                                    'submitter_id': self.env.uid})
        return request

    def _clickerp_on_approval(self, request, state):
        """Dipanggil mesin persetujuan. Sah hanya bila diputuskan anggota grup yang bukan pemohon."""
        rec = self.sudo()
        if rec.state != rec._approval_pending_state() or rec.approval_request_id != request.sudo():
            return
        actor = self.env.user
        if state == 'approved':
            approved_users = request.sudo().approver_ids.filtered(lambda a: a.status == 'approved').user_id
            if request.forced or not actor.has_group(rec._approval_group()) or actor == rec.submitter_id or actor not in approved_users:
                raise UserError(self.env._('Persetujuan ini hanya sah bila diputuskan oleh anggota "%s" yang bukan pemohon. '
                                           'Persetujuan paksa tidak berlaku.', self.env.ref(rec._approval_group()).name))
            internal(rec).write({'approved_by': actor.id, 'approved_at': self.env.cr.now()})
            rec._on_approved(request, actor)
        else:
            rec._on_refused(request, actor)

    def action_open_approval(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.approval.request', 'res_id': self.approval_request_id.id,
                'view_mode': 'form'}


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def action_cancel(self):
        """Permintaan dibatalkan → objek Sourcing kembali ke status sebelum diajukan (tidak tertahan)."""
        res = super().action_cancel()
        for request in self:
            if request.res_model in ('pi.supplier.profile', 'pi.cost.analysis'):
                rec = self.env[request.res_model].sudo().browse(request.res_id).exists()
                if rec and rec.state == rec._approval_pending_state() and rec.approval_request_id == request:
                    rec._on_cancelled(request)
        return res
