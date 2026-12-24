from odoo import models


class OwnerMixin(models.AbstractModel):
    """Mengabari dan mengikutkan penanggung jawab baru, seperti yang sudah berlaku untuk `user_id` pada dokumen lain."""
    _name = 'pi.owner.mixin'
    _description = 'Kabar Penanggung Jawab Baru'

    _owner_field = 'owner_id'

    def write(self, vals):
        """Orang yang sama ditulis ulang bukan pergantian, jadi tidak dikabari lagi."""
        name = self._owner_field
        same = self.filtered(lambda rec: rec[name].id == vals[name]) if vals.get(name) else self.browse()
        if not same:
            return super().write(vals)
        super(OwnerMixin, same.with_context(mail_auto_subscribe_no_notify=True)).write(dict(vals))
        rest = self - same
        return super(OwnerMixin, rest).write(vals) if rest else True

    def _message_auto_subscribe_followers(self, updated_values, default_subtype_ids):
        out = super()._message_auto_subscribe_followers(updated_values, default_subtype_ids)
        owner = self.env['res.users'].sudo().browse(updated_values.get(self._owner_field) or []).exists()
        if owner.active and not owner.share and not owner._is_superuser():
            out.append((owner.partner_id.id, default_subtype_ids, 'clickerp_pi_core.message_owner_assigned' if owner != self.env.user else False))
        return out
