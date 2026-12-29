from odoo import api, fields, models
from odoo.tools import format_date


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    unit_id = fields.Many2one('clickerp.customer.unit', 'Kartu Alat', compute='_compute_unit_id', store=True, copy=False, index='btree_not_null', compute_sudo=True)

    @api.depends('delivery_line_id', 'serial')
    def _compute_unit_id(self):
        Unit = self.env['clickerp.customer.unit'].sudo().with_context(active_test=False)
        for rec in self:
            units = Unit.search([('move_line_id', '=', rec.sudo().delivery_line_id.id)]) if rec.sudo().delivery_line_id else Unit
            named = units.filtered(lambda u: rec.serial and (u.serial or '').lower() == rec.serial.strip().lower())
            rec.unit_id = named[:1] or (units if len(units) == 1 else False) or (not rec.sudo().delivery_line_id and rec.sudo()._customer_unit()) or False

    def _extended_until(self):
        """Akhir garansi dari kartunya bila pernah diperpanjang."""
        self.ensure_one()
        unit = self.sudo().unit_id
        return unit.warranty_end if 'active' in unit.extension_ids.mapped('state') else False

    @api.depends('unit_id')
    def _compute_warranty(self):
        super()._compute_warranty()
        for rec in self:
            until = rec._extended_until()
            if until and (not rec.warranty_end or until > rec.warranty_end):
                rec.warranty_end = until
                day = fields.Datetime.context_timestamp(rec, rec.create_date).date() if rec.create_date else fields.Date.context_today(rec)
                rec.warranty_state = 'valid' if day <= until else 'expired'

    @api.depends('unit_id', 'warranty_end')
    def _compute_warranty_note(self):
        super()._compute_warranty_note()
        for rec in self:
            if rec._extended_until() and rec.warranty_end == rec._extended_until():
                rec.warranty_note = f'{rec.warranty_note or ""} {self.env._("Diperpanjang sampai %s.", format_date(self.env, rec.warranty_end))}'.strip()

    def _warranty_typed(self):
        """Garansinya berlaku hanya karena tanggal atau masanya diketik sendiri, bukan menurut data pengiriman."""
        self.ensure_one()
        rec, line = self.sudo(), self.sudo().delivery_line_id
        if rec.warranty_state != 'valid' or rec._extended_until() and rec.warranty_end == rec._extended_until():
            return False
        return not line or (rec.delivered_on, rec.warranty_start, rec.warranty_months) != (line._delivery_date(), line._warranty_start()[0], line._delivery_warranty()[0])
