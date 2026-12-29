"""Gudang tahu bila uang muka pesanannya belum diterima, sebelum barangnya berangkat. Aturannya sama dengan pembelian: bawaannya hanya peringatan."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS

from .down_payment import OVERRIDE

WRITE_DENIED_FIELDS.setdefault('stock.picking', set()).update(OVERRIDE)


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    dp_hold_delivery = fields.Boolean('Tahan Pengiriman Sampai Uang Muka Diterima', tracking=True,
                                      help='Mati: Gudang hanya diberi peringatan. Menyala: pengiriman untuk pesanan yang uang mukanya belum diterima baru dapat divalidasi '
                                           'setelah uangnya masuk, atau lewat “Kirim Tanpa DP” dengan alasan yang tercatat.')

    def write(self, vals):
        if 'dp_hold_delivery' in vals and not (self.env.su or any(rec.can_edit_standard for rec in self)):
            raise AccessError(self.env._('Pengaturan ini hanya dapat diubah oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    dp_note = fields.Char(compute='_compute_dp_note', compute_sudo=True)
    dp_held = fields.Boolean(compute='_compute_dp_note', compute_sudo=True)
    dp_override_reason = fields.Char('Alasan Dikirim Tanpa DP', readonly=True, copy=False)
    dp_override_uid = fields.Many2one('res.users', 'Dikirim Tanpa DP oleh', readonly=True, copy=False)
    dp_override_date = fields.Datetime('Dikirim Tanpa DP pada', readonly=True, copy=False)

    @api.depends('state', 'picking_type_code', 'return_id', 'sale_id.state', 'sale_id.amount_total', 'sale_id.prepayment_percent', 'sale_id.payment_term_id',
                 'sale_id.order_line.invoice_lines.parent_state', 'sale_id.order_line.invoice_lines.move_id.amount_residual', 'dp_override_reason')
    def _compute_dp_note(self):
        for picking in self:
            sale = picking.sale_id
            waiting = picking.picking_type_code in ('outgoing', 'dropship') and not picking.return_id and picking.state not in ('done', 'cancel') and sale.dp_state in ('to_invoice', 'waiting')
            picking.dp_note = f'{sale.name} ({sale._dp_label().lower()})' if waiting else False
            picking.dp_held = bool(waiting) and not picking.dp_override_reason and self.env['clickerp.sale.control']._for(picking.company_id).dp_hold_delivery

    def write(self, vals):
        if OVERRIDE & set(vals) and not self.env.su:
            raise AccessError(self.env._('Alasan mengirim tanpa DP diisi lewat tombol “Kirim Tanpa DP”.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(OVERRIDE & set(vals) for vals in vals_list):
            raise AccessError(self.env._('Alasan mengirim tanpa DP diisi lewat tombol “Kirim Tanpa DP”.'))
        return super().create(vals_list)

    def button_validate(self):
        held = self.filtered('dp_held')
        if held:
            raise UserError(self.env._('Pengiriman ditahan karena uang muka pelanggan belum diterima: %s. Tunggu pembayarannya, '
                                       'atau klik “Kirim Tanpa DP” dan tulis alasannya.', ', '.join(f'{picking.name} untuk {picking.dp_note}' for picking in held)))
        return super().button_validate()

    def action_deliver_without_dp(self):
        self.ensure_one()
        self.check_access('write')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim Tanpa DP'), 'res_model': 'clickerp.delivery.without.dp', 'view_mode': 'form',
                'target': 'new', 'context': {'default_picking_id': self.id}}


class DeliveryWithoutDp(models.TransientModel):
    _name = 'clickerp.delivery.without.dp'
    _description = 'Kirim Tanpa DP'

    picking_id = fields.Many2one('stock.picking', 'Pengiriman', required=True, readonly=True, ondelete='cascade')
    dp_note = fields.Char(related='picking_id.dp_note')
    reason = fields.Char('Alasan', required=True)

    def action_confirm(self):
        """Hanya membuka penahannya. Barangnya tetap divalidasi sendiri setelah jumlahnya diperiksa."""
        self.ensure_one()
        picking, reason = self.picking_id, (self.reason or '').strip()
        picking.check_access('write')
        if not reason:
            raise UserError(self.env._('Tulis alasannya lebih dulu.'))
        note = picking.dp_note
        picking.sudo().write({'dp_override_reason': reason, 'dp_override_uid': self.env.uid, 'dp_override_date': fields.Datetime.now()})
        body = self.env._('%(picking)s dikirim tanpa menunggu uang muka: %(so)s. Alasan: %(reason)s', picking=picking.name, so=note or '-', reason=reason)
        for record in (picking, picking.sudo().sale_id):
            record.message_post(body=body, author_id=self.env.user.partner_id.id)
        return {'type': 'ir.actions.act_window_close'}
