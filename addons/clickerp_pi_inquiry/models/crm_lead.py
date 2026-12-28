from odoo import api, fields, models
from odoo.tools import html2plaintext


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    pi_inquiry_ids = fields.One2many('pi.inquiry', 'lead_id', 'Inquiry Produk')
    pi_inquiry_count = fields.Integer(compute='_compute_pi_inquiry_count')

    @api.depends('pi_inquiry_ids')
    def _compute_pi_inquiry_count(self):
        allowed = self.env['pi.inquiry'].has_access('read')
        for lead in self:
            lead.pi_inquiry_count = len(lead.pi_inquiry_ids) if allowed else 0

    def _merge_dependences(self, opportunities):
        """Inquiry ikut pindah ke lead yang tersisa. Tanpa ini, lead yang punya Inquiry tidak bisa digabung karena tidak boleh dihapus."""
        super()._merge_dependences(opportunities)
        opportunities.sudo().pi_inquiry_ids.write({'lead_id': self.id})   # semua Inquiry, juga yang tidak boleh dibuka penggabungnya

    def _pi_inquiry_defaults(self):
        """Satu-satunya pemetaan Lead → Inquiry (tombol, onchange, dan create memakai ini). Hanya nilai yang memang ada."""
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        channel = self.env['pi.inquiry.channel']
        for label in (self.medium_id.name, self.source_id.name):
            if label and not channel:
                channel = channel.search([('name', '=ilike', label)], limit=1)
        values = {
            'partner_id': partner.id, 'customer_name': False if partner else self.partner_name or self.contact_name,
            'email_from': self.email_from, 'phone': self.phone, 'deadline': self.date_deadline,
            'priority': str(min(int(self.priority or 0), 2)), 'owner_id': self.user_id.id,
            'note': html2plaintext(self.description).strip() if self.description else False, 'channel_id': channel.id}
        return {k: v for k, v in values.items() if v and v != '0'}

    def action_pi_new_inquiry(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Inquiry Baru'), 'res_model': 'pi.inquiry', 'view_mode': 'form',
                'views': [(False, 'form')],
                'context': self._pi_inquiry_context()}

    def _pi_inquiry_context(self):
        context = {f'default_{k}': v for k, v in self._pi_inquiry_defaults().items()}
        return dict(context, default_lead_id=self.id, default_origin='customer')

    def action_pi_open_inquiries(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Inquiry'), 'res_model': 'pi.inquiry', 'view_mode': 'list,form',
                'domain': [('lead_id', '=', self.id)],
                'context': self._pi_inquiry_context()}

    def action_pi_quick_quote(self):
        self.ensure_one()
        wizard = self.env['pi.quick.quote'].with_context(default_lead_id=self.id).create({'lead_id': self.id})
        ready = self.pi_inquiry_ids.filtered(lambda i: i.state not in ('lost', 'cancelled')).line_ids.filtered(
            lambda l: not l.sale_line_id and l.match_status == 'ready')
        wizard.line_ids = [(0, 0, {'product_tmpl_id': l.product_tmpl_id.id, 'product_id': l.product_id.id, 'qty': l.qty, 'inquiry_line_id': l.id}) for l in ready]
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penawaran Cepat'), 'res_model': 'pi.quick.quote',
                'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}
