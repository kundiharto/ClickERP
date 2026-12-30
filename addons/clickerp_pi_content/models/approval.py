"""Persetujuan publikasi lewat mesin `clickerp_approvals`: penulis ≠ penyetuju, persetujuan paksa tidak berlaku."""
from odoo import api, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

MANAGER = 'clickerp_pi_content.group_pi_content_manager'
CATEGORY = 'clickerp_pi_content.pi_category_content'


class ContentApproval(models.AbstractModel):
    _name = 'pi.content.approval'
    _description = 'Layanan Persetujuan Konten'

    @api.model
    def submit(self, record, excluded_users):
        company = record.company_id or self.env.company
        excluded = set(excluded_users.ids) | {self.env.uid}
        approvers = self.env.ref(MANAGER).sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and u.id not in excluded and company in u.company_ids)
        if not approvers:
            raise guide_error(self.env, self.env._('Belum ada Manajer Konten selain penulis dan pengaju. Tambahkan pengguna ke peran '
                                       '"PI — Manajer Konten & Web" di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'))
        request = self.env['clickerp.approval.request'].sudo().create({
            'category_id': self.env.ref(CATEGORY).id, 'name': self.env._('Persetujuan publikasi: %s', record.display_name),
            'request_owner_id': self.env.uid, 'res_model': record._name, 'res_id': record.id, 'reference': record.display_name,
            'company_id': company.id, 'approver_ids': [(0, 0, {'user_id': u.id}) for u in approvers]})
        request.action_confirm()
        return request

    @api.model
    def check_decision(self, request, state, forbidden_users):
        if state != 'approved':
            return
        actor = self.env.user
        approved = request.sudo().approver_ids.filtered(lambda a: a.status == 'approved').user_id
        if request.forced or not actor.has_group(MANAGER) or actor in forbidden_users or actor not in approved:
            raise UserError(self.env._('Konten hanya sah disetujui oleh Manajer Konten yang bukan penulis atau pengaju. Persetujuan paksa tidak berlaku.'))


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def action_cancel(self):
        res = super().action_cancel()
        for request in self.filtered(lambda r: r.res_model == 'pi.content.version'):
            version = self.env['pi.content.version'].sudo().browse(request.res_id).exists()
            if version:
                version._on_approval_cancelled(request)
        return res
