from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def action_archive(self):
        self._hcm_keep_activities()         # inti menghapus kegiatan pribadi dan mengosongkan pemilik sisanya
        return super().action_archive()

    def write(self, vals):
        if 'active' in vals and not vals['active']:
            self._hcm_keep_activities()
        return super().write(vals)

    def _hcm_keep_activities(self):
        """Kegiatan yang belum selesai diteruskan ke atasannya, juga bila akunnya dimatikan tanpa Proses Keluar."""
        leaving = self.filtered('active').sudo()
        Offboarding, Activity = self.env['hcm.offboarding'].sudo(), self.env['mail.activity'].sudo()
        for user in leaving:
            employee = user.employee_ids[:1]
            heir = employee._hcm_superior(without=leaving.employee_ids, with_account=True).user_id if employee else user.browse()
            activities = Activity.search(Offboarding._activity_domain(user)) if heir else Activity
            kept = Offboarding.impact_ids.search_count([('offboarding_id.employee_id', '=', employee.id), ('offboarding_id.state', '=', 'scheduled'), ('key', '=', 'activity'), ('decision', '=', 'keep')]) if activities else 0
            if activities and not kept:
                activities.with_context(mail_activity_quick_update=True).write({'user_id': heir.id})
