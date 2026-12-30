"""Pola persetujuan bersama untuk objek Sourcing (pemasok, analisis biaya): memakai mesin `clickerp_approvals`,
persetujuan paksa tidak berlaku, dan setiap keputusan dicatat di `pi.decision`. Pemohon tidak boleh menjadi penyetuju, kecuali modelnya
mengizinkan lewat `_approval_allow_self` dan ia tidak punya atasan yang berhak memutuskan."""
from odoo import api, fields, models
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

    def _approval_cancellable_states(self):
        """Status yang ikut gugur bila permintaan persetujuannya dibatalkan."""
        return (self._approval_pending_state(),)

    def _approval_allow_self(self):
        """True: pemohon yang memang anggota grup penyetuju boleh memutuskan pengajuannya sendiri, selama tidak ada `_approval_superior`."""
        return False

    @api.model
    def _approval_superior(self, user, company):
        """Yang memutuskan pengajuan seorang penyetuju: atasan terdekatnya yang juga anggota grup. Kosong bila `user` bukan penyetuju atau
        tidak punya atasan seperti itu. Atasan di luar grup dilewati karena tidak berhak melihat biaya."""
        group, none = self._approval_group(), self.env['res.users']
        if not self._approval_allow_self() or not user.sudo().has_group(group):
            return none
        return self.env['clickerp.approval.category']._superiors(user, company).filtered(lambda u: u.has_group(group))[:1]

    def _approval_missing_approver_message(self):
        name = self.env.ref(self._approval_group()).name
        if self._approval_allow_self():
            return self.env._('Belum ada penyetuju. Berikan peran "%s" kepada orang yang ditunjuk di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.', name)
        return self.env._('Belum ada penyetuju selain Anda. Tambahkan pengguna ke peran "%s" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.', name)

    def _on_approved(self, request, actor):
        raise NotImplementedError

    def _on_refused(self, request, actor):
        raise NotImplementedError

    def _on_cancelled(self, request):
        raise NotImplementedError

    # --- alur
    def _submit_approval(self, only=None):
        """Buat permintaan persetujuan; penyetuju = anggota grup selain pemohon (satu persetujuan cukup). `only`: batasi ke pengguna ini."""
        self.ensure_one()
        rec, allow_self = self, self._approval_allow_self()
        approvers = self.env.ref(rec._approval_group()).sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and (allow_self or u.id != self.env.uid) and rec.company_id in u.company_ids)
        superior = rec._approval_superior(self.env.user, rec.company_id)
        if superior:
            if only is not None and superior not in only:
                raise UserError(self.env._('Pengajuan Anda diputuskan atasan Anda, %s. Ajukan tanpa menyetujuinya sendiri.', superior.name))
            approvers = superior
        elif only is not None:
            approvers &= only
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
        """Dipanggil mesin persetujuan. Sah hanya bila diputuskan anggota grup (bukan pemohon, kecuali modelnya mengizinkan)."""
        rec = self.sudo()
        if rec.state != rec._approval_pending_state() or rec.approval_request_id != request.sudo():
            return
        actor = self.env.user
        if state == 'approved':
            superior = rec._approval_superior(actor, rec.company_id) if actor == rec.submitter_id else None
            if superior:
                raise UserError(self.env._('Pengajuan Anda diputuskan atasan Anda, %s.', superior.name))
            approved_users = request.sudo().approver_ids.filtered(lambda a: a.status == 'approved').user_id
            own = actor == rec.submitter_id and not rec._approval_allow_self()
            if request.forced or not actor.has_group(rec._approval_group()) or own or actor not in approved_users:
                name = self.env.ref(rec._approval_group()).name
                raise UserError(
                    self.env._('Persetujuan ini hanya sah bila diputuskan oleh pemegang peran "%s". Persetujuan paksa tidak berlaku.', name) if rec._approval_allow_self() else
                    self.env._('Persetujuan ini hanya sah bila diputuskan oleh anggota "%s" yang bukan pemohon. Persetujuan paksa tidak berlaku.', name))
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
            if request.res_model in ('pi.supplier.profile', 'pi.cost.analysis', 'pi.supplier.exception'):
                rec = self.env[request.res_model].sudo().browse(request.res_id).exists()
                if rec and rec.state in rec._approval_cancellable_states() and rec.approval_request_id == request:
                    rec._on_cancelled(request)
        return res
