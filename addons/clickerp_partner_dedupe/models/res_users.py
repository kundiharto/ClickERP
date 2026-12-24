from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def web_save(self, vals, specification, next_id=None):
        """Nomor telepon di formulir Pengguna tersimpan di kontaknya, jadi pemeriksaannya sama dengan formulir Kontak."""
        watched = ['phone'] if vals.get('phone') else []
        before = self.partner_id._dedupe_contact_keys(watched)
        known = self
        result = super().web_save(vals, specification, next_id=next_id)
        if watched and not self.env.context.get('skip_dedupe_check'):
            saved = known or self.browse(result[0]['id'])
            saved.partner_id._dedupe_check_contact_change(before or {saved.partner_id.id: {'phone': False}})
        return result
