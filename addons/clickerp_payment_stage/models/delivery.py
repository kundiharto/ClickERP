"""Gudang tahu bila pelunasan sebelum kirim belum diterima. Nilainya tidak ditampilkan; Gudang tidak melihat harga."""
from odoo import api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    stage_note = fields.Char(compute='_compute_stage_note', compute_sudo=True)
    stage_held = fields.Boolean(compute='_compute_stage_note', compute_sudo=True)

    @api.depends('state', 'picking_type_code', 'return_id', 'sale_id.state', 'sale_id.pay_stage_ids.state', 'sale_id.pay_stage_strict', 'dp_override_reason')
    def _compute_stage_note(self):
        for picking in self:
            order, active = picking.sale_id, picking.picking_type_code in ('outgoing', 'dropship') and not picking.return_id and picking.state not in ('done', 'cancel')
            none = self.env['clickerp.sale.stage']
            held = order._stage_unpaid(held=True) if active and order else none
            unpaid = (order._stage_unpaid() if active and order else none) | held
            states = dict(unpaid._fields['state']._description_selection(self.env))
            texts = ', '.join(f'{stage.name} ({states.get(stage.state, "").lower()})' for stage in unpaid.sorted('sequence'))
            picking.stage_note = f'{order.name}, {texts}' if texts else False
            picking.stage_held = bool(held) and not picking.dp_override_reason

    def button_validate(self):
        held = self.filtered('stage_held')
        if held:
            raise UserError(self.env._('Pengiriman ditahan karena pembayaran pelanggan belum diterima: %s. Tunggu pembayarannya, atau klik '
                                       '“Kirim Tanpa Menunggu Bayar” dan tulis alasannya.', '; '.join(f'{picking.name} untuk {picking.stage_note}' for picking in held)))
        return super().button_validate()


class DeliveryWithoutDp(models.TransientModel):
    _inherit = 'clickerp.delivery.without.dp'

    dp_note = fields.Char(related=None, compute='_compute_dp_note')

    @api.depends('picking_id')
    def _compute_dp_note(self):
        for wizard in self:
            wizard.dp_note = ' '.join(filter(None, (wizard.picking_id.dp_note, wizard.picking_id.stage_note)))

    def action_confirm(self):
        note = not self.picking_id.dp_note and self.picking_id.stage_note
        out = super().action_confirm()
        if note:
            self.picking_id.sudo().sale_id.message_post(body=self.env._('Dikirim sebelum lunas: %s.', note), author_id=self.env.user.partner_id.id)
        return out
