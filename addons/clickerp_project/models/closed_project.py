from odoo import api, models
from odoo.exceptions import UserError
from odoo.fields import Command

CLOSED = ('followers', 'invited_users')   # hanya anggota tim


class Project(models.Model):
    """Administrator Proyek hanya melihat proyek tertutup yang ia ikuti (security/ir.access.csv).
    Karena itu orang yang membuat atau menutup proyek otomatis menjadi anggotanya; tanpa ini ia terkunci dari proyeknya sendiri."""
    _inherit = 'project.project'

    def _clickerp_must_be_member(self):
        user = self.env.user
        return not self.env.su and user.has_group('project.group_project_manager') and not user.has_group('clickerp_project.group_project_see_all')

    def _clickerp_shut_out(self):
        return self.sudo().filtered(lambda p: p.privacy_visibility in CLOSED and self.env.user not in p.allowed_internal_user_ids).sudo(self.env.su)

    @api.model_create_multi
    def create(self, vals_list):
        if self._clickerp_must_be_member():
            defaults = self.default_get(['privacy_visibility', 'user_id'])
            for vals in vals_list:
                if vals.get('privacy_visibility', defaults.get('privacy_visibility')) in CLOSED:
                    # Daftar yang diisi langsung tidak dihitung ulang, jadi manajer proyeknya ikut dicantumkan di sini.
                    members = {self.env.uid, vals.get('user_id', defaults.get('user_id'))} - {False, None}
                    vals['allowed_internal_user_ids'] = [*(vals.get('allowed_internal_user_ids') or []), *(Command.link(uid) for uid in sorted(members))]
        return super().create(vals_list)

    def write(self, vals):
        check = self._clickerp_must_be_member() and {'privacy_visibility', 'allowed_internal_user_ids'} & set(vals)
        was_open = self.filtered(lambda p: p.privacy_visibility not in CLOSED) if check else self.browse()
        res = super().write(vals)
        if check and (shut_out := self._clickerp_shut_out()):
            if left := shut_out - was_open:
                raise UserError(self.env._(
                    'Proyek “%s” hanya terlihat oleh anggota timnya, jadi Anda tidak bisa mengeluarkan diri sendiri. '
                    'Minta Administrator Proyek lain yang menjadi anggota, atau Administrator ClickERP, untuk melakukannya.', left[0].sudo().name))
            shut_out.sudo().write({'allowed_internal_user_ids': [Command.link(self.env.uid)]})
        return res
