from odoo import api, fields, models


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    version = fields.Integer('Versi', default=1, copy=False)
    previous_bom_id = fields.Many2one('mrp.bom', 'BoM Sebelumnya', copy=False, ondelete='set null')
    eco_ids = fields.One2many('clickerp.eco', 'bom_id', 'ECO')
    eco_count = fields.Integer(compute='_compute_eco_count')
    eco_locked = fields.Boolean(compute='_compute_eco_count', help='Ada ECO aktif pada BoM ini.')

    @api.depends('eco_ids.state')
    def _compute_eco_count(self):
        for bom in self:
            bom.eco_count = len(bom.eco_ids)
            bom.eco_locked = any(e.state in ('draft', 'progress') for e in bom.eco_ids)

    def action_view_ecos(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perubahan Teknik'), 'res_model': 'clickerp.eco',
                'view_mode': 'list,kanban,form', 'domain': [('bom_id', '=', self.id)],
                'context': {'default_bom_id': self.id, 'default_product_tmpl_id': self.product_tmpl_id.id}}

    def action_new_eco(self):
        self.ensure_one()
        eco = self.env['clickerp.eco'].create({
            'title': self.env._('Revisi %s', self.display_name), 'bom_id': self.id,
            'product_tmpl_id': self.product_tmpl_id.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.eco', 'res_id': eco.id,
                'view_mode': 'form', 'target': 'current'}
