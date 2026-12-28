"""Validasi berhenti sebentar untuk mencocokkan nomor, sekali untuk seluruh dokumen."""
from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    serial_missing = fields.Integer('Belum Bernomor', compute='_compute_serial_missing')
    serial_asked = fields.Boolean(compute='_compute_serial_missing')

    @api.depends('move_line_ids.lot_id', 'move_line_ids.lot_name', 'move_line_ids.serial_skip', 'move_line_ids.quantity', 'state', 'picking_type_id.serial_mode')
    def _compute_serial_missing(self):
        for picking in self:
            picking.serial_asked = bool(picking.move_line_ids._serial_all())
            picking.serial_missing = round(sum(picking.move_line_ids._serial_empty().mapped('quantity_product_uom')))

    def _get_lot_move_lines_for_sanity_check(self, none_done_picking_ids, separate_pickings=True):
        return super()._get_lot_move_lines_for_sanity_check(none_done_picking_ids, separate_pickings).filtered('tracking')

    def _serial_leaving(self):
        """Yang ditanya hanya yang ikut diselesaikan sekarang: bila sebagian sudah ditandai diambil, sisanya menunggu kiriman berikutnya."""
        lines = self.env['stock.move.line']
        for picking in self.filtered(lambda p: p.state not in ('done', 'cancel')):
            lines |= picking.move_line_ids.filtered('picked') or picking.move_line_ids
        return lines._serial_all()

    def _serial_window(self, lines, **then):
        entry = self.env['clickerp.serial.entry']._for_lines(lines, **then)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Isi Nomor Seri'), 'res_model': entry._name, 'res_id': entry.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'context': {'dialog_size': 'extra-large', **{k: v for k, v in self.env.context.items() if k.startswith(('skip_', 'picking_ids_not_', 'cancel_'))}}}

    def action_serial_entry(self):
        self.ensure_one()
        self.check_access('write')
        return self._serial_window(self.move_line_ids._serial_all())

    def button_validate(self):
        if not self.env.context.get('serial_answered'):
            drafts = self.filtered(lambda p: p.state == 'draft' and p.picking_type_id.serial_mode not in (False, 'off') and 'serial' in p.move_ids.product_id.mapped('tracking'))
            if drafts:      # barisnya baru ada setelah dikonfirmasi; tanpa itu tidak ada yang bisa ditanyakan
                confirmed = drafts.with_context(to_validate=True).action_confirm()
                if confirmed is not True:
                    return confirmed
                for move in drafts.move_ids:
                    if move.uom_id.is_zero(move.quantity) and not move.uom_id.is_zero(move.product_uom_qty):
                        move.quantity = move.product_uom_qty
            lines = self._serial_leaving()
            if lines._serial_open():
                return self._serial_window(lines, pickings=self)
        return super().button_validate()


class StockPickingBatch(models.Model):
    _inherit = 'stock.picking.batch'

    def action_done(self):
        self.ensure_one()
        if not self.env.context.get('serial_answered'):
            pickings = self.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel') and any(not m.uom_id.is_zero(m.quantity) for m in p.move_ids))
            picked = pickings.filtered(lambda p: any(m.picked for m in p.move_ids))     # bila sebagian sudah diambil, yang lain dilepas dari batch
            lines = (picked or pickings)._serial_leaving()
            if lines._serial_open():
                return pickings._serial_window(lines, batch=self)
        return super().action_done()
