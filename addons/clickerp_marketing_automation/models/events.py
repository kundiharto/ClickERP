from odoo import api, models
from odoo.tools import email_normalize


class MailingSubscription(models.Model):
    _inherit = 'mailing.subscription'

    @api.model
    def _clickerp_event_partner(self, email):
        """Kontak dengan alamat email yang sama persis (dinormalkan); bila ada beberapa, selalu yang paling lama."""
        Partner = self.env['res.partner'].sudo()
        normalized = email_normalize(email)
        return Partner.search([('email_normalized', '=', normalized)], order='id', limit=1) if normalized else Partner

    @api.model_create_multi
    def create(self, vals_list):
        subs = super().create(vals_list)
        for sub in subs.filtered(lambda s: not s.opt_out and s.contact_id.email):
            partner = self._clickerp_event_partner(sub.contact_id.email)
            self.env['marketing.campaign']._trigger_event('subscribe', partner, lists=sub.list_id)
        return subs


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _action_confirm(self):
        res = super()._action_confirm()
        for order in self:
            self.env['marketing.campaign']._trigger_event('purchase', order.partner_id, products=order.order_line.product_id)
        return res


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line in lines.filtered(lambda l: l.order_id.state in ('draft', 'sent') and l.product_id):
            self.env['marketing.campaign']._trigger_event('cart', line.order_id.partner_id, products=line.product_id)
        return lines
