"""Titik sambung ke inti: jenis keputusan baru, R15 opsional untuk spesifikasi inti, dan kait masa berlaku dokumen."""
from odoo import fields, models


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('spec_change', 'Revisi Spesifikasi'), ('spec_verify', 'Verifikasi Spesifikasi')],
                                     ondelete={'spec_change': 'cascade', 'spec_verify': 'cascade'})


class CommercialService(models.AbstractModel):
    _inherit = 'pi.commercial.service'

    def _check_dossier_minimum(self, add, template):
        """Bila parameter `clickerp_pi.dossier_enforce_core_specs` hidup, spesifikasi inti yang belum terisi menjadi alasan R15.
        Bawaan mati (DK-23: peluncuran bertahap) supaya produk lama tidak mendadak berstatus bersyarat."""
        super()._check_dossier_minimum(add, template)
        if not self.env['ir.config_parameter'].sudo().get_bool('clickerp_pi.dossier_enforce_core_specs'):
            return
        core = self.env['pi.spec.attribute']._applicable(template).filtered('required')
        todo = core - template.sudo().pi_spec_ids.filtered('filled').attribute_id
        if todo:
            add('R15', 'Spesifikasi inti belum lengkap: %s.' % ', '.join(todo.mapped('name')))


class Validity(models.Model):
    _inherit = 'pi.validity'

    def _pi_dossier_touch(self):
        self.sudo().filtered(lambda v: v.target_model == 'clickerp.documents.document').product_tmpl_id._pi_dossier_refresh()

    def create(self, vals_list):
        records = super().create(vals_list)
        records._pi_dossier_touch()
        return records

    def write(self, vals):
        res = super().write(vals)
        self._pi_dossier_touch()
        return res
