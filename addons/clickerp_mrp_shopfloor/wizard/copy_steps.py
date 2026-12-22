from odoo import api, fields, models
from odoo.exceptions import UserError


class CopySteps(models.TransientModel):
    _name = 'clickerp.mrp.step.copy'
    _description = 'Salin Langkah dari Operasi Lain'

    operation_id = fields.Many2one('mrp.routing.workcenter', 'Operasi Tujuan', required=True, readonly=True)
    source_id = fields.Many2one('mrp.routing.workcenter', 'Salin dari Operasi', required=True,
                                domain="[('step_ids', '!=', False), ('id', '!=', operation_id)]")
    preview = fields.Text('Yang Disalin', compute='_compute_preview')

    def _missing(self):
        """Langkah sumber yang belum ada di tujuan (nama dan jenis sama = sudah ada)."""
        have = {((s.name or '').strip().lower(), s.kind) for s in self.operation_id.step_ids}
        return self.source_id.step_ids.filtered(lambda s: ((s.name or '').strip().lower(), s.kind) not in have)

    @api.depends('source_id', 'operation_id')
    def _compute_preview(self):
        for w in self:
            w.preview = '\n'.join(w._missing().mapped('name')) if w.source_id else False

    def action_copy(self):
        self.ensure_one()
        steps = self._missing()
        if not steps:
            raise UserError(self.env._('Semua langkah dari operasi itu sudah ada di sini.'))
        start = max(self.operation_id.step_ids.mapped('sequence'), default=0)
        for i, step in enumerate(steps, 1):
            step.copy({'name': step.name, 'operation_id': self.operation_id.id, 'sequence': start + i})
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
