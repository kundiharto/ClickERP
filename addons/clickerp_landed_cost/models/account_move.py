from odoo import api, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.depends('state', 'company_id.landed_cost_active', 'line_ids.is_landed_costs_line', 'landed_costs_ids')
    def _compute_landed_costs_visible(self):
        """Tombolnya baru berguna setelah tagihannya diposting dan perusahaannya mengaktifkan biaya impor."""
        super()._compute_landed_costs_visible()
        for move in self.filtered('landed_costs_visible'):
            move.landed_costs_visible = move.state == 'posted' and move.company_id.sudo().landed_cost_active

    def button_create_landed_costs(self):
        """Tombol bawaan di tagihan: setiap baris langsung menunjuk sumbernya, sehingga tidak bisa dibagi lagi di tempat lain."""
        sources = self.line_ids.filtered('is_landed_costs_line')
        action = super().button_create_landed_costs()
        for line, source in zip(self.env['stock.landed.cost'].browse(action['res_id']).cost_lines, sources, strict=True):
            line.source_line_id = source
        return action

    def button_draft(self):
        used = self.line_ids.sudo()._landed_cost_lines().filtered(lambda line: line.cost_id.state == 'done')[:1]
        if used:
            raise UserError(self.env._('%(bill)s sudah masuk ke nilai stok lewat %(cost)s. Batalkan pembagiannya dulu.',
                                       bill=used.source_line_id.move_id.name, cost=used.cost_id.name))
        return super().button_draft()


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    landed_cost_used = fields.Boolean('Sudah Dibagi ke Stok', compute='_compute_landed_cost_used', search='_search_landed_cost_used', compute_sudo=True)

    def _landed_cost_lines(self):
        """Baris biaya impor yang masih memakai baris jurnal ini."""
        return self.env['stock.landed.cost.lines'].sudo().search([
            ('source_line_id', 'in', self.ids), ('cost_id.state', '!=', 'cancel'), ('cost_id.reversed_by_id', '=', False)])

    def _compute_landed_cost_used(self):
        used = self._landed_cost_lines().source_line_id
        for line in self:
            line.landed_cost_used = line in used

    @api.model
    def _search_landed_cost_used(self, operator, value):
        if operator != 'in':
            return NotImplemented
        lines = self.env['stock.landed.cost.lines'].sudo().search([
            ('source_line_id', '!=', False), ('cost_id.state', '!=', 'cancel'), ('cost_id.reversed_by_id', '=', False)])
        return [('id', 'in' if True in value else 'not in', lines.source_line_id.ids)]
