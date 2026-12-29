from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

BUYER = 'purchase.group_purchase_user'


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    direct_pay_note = fields.Char(compute='_compute_direct_pay_note', compute_sudo=True)
    direct_open = fields.Boolean('Menunggu Sampai di Pelanggan', compute='_compute_direct_open', compute_sudo=True)

    @api.depends('picking_ids.state', 'picking_ids.picking_type_id')
    def _compute_direct_open(self):
        for order in self:
            order.direct_open = bool(order._direct_pickings())

    @api.depends('order_line.sale_line_id.order_id.state', 'picking_ids.state')
    def _compute_direct_pay_note(self):
        """Pemasok bisa langsung mengirim, jadi Pembelian tahu sebelum memesan. Nilainya tidak ditampilkan."""
        for order in self:
            sales = order.order_line.sale_line_id.filtered('direct_ship').order_id if order.state in ('draft', 'sent', 'to approve') or order._direct_pickings() else self.env['sale.order']
            waiting = sales.filtered(lambda s: s.dp_state in ('to_invoice', 'waiting') or s._stage_unpaid() | s._stage_unpaid(held=True))
            order.direct_pay_note = ', '.join(waiting.mapped('name')) or False

    def _direct_pickings(self):
        return self.picking_ids.filtered(lambda p: p.picking_type_id.code == 'dropship' and p.state not in ('done', 'cancel'))

    def _direct_sync(self):
        self.sudo().order_line.sale_line_id._sync_supply()

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals:
            self._direct_sync()
        return res

    def _create_picking(self):
        res = super()._create_picking()
        self._direct_sync()     # kirimannya baru ada setelah PO berstatus dipesan
        return res

    def action_direct_receive(self):
        """Pembelian mencatat bahwa barangnya sudah sampai di pelanggan; tidak perlu hak Gudang."""
        self.ensure_one()
        if not self.env.user.has_group(BUYER):
            raise AccessError(self.env._('Bukti terimanya dicatat oleh Pembelian.'))
        picking = self.sudo()._direct_pickings()[:1]
        if not picking:
            raise UserError(self.env._('Tidak ada kiriman langsung yang sedang ditunggu di PO ini.'))
        wizard = self.env['clickerp.dropship.receive'].create({
            'purchase_id': self.id, 'picking_number': picking.id, 'waybill': picking.expedition_ref, 'pay_note': ' '.join(filter(None, (picking.dp_note, picking.stage_note))) if picking.dp_held or picking.stage_held else False,
            'line_ids': [(0, 0, {'move_number': m.id, 'product_id': m.product_id.id, 'ordered': m.product_uom_qty, 'qty': m.product_uom_qty}) for m in picking.move_ids if m.state not in ('done', 'cancel')]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kiriman ke Pelanggan'), 'res_model': wizard._name, 'res_id': wizard.id, 'views': [(False, 'form')], 'target': 'new'}


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    def write(self, vals):
        res = super().write(vals)
        if {'date_planned', 'product_qty'} & set(vals):
            self.filtered(lambda l: l.sale_line_id.direct_ship).order_id._direct_sync()
        return res


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def write(self, vals):
        res = super().write(vals)
        if {'expedition_ref', 'state'} & set(vals):
            self.sudo().filtered(lambda p: p.picking_type_id.code == 'dropship').move_ids.sale_line_id._sync_supply()
        return res

    def _action_done(self):
        res = super()._action_done()
        self.sudo().filtered(lambda p: p.picking_type_id.code == 'dropship').move_ids.sale_line_id._sync_supply()
        return res
