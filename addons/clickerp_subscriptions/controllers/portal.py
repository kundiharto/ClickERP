from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request


class SubscriptionPortal(http.Controller):

    def _get_order(self, order_id, access_token=None):
        order = request.env['sale.order'].sudo().browse(order_id).exists()
        if not order or not order.plan_id:
            raise NotFound()
        user_partner = request.env.user.partner_id
        if not (access_token and order.access_token and access_token == order.access_token) and \
                user_partner.commercial_partner_id != order.partner_id.commercial_partner_id:
            raise NotFound()
        return order

    @http.route('/my/clickerp/subscription/<int:order_id>/close', type='http', auth='public', website=False, methods=['POST'], csrf=True)
    def close(self, order_id, reason_id=None, access_token=None, close_at_end=None, **kw):
        order = self._get_order(order_id, access_token)
        if not order.plan_id.closable:
            raise NotFound()
        reason = request.env['clickerp.subscription.close.reason'].sudo().browse(int(reason_id or 0)).exists()
        if not reason or reason.is_system:
            raise UserError(request.env._('Pilih alasan penutupan yang tersedia.'))
        end = order.sub_next_invoice_date if close_at_end else None
        order.action_sub_close(reason, end)
        return request.redirect('/my/orders/%s?access_token=%s' % (order.id, order.access_token or ''))
