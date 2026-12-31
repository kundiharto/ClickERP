"""Produksi, perbaikan, dan bongkar punya layar sendiri. Bila nomornya tidak diminta, layar itu tidak boleh menahan atau mengarang nomor alat."""
from odoo import api, fields, models
from odoo.exceptions import UserError


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    product_tracking = fields.Selection(related=None, compute='_compute_product_tracking', selection='_serial_tracking_choices')

    @api.depends('product_id.tracking', 'picking_type_id.serial_mode', 'lot_producing_ids', 'product_id.serial_rule', 'product_id.categ_id.serial_effective')
    def _compute_product_tracking(self):
        for order in self:
            free = order.product_id and not order.lot_producing_ids and order.product_id._serial_free(order.picking_type_id)
            order.product_tracking = False if free else order.product_id.tracking

    def _serial_tracking_choices(self):
        return self.env['product.product'].fields_get(['tracking'], ['selection'])['tracking']['selection']

    def button_mark_done(self):
        for order in self:
            if order.product_tracking == 'serial' and not order.lot_producing_ids and order.picking_type_id.serial_mode == 'required':
                raise UserError(self.env._('Isi dulu nomor seri %s yang selesai dibuat.', order.product_id.display_name))
        return super().button_mark_done()


class RepairOrder(models.Model):
    _inherit = 'repair.order'

    def action_repair_done(self):
        for repair in self:
            if repair.product_id and not repair.lot_id and repair.product_id._serial_free(repair.picking_type_id):
                repair.write({'product_qty': repair.product_qty,     # jumlahnya dihitung ulang mesin stok begitu nomornya terisi
                              'lot_id': self.env['stock.lot']._serial_stand_in(repair.product_id, repair.name, repair.company_id).id})
        res = super().action_repair_done()
        self.lot_id._serial_dissolve()
        return res


class MrpUnbuild(models.Model):
    _inherit = 'mrp.unbuild'

    def action_unbuild(self):
        """Layar bawaan menuntut nomor di awal, lalu memakainya untuk memilih komponen. Penandanya hanya untuk melewati tuntutan itu."""
        self.ensure_one()
        if self.product_id and not self.lot_ids and self.product_id._serial_free():
            count = round(self.uom_id._compute_quantity(self.product_qty, self.product_id.uom_id))
            self.product_id._serial_old_stock(self.location_id, count)
            self.lot_ids = self.env['stock.lot']._serial_stand_in(self.product_id, self.name or self.mo_id.name, self.company_id, count)
        return super().action_unbuild()

    def _prepare_finished_move_line_vals(self, finished_move):
        stand_in = self.lot_ids.filtered('serial_placeholder')
        if not stand_in:
            return super()._prepare_finished_move_line_vals(finished_move)
        self.lot_ids = False
        stand_in.sudo().unlink()
        return super()._prepare_finished_move_line_vals(finished_move)
