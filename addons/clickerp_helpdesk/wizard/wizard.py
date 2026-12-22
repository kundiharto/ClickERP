from odoo import fields, models
from odoo.exceptions import UserError


class MergeWizard(models.TransientModel):
    _name = 'clickerp.helpdesk.merge.wizard'
    _description = 'Gabungkan Tiket'

    ticket_ids = fields.Many2many('clickerp.helpdesk.ticket', 'clickerp_hd_merge_rel', 'wizard_id', 'ticket_id', string='Tiket')
    target_id = fields.Many2one('clickerp.helpdesk.ticket', 'Tiket Tujuan', required=True,
                                domain="[('id', 'in', ticket_ids)]")

    def action_merge(self):
        self.ensure_one()
        if len(self.ticket_ids) < 2:
            raise UserError(self.env._('Pilih minimal dua tiket.'))
        if self.target_id not in self.ticket_ids:
            raise UserError(self.env._('Tiket tujuan harus salah satu dari tiket yang dipilih.'))
        target = self.target_id
        sources = self.ticket_ids - target
        for src in sources:
            self.env['mail.message'].sudo().search([('model', '=', src._name), ('res_id', '=', src.id)]).write({'res_id': target.id})
            self.env['ir.attachment'].sudo().search([('res_model', '=', src._name), ('res_id', '=', src.id)]).write({'res_id': target.id})
            target.message_subscribe(src.message_partner_ids.ids)
            target.tag_ids |= src.tag_ids
            if src.description:
                target.description = (target.description or '') + '<hr/><p><b>%s</b></p>%s' % (src.code, src.description)
            src.write({'active': False, 'merged_into_id': target.id})
            target.message_post(body=self.env._('Tiket %(src)s digabung ke tiket ini.', src=src.code))
        return {'type': 'ir.actions.act_window', 'res_model': target._name, 'res_id': target.id, 'view_mode': 'form'}
