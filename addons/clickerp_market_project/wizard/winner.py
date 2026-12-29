from odoo import fields, models


class MarketWinner(models.TransientModel):
    _name = 'clickerp.market.winner'
    _description = 'Pemenang Proyek'

    project_id = fields.Many2one('clickerp.market.project', required=True)
    partner_id = fields.Many2one('res.partner', 'Pemenangnya', required=True)
    source = fields.Char('Tahu dari Mana', required=True)

    def action_confirm(self):
        self.ensure_one()
        project = self.project_id
        project._work()
        found = project.party_ids.filtered(lambda p: p.partner_id == self.partner_id and p.role == 'winner')
        if found:
            found.write({'proven': True, 'source': self.source})
        else:
            project.party_ids = [(0, 0, {'partner_id': self.partner_id.id, 'role': 'winner', 'proven': True, 'source': self.source})]
        project._go('awarded', self.env._('Pemenangnya %(p)s, menurut %(s)s.', p=self.partner_id.display_name, s=self.source))
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
