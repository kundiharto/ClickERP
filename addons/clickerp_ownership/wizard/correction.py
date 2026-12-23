from odoo import api, fields, models
from odoo.exceptions import UserError


class OwnershipCorrection(models.TransientModel):
    _name = 'clickerp.ownership.correction'
    _description = 'Koreksi Atribusi'

    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    has_source = fields.Boolean(compute='_compute_current')
    target = fields.Selection([('first_touch', 'Pencatat Pertama'), ('lead_source', 'Sumber Lead')], 'Yang Dikoreksi', required=True, default='first_touch')
    current_value = fields.Char('Nilai Sekarang', compute='_compute_current')
    new_user_id = fields.Many2one('res.users', 'Pencatat Pertama yang Benar', domain=[('share', '=', False)])
    new_source_id = fields.Many2one('utm.source', 'Sumber Lead yang Benar')
    reason = fields.Char('Alasan', required=True)

    def _record(self):
        self.ensure_one()
        if self.res_model not in self.env or not isinstance(self.env[self.res_model], self.env.registry['clickerp.ownership.mixin']) or self.env[self.res_model]._abstract:
            raise UserError(self.env._('Dokumen ini tidak memiliki riwayat penanggung jawab.'))
        record = self.env[self.res_model].browse(self.res_id).exists()
        if not record:
            raise UserError(self.env._('Dokumen sudah tidak ada.'))
        record.check_access('write')
        return record

    @api.depends('target', 'res_model', 'res_id')
    def _compute_current(self):
        for rec in self:
            record = rec._record()
            source = record._ownership_source_field
            rec.has_source = bool(source)
            value = record.first_touch_user_id if rec.target == 'first_touch' or not source else record[source]
            rec.current_value = value.display_name or self.env._('kosong')

    def action_confirm(self):
        self.ensure_one()
        record = self._record()
        if self.target == 'lead_source':
            if not record._ownership_source_field:
                raise UserError(self.env._('Dokumen ini tidak memiliki sumber lead.'))
            if not self.new_source_id:
                raise UserError(self.env._('Pilih sumber lead yang benar.'))
            vals = {record._ownership_source_field: self.new_source_id.id}
        else:
            if not self.new_user_id:
                raise UserError(self.env._('Pilih pencatat pertama yang benar.'))
            vals = {'first_touch_user_id': self.new_user_id.id}
        before = self.current_value
        record._ownership_correct(vals, self.reason)
        label = dict(self._fields['target']._description_selection(self.env))[self.target]
        record.message_post(body=self.env._('Koreksi %(field)s: %(old)s → %(new)s. Alasan: %(reason)s', field=label, old=before,
                                            new=(self.new_source_id if self.target == 'lead_source' else self.new_user_id).display_name, reason=self.reason))
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
