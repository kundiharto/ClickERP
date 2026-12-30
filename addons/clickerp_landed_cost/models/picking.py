from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import settings_error

STATES = [('needed', 'Perlu diisi'), ('draft', 'Menunggu Akuntan'), ('done', 'Sudah dibagi')]


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    landed_cost_ids = fields.Many2many('stock.landed.cost', string='Dokumen Biaya Impor', compute='_compute_landed_cost_state', compute_sudo=True)
    landed_cost_state = fields.Selection(STATES, 'Biaya Impor', compute='_compute_landed_cost_state', search='_search_landed_cost_state', compute_sudo=True)

    @api.model
    def _landed_cost_needed_domain(self):
        """Penerimaan dari pemasok di luar negeri, sejak fiturnya diaktifkan."""
        companies = self.env['res.company'].sudo().search([('landed_cost_active', '=', True)])
        domains = [[('company_id', '=', company.id), ('state', '=', 'done'), ('picking_type_code', '=', 'incoming'), ('location_id.usage', '=', 'supplier'),
                    ('date_done', '>=', company.landed_cost_since or fields.Date.context_today(self)),
                    ('partner_id.commercial_partner_id.country_id', '!=', False), ('partner_id.commercial_partner_id.country_id', '!=', company.country_id.id)]
                   for company in companies]
        return fields.Domain.OR(domains) if domains else fields.Domain.FALSE

    def _compute_landed_cost_state(self):
        costs = self.env['stock.landed.cost'].search([('picking_ids', 'in', self.ids), ('state', '!=', 'cancel'), ('reversal_of_id', '=', False), ('reversed_by_id', '=', False)])
        needed = self.filtered_domain(self._landed_cost_needed_domain())
        for picking in self:
            own = costs.filtered(lambda cost: picking in cost.picking_ids)
            picking.landed_cost_ids = own
            picking.landed_cost_state = ('draft' if 'draft' in own.mapped('state') else 'done') if own else 'needed' if picking in needed else False

    def _search_landed_cost_state(self, operator, value):
        if operator != 'in':
            return NotImplemented
        costs = self.env['stock.landed.cost'].sudo().search([('state', '!=', 'cancel'), ('reversal_of_id', '=', False), ('reversed_by_id', '=', False)])
        draft = costs.filtered(lambda cost: cost.state == 'draft').picking_ids
        domains = {'needed': self._landed_cost_needed_domain() & fields.Domain('id', 'not in', costs.picking_ids.ids), 'draft': fields.Domain('id', 'in', draft.ids),
                   'done': fields.Domain('id', 'in', (costs.picking_ids - draft).ids)}
        found = [domain for state, domain in domains.items() if state in value]
        if False in value:
            found.append(~fields.Domain.OR(domains.values()))
        return fields.Domain.OR(found)

    def action_landed_cost(self):
        """Buka biaya impor penerimaan ini, atau buat drafnya dengan perkiraan dari Analisis Biaya. Beberapa penerimaan sekaligus mendapat satu dokumen."""
        self.company_id.ensure_one()
        cost = self.landed_cost_ids.sorted(lambda c: (c.state != 'draft', -c.id))[:1]
        if not cost:
            if not self.company_id.landed_cost_active:
                raise settings_error(self.env, self.env._('Biaya impor ke nilai stok belum diaktifkan. Aktifkan di Pengaturan ▸ Inventaris setelah bagian keuangan menyetujuinya.'),
                                     'stock', button=self.env._('Buka Pengaturan'))
            if any(picking.state != 'done' or picking.picking_type_code != 'incoming' for picking in self):
                raise UserError(self.env._('Biaya impor diisi setelah penerimaannya divalidasi.'))
            cost = self.env['stock.landed.cost'].with_company(self.company_id).create({'company_id': self.company_id.id, 'picking_ids': [Command.set(self.ids)]})
            cost.cost_lines = [Command.create(vals) for vals in cost._estimated_lines()]
        return {'type': 'ir.actions.act_window', 'name': self.env._('Biaya Impor'), 'res_model': 'stock.landed.cost', 'res_id': cost.id, 'view_mode': 'form', 'views': [(False, 'form')]}
