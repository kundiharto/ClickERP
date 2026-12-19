import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError

from .report_engine import clean_report, run_report, to_csv


class StudioReport(models.Model):
    _name = 'clickerp.studio.report'
    _description = 'Laporan Studio'
    _order = 'id desc'

    name = fields.Char('Nama', required=True)
    user_id = fields.Many2one('res.users', 'Pemilik', required=True, index=True, ondelete='cascade',
                              default=lambda self: self.env.uid, readonly=True)
    definition = fields.Json(required=True)
    definition_text = fields.Text(compute='_compute_definition_text', string='Definisi')
    model_name = fields.Char(compute='_compute_model_name', string='Model')

    @api.depends('definition')
    def _compute_definition_text(self):
        for r in self:
            r.definition_text = json.dumps(r.definition or {}, ensure_ascii=False, indent=2)

    @api.depends('definition')
    def _compute_model_name(self):
        for r in self:
            r.model_name = (r.definition or {}).get('model', '')

    @api.constrains('definition')
    def _check_definition(self):
        for r in self:
            try:
                clean_report(self.env(user=r.user_id), r.definition)
            except ToolError as exc:
                raise ValidationError(f'Definisi laporan tidak valid: {exc}') from exc

    @api.model
    def create_from_definition(self, definition):
        clean = clean_report(self.env, definition)
        return self.create({'name': clean['name'], 'definition': clean})

    def _check_owner(self):
        self.ensure_one()
        if self.user_id != self.env.user:
            raise AccessError('Laporan ini milik pengguna lain.')

    def run(self):
        """Jalankan laporan dengan hak pengguna yang membukanya (selalu divalidasi ulang)."""
        self._check_owner()
        try:
            clean = clean_report(self.env, self.definition)
            result = run_report(self.env, clean)
        except ToolError as exc:
            raise ValidationError(str(exc)) from exc
        return {'id': self.id, 'name': self.name, 'model': clean['model'], 'chart_type': clean['chart'], **result}

    def export_csv(self):
        return to_csv(self.run())

    def action_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_studio.report_viewer', 'name': self.name,
                'context': {'report_id': self.id}}
