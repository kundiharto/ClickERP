from odoo import api, fields, models


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    owner_note = fields.Char(compute='_compute_owner_note', compute_sudo=True)

    @api.depends('partner_id', 'owner_id', 'state')
    def _compute_owner_note(self):
        for rec in self:
            conflict = rec.partner_id._owner_conflict(rec.owner_id, rec.company_id or self.env.company) if rec.partner_id and rec.state not in ('won', 'lost', 'cancelled') else None
            rec.owner_note = conflict['text'] if conflict and conflict['mode'] in ('warn', 'hold') else False
