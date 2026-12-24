from odoo import api, fields, models


class UnitConverter(models.TransientModel):
    _name = 'pi.unit.converter'
    _description = 'Konversi Satuan'

    value = fields.Float('Nilai', digits=0, default=1.0)
    from_unit_id = fields.Many2one('pi.measurement.unit', 'Dari')
    to_unit_id = fields.Many2one('pi.measurement.unit', 'Ke')
    result = fields.Char('Hasil', compute='_compute_result')
    note = fields.Text('Keterangan', compute='_compute_result')

    @api.depends('value', 'from_unit_id', 'to_unit_id')
    def _compute_result(self):
        for rec in self:
            rec.result = rec.note = False
            if not rec.from_unit_id or not rec.to_unit_id:
                continue
            answer = rec.from_unit_id.convert(rec.value, rec.from_unit_id.id, rec.to_unit_id.id)
            if answer['ok']:
                rec.result = f"{'≈ ' if answer['is_approximate'] else ''}{rec.to_unit_id._format(answer['value'])} {rec.to_unit_id.symbol}"
                rec.note = answer['note'] or False
            else:
                rec.note = answer['reason']
