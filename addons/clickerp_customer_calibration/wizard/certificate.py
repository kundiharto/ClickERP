from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command


class CertificateWizard(models.TransientModel):
    """Alat yang dikalibrasi laboratorium luar: cukup tanggal, nomor sertifikat, dan berkasnya."""
    _name = 'clickerp.calibration.certificate'
    _description = 'Catat Sertifikat Laboratorium'

    date = fields.Date('Tanggal Kalibrasi', required=True, default=lambda s: s.env.company._clickerp_local_day())
    provider = fields.Char('Laboratorium', required=True)
    line_ids = fields.One2many('clickerp.calibration.certificate.line', 'wizard_id', 'Alat')

    @api.model
    def default_get(self, names):
        vals = super().default_get(names)
        if self.env.context.get('active_model') == 'clickerp.customer.unit' and 'line_ids' in names:
            units = self.env['clickerp.customer.unit'].browse(self.env.context.get('active_ids') or [])
            vals['line_ids'] = [Command.create({'unit_id': u.id, 'serial': u.serial}) for u in units for _i in range(1 if u.serial else max(int(u.qty), 1))]
            last = self.env['clickerp.calibration.result'].search([('kind', '=', 'external')], limit=1, order='id desc')
            vals.setdefault('provider', last.provider)
        return vals

    def action_save(self):
        self.ensure_one()
        lines = self.line_ids
        lines.unit_id.check_access('write')
        if not lines:
            raise UserError(self.env._('Tidak ada alat yang dicatat.'))
        if self.date > self.env.company._clickerp_local_day():
            raise UserError(self.env._('Tanggal kalibrasinya belum terjadi.'))
        if lines.filtered(lambda l: not (l.number or '').strip()):
            raise UserError(self.env._('Isi nomor sertifikat setiap alat. Hapus baris alat yang sertifikatnya belum terbit.'))
        for unit, rows in lines.grouped('unit_id').items():
            singles = unit._singles() if len(rows) > 1 or unit.qty > 1 else unit
            for row, one in zip(rows, singles):
                if row.serial and row.serial.strip() != one.serial:
                    one.serial = row.serial
                result = self.env['clickerp.calibration.result'].sudo().create({
                    'kind': 'external', 'state': 'issued', 'name': row.number.strip(), 'unit_id': one.id, 'partner_id': one.partner_id.id, 'product_id': one.product_id.id, 'serial': one.serial,
                    'company_id': one.company_id.id, 'date': self.date, 'provider': self.provider, 'file': row.file, 'file_name': row.file_name, 'technician_id': False, 'submitted_by_id': self.env.uid})
                result._settle()
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}


class CertificateLine(models.TransientModel):
    _name = 'clickerp.calibration.certificate.line'
    _description = 'Baris Sertifikat'

    wizard_id = fields.Many2one('clickerp.calibration.certificate', required=True, ondelete='cascade')
    unit_id = fields.Many2one('clickerp.customer.unit', 'Alat', required=True)
    serial = fields.Char('Nomor Seri')
    number = fields.Char('Nomor Sertifikat')
    file = fields.Binary('Berkas')
    file_name = fields.Char()
