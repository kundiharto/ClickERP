from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class UnitHold(models.TransientModel):
    """Alasannya dicatat, supaya alat yang tidak ditawarkan bukan karena terlupa."""
    _name = 'clickerp.customer.unit.hold'
    _description = 'Tunda atau Hentikan Pengingat'

    unit_ids = fields.Many2many('clickerp.customer.unit', string='Alat', default=lambda s: s.env.context.get('active_ids') if s.env.context.get('active_model') == 'clickerp.customer.unit' else False)
    choice = fields.Selection([('pause', 'Tunda dulu'), ('stop', 'Jangan ingatkan lagi')], 'Tindakan', default='pause', required=True)
    until = fields.Date('Ingatkan Lagi Pada', default=lambda s: s.env.company._clickerp_local_day() + timedelta(days=90))
    reason = fields.Char('Alasan', required=True)

    @api.constrains('unit_ids')
    def _check_units(self):
        self.unit_ids.check_access('write')

    def action_apply(self):
        self.ensure_one()
        if not self.unit_ids:
            raise UserError(self.env._('Pilih alatnya dulu.'))
        if self.choice == 'stop':
            self.unit_ids.write({'active': False, 'hold_reason': self.reason, 'pause_until': False})
        elif not self.until or self.until <= self.env.company._clickerp_local_day():
            raise UserError(self.env._('Isi tanggal yang masih akan datang.'))
        else:
            self.unit_ids.write({'pause_until': self.until, 'hold_reason': self.reason})
        return {'type': 'ir.actions.act_window_close'}
