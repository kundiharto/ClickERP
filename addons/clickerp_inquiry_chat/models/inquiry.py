from odoo import fields, models
from odoo.exceptions import UserError


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    chat_conversation_id = fields.Char('Percakapan WhatsApp', readonly=True, copy=False, index='btree_not_null')

    def write(self, vals):
        if 'chat_conversation_id' in vals and not self.env.su:
            raise UserError(self.env._('Percakapan WhatsApp diisi saat Inquiry dibuat dari pesan.'))
        return super().write(vals)

    def action_open_chat(self):
        self.ensure_one()
        url = self.env['clickerp.wa.client']._thread_url(self.chat_conversation_id)
        if not url:
            raise UserError(self.env._('Alamat OmniCRM belum diatur. Hubungi Pengelola WhatsApp.'))
        return {'type': 'ir.actions.act_url', 'url': url, 'target': 'new'}
