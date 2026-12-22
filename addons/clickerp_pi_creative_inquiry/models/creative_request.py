from odoo import fields, models


class CreativeRequest(models.Model):
    _inherit = 'pi.creative.request'

    inquiry_ids = fields.Many2many('pi.inquiry', 'pi_creative_request_inquiry_rel', 'request_id', 'inquiry_id', string='Inquiry Asal',
                                   help='Inquiry yang melatarbelakangi permintaan ini. Satu permintaan boleh berasal dari banyak inquiry, dan sebaliknya.')
    customer_names = fields.Char('Pelanggan', compute='_compute_customer_names')

    def _compute_customer_names(self):
        for rec in self:
            names = {i.partner_id.name or i.customer_name for i in rec.inquiry_ids if i.partner_id or i.customer_name}
            rec.customer_names = ', '.join(sorted(names)) or False
