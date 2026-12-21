from odoo import api, fields, models


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    pi_inquiry_ids = fields.One2many('pi.inquiry', 'lead_id', 'Inquiry Produk')
    pi_inquiry_count = fields.Integer(compute='_compute_pi_inquiry_count')

    @api.depends('pi_inquiry_ids')
    def _compute_pi_inquiry_count(self):
        allowed = self.env['pi.inquiry'].has_access('read')
        for lead in self:
            lead.pi_inquiry_count = len(lead.pi_inquiry_ids) if allowed else 0

    def action_pi_new_inquiry(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Inquiry Baru'), 'res_model': 'pi.inquiry', 'view_mode': 'form',
                'views': [(False, 'form')],
                'context': {'default_lead_id': self.id, 'default_origin': 'customer',
                            'default_partner_id': self.partner_id.commercial_partner_id.id,
                            'default_email_from': self.email_from, 'default_phone': self.phone,
                            'default_customer_name': False if self.partner_id else self.partner_name or self.contact_name}}

    def action_pi_open_inquiries(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Inquiry'), 'res_model': 'pi.inquiry', 'view_mode': 'list,form',
                'domain': [('lead_id', '=', self.id)],
                'context': {'default_lead_id': self.id, 'default_origin': 'customer',
                            'default_partner_id': self.partner_id.commercial_partner_id.id}}

    def action_pi_quick_quote(self):
        self.ensure_one()
        wizard = self.env['pi.quick.quote'].with_context(default_lead_id=self.id).create({'lead_id': self.id})
        ready = self.pi_inquiry_ids.filtered(lambda i: i.state not in ('lost', 'cancelled')).line_ids.filtered(
            lambda l: not l.sale_line_id and l.match_status == 'ready')
        wizard.line_ids = [(0, 0, {'product_tmpl_id': l.product_tmpl_id.id, 'qty': l.qty, 'inquiry_line_id': l.id}) for l in ready]
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penawaran Cepat'), 'res_model': 'pi.quick.quote',
                'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}
