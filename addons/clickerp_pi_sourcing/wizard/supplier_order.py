"""Dialog singkat: minta izin untuk satu order, dan alasan menangguhkan pemasok."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.util import internal


class SupplierExceptionRequest(models.TransientModel):
    _name = 'pi.supplier.exception.request'
    _description = 'Minta Izin Pemasok'

    order_id = fields.Many2one('purchase.order', 'Order Pembelian', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='order_id.partner_id')
    reason = fields.Char('Alasan', required=True, help='Dibaca Manajer Pembelian sebelum memutuskan.')

    def action_send(self):
        self.ensure_one()
        order, reason = self.order_id, (self.reason or '').strip()
        order.check_access('write')
        if not reason:
            raise UserError(self.env._('Tulis alasannya lebih dulu.'))
        status, hold, note = order._supplier_check()
        if order.state not in ('draft', 'sent', 'to approve') or hold != 'approval':
            raise UserError(note or self.env._('Order ini tidak memerlukan izin pemasok.'))
        permit = internal(self.env['pi.supplier.exception'].sudo()).create({
            'order_id': order.id, 'partner_id': order.partner_id.commercial_partner_id.id, 'company_id': order.company_id.id,
            'supplier_status': status, 'reason': reason})
        request = permit.with_env(self.env)._submit_approval()
        # Manajer tanpa atasan yang berhak sudah memutuskan dengan mengisi alasannya; tidak perlu membuka Persetujuan lagi.
        if permit._approval_allow_self() and self.env.user in request.approver_ids.user_id:
            request.with_env(self.env).action_approve()
            message = self.env._('Order ini boleh dikonfirmasi.')
        else:
            order.message_post(body=self.env._('Izin memesan ke %(p)s diminta. Alasan: %(r)s', p=permit.partner_id.name, r=reason))
            message = self.env._('Izin diminta. Konfirmasi ordernya setelah disetujui.')
        order.invalidate_recordset(['supplier_status', 'supplier_hold', 'supplier_note'])
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': message, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class SupplierSuspend(models.TransientModel):
    _name = 'pi.supplier.suspend'
    _description = 'Tangguhkan Pemasok'

    profile_id = fields.Many2one('pi.supplier.profile', 'Pemasok', required=True, readonly=True, ondelete='cascade')
    reason = fields.Char('Alasan', required=True, help='Tampil di setiap order pembelian ke pemasok ini.')
    open_orders = fields.Char('Order yang Masih Terbuka', compute='_compute_open_orders')

    @api.depends('profile_id')
    def _compute_open_orders(self):
        for wizard in self:
            orders = self.env['purchase.order'].sudo().search([
                ('partner_id', 'child_of', wizard.profile_id.partner_id.ids), ('company_id', '=', wizard.profile_id.company_id.id),
                '|', ('state', 'in', ('draft', 'sent', 'to approve')), '&', ('state', '=', 'purchase'), ('receipt_status', 'in', ('pending', 'partial'))])
            names = orders[:10].mapped('name')
            wizard.open_orders = ', '.join(names) + (self.env._(' dan %s lainnya', len(orders) - 10) if len(orders) > 10 else '') if orders else False

    def action_suspend(self):
        self.ensure_one()
        self.profile_id.with_context(pi_reason=self.reason).action_suspend()
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
