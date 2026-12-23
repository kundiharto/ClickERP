from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_wa_hub.models.inbox import MANAGER

from ..models.inbox import PAUSE_KEY


class WaAutoControl(models.TransientModel):
    """Saklar henti untuk semua pesan kampanye, beserta pemakaian tiap nomor hari ini."""
    _name = 'clickerp.wa.auto.control'
    _description = 'Kendali Kirim Otomatis'

    paused = fields.Boolean('Dihentikan', compute='_compute_paused')
    waiting = fields.Integer('Pesan Menunggu', compute='_compute_paused')
    line_ids = fields.One2many('clickerp.wa.auto.control.line', 'control_id', 'Pemakaian Hari Ini', readonly=True)

    def _compute_paused(self):
        waiting = self.env['clickerp.wa.dispatch.log'].sudo().search_count([('is_automated', '=', True), ('state', '=', 'queued')])
        self.update({'paused': self.env['clickerp.wa.inbox']._auto_paused(), 'waiting': waiting})

    @api.model
    def action_open(self):
        now, tz = fields.Datetime.now(), self.env.user.tz or 'Asia/Jakarta'
        inboxes = self.env['clickerp.wa.inbox'].search([('is_active', '=', True)])
        control = self.create({'line_ids': [(0, 0, {'inbox_id': i.id, 'used': i._auto_used(now, tz), 'promo_used': i._auto_used(now, tz, 'marketing')}) for i in inboxes]})
        return {'type': 'ir.actions.act_window', 'name': self._description, 'res_model': self._name, 'res_id': control.id, 'view_mode': 'form', 'target': 'new'}

    def _switch(self, paused):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Pengelola WhatsApp yang dapat menghentikan atau melanjutkan kirim otomatis.'))
        self.env['ir.config_parameter'].sudo().set_bool(PAUSE_KEY, paused)
        if not paused:
            held = self.env['clickerp.wa.outbox.event'].sudo().search([('dispatch_id.is_automated', '=', True), ('state', '=', 'pending')])
            now = fields.Datetime.now()
            for event in held:
                event._set({'next_attempt_at': max(event.dispatch_id.slot_at or now, now)})
            self.env['marketing.trace'].sudo().search([('activity_id.activity_type', '=', 'send_whatsapp'), ('state', '=', 'scheduled'),
                                                       ('state_msg', '=', self.env._('Semua kirim otomatis sedang dihentikan.'))]).write({'schedule_date': now, 'state_msg': False})
            self.env['clickerp.wa.outbox.event']._wake()
        return self.action_open()

    def action_pause(self):
        return self._switch(True)

    def action_resume(self):
        return self._switch(False)


class WaAutoControlLine(models.TransientModel):
    _name = 'clickerp.wa.auto.control.line'
    _description = 'Pemakaian Nomor Hari Ini'

    control_id = fields.Many2one('clickerp.wa.auto.control', required=True, ondelete='cascade')
    inbox_id = fields.Many2one('clickerp.wa.inbox', 'Nomor', required=True, ondelete='cascade')
    used = fields.Integer('Terpakai')
    daily_limit = fields.Integer(related='inbox_id.auto_daily_limit', string='Batas Harian')
    promo_used = fields.Integer('Promosi Terpakai')
    promo_limit = fields.Integer(related='inbox_id.auto_promo_limit', string='Batas Promosi')
