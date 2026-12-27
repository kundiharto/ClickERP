from odoo import api, fields, models

STANDARD = "[('needs_calibration', '=', True)]"


class QualityPoint(models.Model):
    _inherit = 'clickerp.quality.point'

    standard_id = fields.Many2one('maintenance.equipment', 'Alat Standar', domain=STANDARD, ondelete='set null', help='Alat acuan yang biasa dipakai. Terisi sendiri di setiap pemeriksaan.')


class QualityIntegrationMixin(models.AbstractModel):
    _inherit = 'clickerp.quality.mixin'

    def _quality_check_vals(self, point, product, **extra):
        return {'standard_id': point.standard_id.id, **super()._quality_check_vals(point, product, **extra)}


class QualityCheck(models.Model):
    _inherit = 'clickerp.quality.check'

    standard_id = fields.Many2one('maintenance.equipment', 'Alat Standar', domain=STANDARD, ondelete='restrict', tracking=True, help='Alat acuan yang dipakai untuk menguji.')
    standard_warning = fields.Char(compute='_compute_standard_warning', compute_sudo=True)
    standard_note = fields.Char('Status Alat Saat Diuji', readonly=True, copy=False, help='Peringatan yang berlaku saat hasilnya dicatat.')

    @api.depends('standard_id.calibration_due', 'standard_id.needs_calibration', 'quality_state', 'standard_note')
    def _compute_standard_warning(self):
        for rec in self:
            rec.standard_warning = rec.standard_note if rec.quality_state != 'none' else rec.standard_id and rec.standard_id._calibration_warning()

    def write(self, vals):
        """Keadaan alat dicatat bersama hasilnya, supaya kalibrasi sesudahnya tidak mengubah riwayat."""
        result = super().write(vals)
        if 'quality_state' in vals:
            for rec in self.sudo().filtered('standard_id'):
                note = rec.standard_id._calibration_warning() if rec.quality_state != 'none' else False
                if rec.standard_note != note:
                    rec.standard_note = note
        return result
