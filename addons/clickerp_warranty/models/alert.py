from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .policy import MANAGER


class QualityAlert(models.Model):
    _inherit = 'clickerp.quality.alert'

    replacement_id = fields.Many2one('stock.picking', 'Pengiriman Pengganti', readonly=True, copy=False, index='btree_not_null')
    replacement_name = fields.Char('Pengganti', related='replacement_id.name', related_sudo=True)
    replacement_state = fields.Selection(related='replacement_id.state', string='Status Pengganti', related_sudo=True)

    can_send_replacement = fields.Boolean(compute='_compute_can_send_replacement')

    @api.depends_context('uid')
    def _compute_can_send_replacement(self):
        """Yang mengerjakan kasusnya, atau Manajer Layanan yang memutuskan garansinya walau ia tidak punya hak Mutu."""
        manager = self.env.user.has_group(MANAGER)
        for rec in self:
            rec.can_send_replacement = bool(rec._origin) and (manager or rec._origin.has_access('write'))

    def write(self, vals):
        if 'replacement_id' in vals and not self.env.su:
            raise AccessError(self.env._('Pengiriman pengganti dibuat dari tombolnya.'))
        return super().write(vals)

    def action_send_replacement(self):
        """Pengiriman unit pengganti tanpa tagihan. Gudang memilih unitnya dan memvalidasinya."""
        self.ensure_one()
        if not self.can_send_replacement:
            self.check_access('write')
        case = self.sudo()
        case.lock_for_update()
        case.invalidate_recordset(['replacement_id'])
        if case.replacement_id and case.replacement_id.state != 'cancel':
            return self._open_replacement()
        delivery = case.customer_delivery_id
        if not delivery or not case.product_id:
            raise UserError(self.env._('Isi pengiriman asalnya dulu, supaya garansi unit penggantinya bisa dilanjutkan.'))
        if not self.env.user.has_group(MANAGER):
            if case.ticket_id.warranty_state != 'valid':
                raise UserError(self.env._('Barang ini tidak tercatat masih garansi. Minta Manajer Layanan yang mengirimkan penggantinya.'))
            if case.ticket_id._warranty_typed() and self.env['clickerp.warranty.policy']._for(case.company_id).manual_rule == 'manager':
                raise UserError(self.env._('Garansi di tiketnya diketik sendiri dan berbeda dari data pengiriman. Minta Manajer Layanan yang mengirimkan penggantinya.'))
        lines = delivery.move_line_ids.filtered(lambda l: l.product_id == case.product_id)
        lot = case._case_lot()
        source = lines.filtered(lambda l: lot and l.lot_id == lot)[:1]
        if not source and len(lines.lot_id) > 1:
            raise UserError(self.env._('Kiriman ini memuat beberapa nomor seri. Isi dulu nomor seri yang diganti di kasusnya.'))
        source = source or lines[:1]
        if not source:
            raise UserError(self.env._('%(p)s tidak ada di pengiriman %(d)s.', p=case.product_id.display_name, d=delivery.name))
        already = sum(self.env['stock.move'].sudo().search([('warranty_from_line_id', '=', source.id), ('state', '!=', 'cancel')]).mapped('product_qty'))
        if case.product_id.uom_id.compare((case.claim_qty or 1) + already, source.quantity_product_uom) > 0:
            raise UserError(self.env._('Yang dikirim dulu %(a)g, dan %(b)g sudah diganti. Kurangi Jumlah Bermasalah.', a=source.quantity_product_uom, b=already))
        # Selalu dari stok sendiri ke pelanggannya, juga bila barang aslinya dulu dikirim langsung oleh pemasok atau gudangnya bertahap
        kind = delivery.picking_type_id if delivery.picking_type_id.code == 'outgoing' else self.env['stock.picking.type'].sudo()
        warehouse = kind.warehouse_id or self.env['stock.warehouse'].sudo().search([('company_id', '=', case.company_id.id)], limit=1)
        kind, shelf = kind or warehouse.out_type_id, warehouse.lot_stock_id
        order = source.move_id.sale_line_id.order_id
        partner = order.partner_shipping_id or (delivery.partner_id if delivery.picking_type_id.code == 'outgoing' else case.customer_id)
        case.replacement_id = self.env['stock.picking'].sudo().with_company(case.company_id).create({
            'picking_type_id': kind.id, 'partner_id': partner.id, 'company_id': case.company_id.id, 'origin': f'{case.name} · {delivery.name}',
            'location_id': shelf.id, 'location_dest_id': source.location_dest_id.id,
            'move_ids': [(0, 0, {'product_id': case.product_id.id, 'product_uom_qty': case.claim_qty or 1, 'uom_id': case.product_id.uom_id.id, 'company_id': case.company_id.id,
                                 'warranty_serial': case.ticket_id.serial, 'location_id': shelf.id, 'location_dest_id': source.location_dest_id.id,
                                 'warranty_from_line_id': source.id})]})
        case.replacement_id.action_confirm()
        case.replacement_id.action_assign()
        case.message_post(author_id=self.env.user.partner_id.id, body=self.env._('Pengiriman pengganti %s disiapkan. Gudang memilih unitnya lalu memvalidasinya.', case.replacement_id.name))
        return self._open_replacement()

    def _open_replacement(self):
        picking = self.sudo().replacement_id
        if not picking.with_env(self.env).has_access('read'):
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('Pengiriman pengganti %s sudah ada di Gudang.', picking.name),
                                                                                           'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
        return {'type': 'ir.actions.act_window', 'res_model': 'stock.picking', 'res_id': picking.id, 'views': [(False, 'form')]}
