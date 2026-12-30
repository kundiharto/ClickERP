"""Persetujuan kreatif lewat mesin `clickerp_approvals`: pembuat ≠ penyetuju, persetujuan paksa tidak berlaku (Workflow §3)."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import internal

MANAGER = 'clickerp_pi_creative.group_pi_creative_manager'
CATEGORY = 'clickerp_pi_creative.pi_category_creative'


class CreativeApproval(models.AbstractModel):
    _name = 'pi.creative.approval'
    _description = 'Layanan Persetujuan Kreatif'

    @api.model
    def submit(self, record, excluded_users):
        """Buat permintaan persetujuan untuk `record`; penyetuju = Manajer Kreatif yang bukan pembuat/pemohon."""
        company = record.company_id if 'company_id' in record._fields and record.company_id else self.env.company
        excluded = set(excluded_users.ids) | {self.env.uid}
        approvers = self.env.ref(MANAGER).sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and u.id not in excluded and company in u.company_ids)
        if not approvers:
            raise guide_error(self.env, self.env._('Belum ada Manajer Kreatif selain pembuat dan pemohon. Tambahkan pengguna ke peran '
                                       '"PI — Manajer Kreatif (Markom)" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'))
        request = self.env['clickerp.approval.request'].sudo().create({
            'category_id': self.env.ref(CATEGORY).id, 'name': self.env._('Persetujuan kreatif: %s', record.display_name),
            'request_owner_id': self.env.uid, 'res_model': record._name, 'res_id': record.id, 'reference': record.display_name,
            'company_id': company.id, 'approver_ids': [(0, 0, {'user_id': u.id}) for u in approvers]})
        request.action_confirm()
        return request

    @api.model
    def valid_decision(self, request, state, forbidden_users):
        """Keputusan setuju sah hanya bila dibuat Manajer Kreatif yang ikut daftar penyetuju, bukan pembuat, dan bukan paksaan."""
        if state != 'approved':
            return True
        actor = self.env.user
        approved_users = request.sudo().approver_ids.filtered(lambda a: a.status == 'approved').user_id
        if request.forced or not actor.has_group(MANAGER) or actor in forbidden_users or actor not in approved_users:
            raise UserError(self.env._('Hasil kreatif hanya sah disetujui oleh Manajer Kreatif yang bukan pembuat atau pemohon. '
                                       'Persetujuan paksa tidak berlaku.'))
        return True


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def action_cancel(self):
        """Permintaan persetujuan dibatalkan → objek kreatif kembali dapat dikerjakan (tidak tertahan di "Review")."""
        res = super().action_cancel()
        for request in self.filtered(lambda r: r.res_model in ('pi.creative.request', 'clickerp.documents.document', 'pi.catalog')):
            rec = self.env[request.res_model].sudo().browse(request.res_id).exists()
            if rec and hasattr(rec, '_creative_on_cancelled'):
                rec._creative_on_cancelled(request)
        return res
