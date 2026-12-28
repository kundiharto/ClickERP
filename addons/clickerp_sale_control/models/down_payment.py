"""Uang muka: terisi sendiri saat ditagih, statusnya terlihat di pesanan, dan pembelian tahu bila uangnya belum masuk.

Yang wajib dibayar di muka = DP penawaran, atau bagian “sekarang” dari terminnya (misalnya “DP 50%, pelunasan 14 hari”), mana yang lebih besar.
Status dihitung dari faktur terbit dan pelunasannya; faktur draf belum dianggap menagih."""
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS

DP_STATES = [('to_invoice', 'Belum ditagih'), ('waiting', 'Menunggu pembayaran'), ('received', 'Diterima')]
OVERRIDE = {'dp_override_reason', 'dp_override_uid', 'dp_override_date'}

WRITE_DENIED_FIELDS.setdefault('purchase.order', set()).update(OVERRIDE)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    dp_state = fields.Selection(DP_STATES, 'Uang Muka', compute='_compute_dp', search='_search_dp_state', compute_sudo=True,
                                help='Diterima = pembayaran yang sudah dicocokkan ke faktur pesanan ini mencapai uang muka yang disepakati.')
    dp_open_amount = fields.Monetary('Uang Muka Belum Diterima', compute='_compute_dp', compute_sudo=True)

    def _dp_required_percent(self):
        """Bagian (0–1) yang harus dibayar di muka; termin tunai penuh bukan uang muka."""
        self.ensure_one()
        Control, term = self.env['clickerp.sale.control'], self.payment_term_id
        return max(self.prepayment_percent, Control._term_upfront(term) if term and Control._term_days(term) else 0.0)

    def _dp_figures(self):
        """(wajib, sudah ditagih, sudah diterima) dalam mata uang pesanan."""
        self.ensure_one()
        order, currency = self.sudo(), self.currency_id
        required = currency.round(order.amount_total * order._dp_required_percent())
        # Pembayaran online yang belum punya faktur; sesudah difakturkan, nilainya sudah terhitung lewat faktur itu.
        paid = sum(tx.amount for tx in order.transaction_ids if tx.state == 'done' and not tx.invoice_ids)
        billed = 0.0
        lines = order.order_line.invoice_lines.filtered(lambda l: l.parent_state == 'posted')
        for move in lines.move_id:
            if not move.amount_total:
                continue
            sign = -1 if move.move_type == 'out_refund' else 1
            share = sum(lines.filtered(lambda l: l.move_id == move).mapped('price_total')) / move.amount_total   # satu faktur dapat memuat beberapa pesanan
            # Sisa yang dihapus sebagai piutang tak tertagih juga melunasi faktur, tetapi uangnya tidak pernah diterima.
            written_off = move._clickerp_written_off() if hasattr(move, '_clickerp_written_off') else 0.0
            for name, amount in (('billed', move.amount_total), ('paid', move.amount_total - move.amount_residual - written_off)):
                value = sign * share * move.currency_id._convert(amount, currency, move.company_id, move.invoice_date or move.date, round=False)
                if name == 'billed':
                    billed += value
                else:
                    paid += value
        return required, currency.round(billed), currency.round(paid)

    @api.depends('state', 'amount_total', 'prepayment_percent', 'payment_term_id', 'transaction_ids.state',
                 'order_line.invoice_lines.parent_state', 'order_line.invoice_lines.move_id.amount_residual')
    def _compute_dp(self):
        for order in self:
            order.dp_state, order.dp_open_amount = False, 0.0
            if order.state != 'sale' or not order._dp_required_percent():
                continue
            required, billed, paid = order._dp_figures()
            if order.currency_id.compare_amounts(required, 0) <= 0:
                continue
            order.dp_open_amount = max(required - paid, 0.0)
            if order.currency_id.compare_amounts(paid, required) >= 0:
                order.dp_state = 'received'
            else:
                order.dp_state = 'waiting' if order.currency_id.compare_amounts(billed, required) >= 0 else 'to_invoice'

    @api.model
    def _search_dp_state(self, operator, value):
        if operator != 'in':
            return NotImplemented
        Control = self.env['clickerp.sale.control']
        terms = self.env['account.payment.term'].sudo().with_context(active_test=False).search([]).filtered(
            lambda t: Control._term_days(t) and Control._term_upfront(t))
        candidates = self.sudo().search(Domain('state', '=', 'sale') & (Domain('prepayment_percent', '>', 0) | Domain('payment_term_id', 'in', terms.ids)))
        wanted = set(value)
        found = candidates.filtered(lambda o: o.dp_state in wanted)
        if False in wanted:
            return ['|', ('id', 'in', found.ids), ('id', 'not in', candidates.ids)]
        return [('id', 'in', found.ids)]

    def _dp_label(self):
        self.ensure_one()
        return dict(self._fields['dp_state']._description_selection(self.env)).get(self.dp_state, '')


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'

    @api.model
    def default_get(self, fields_list):
        """Persen uang muka mengikuti pesanan, dikurangi yang sudah ditagih. Tetap dapat diubah."""
        res = super().default_get(fields_list)
        order = self.env['sale.order'].browse(self.env.context.get('active_ids') or []).exists()
        if len(order) != 1 or self.env.context.get('active_model', 'sale.order') != 'sale.order' or order.dp_state != 'to_invoice':
            return res
        required, billed, _paid = order._dp_figures()
        percent = round((required - billed) / order.amount_total * 100, 2)
        if percent <= 0:
            return res
        if 'amount' in fields_list and not res.get('amount'):
            res['amount'] = percent
        # Barang belum ada yang diserahkan dan DP disepakati: yang ditagih lebih dulu adalah uang mukanya.
        if ('advance_payment_method' in fields_list and 'default_advance_payment_method' not in self.env.context and order.prepayment_percent
                and not billed and not any(order.order_line.mapped('qty_delivered'))):
            res['advance_payment_method'] = 'percentage'
        return res

    def _prepare_down_payment_invoice_values(self, order, so_lines, accounts):
        """Uang muka jatuh tempo saat ditagih. Dengan termin pesanan, DP 30% dari “30% sekarang, sisanya 60 hari” akan terpecah lagi."""
        values = super()._prepare_down_payment_invoice_values(order, so_lines, accounts)
        if order.sudo()._dp_required_percent():
            values['invoice_payment_term_id'] = False
        return values


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    dp_hold_purchase = fields.Boolean('Tahan Pembelian Sampai Uang Muka Diterima', tracking=True,
                                      help='Mati: pembelian hanya diberi peringatan. Menyala: pesanan pembelian untuk pesanan yang uang mukanya belum diterima '
                                           'baru dapat dikonfirmasi setelah uangnya masuk, atau lewat “Pesan Tanpa DP” dengan alasan yang tercatat.')

    def write(self, vals):
        if 'dp_hold_purchase' in vals and not (self.env.su or any(rec.can_edit_standard for rec in self)):
            raise AccessError(self.env._('Pengaturan ini hanya dapat diubah oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    dp_note = fields.Char(compute='_compute_dp_note', compute_sudo=True)
    dp_held = fields.Boolean(compute='_compute_dp_note', compute_sudo=True)
    dp_override_reason = fields.Char('Alasan Dipesan Tanpa DP', readonly=True, copy=False)
    dp_override_uid = fields.Many2one('res.users', 'Dipesan Tanpa DP oleh', readonly=True, copy=False)
    dp_override_date = fields.Datetime('Dipesan Tanpa DP pada', readonly=True, copy=False)

    def _dp_sale_orders(self):
        """Pesanan penjualan yang barangnya sedang dibeli: lewat kaitan sistem, atau nomor pesanan yang ditulis di Dokumen Sumber."""
        self.ensure_one()
        order = self.sudo()
        names = [part.strip() for part in re.split(r'[,;\n]', order.origin or '') if part.strip()]
        written = self.env['sale.order'].sudo().search([('name', 'in', names), ('company_id', '=', order.company_id.id)]) if names else self.env['sale.order']
        return order._get_sale_orders() | written

    @api.depends('state', 'origin', 'order_line.sale_order_id', 'dp_override_reason')
    def _compute_dp_note(self):
        for order in self:
            order.dp_note, order.dp_held = False, False
            if order.state not in ('draft', 'sent', 'to approve'):
                continue
            open_orders = order._dp_sale_orders().filtered(lambda s: s.dp_state in ('to_invoice', 'waiting'))
            if open_orders:
                order.dp_note = ', '.join(f'{sale.name} ({sale._dp_label().lower()})' for sale in open_orders)
                order.dp_held = not order.dp_override_reason and self.env['clickerp.sale.control']._for(order.company_id).dp_hold_purchase

    def write(self, vals):
        if OVERRIDE & set(vals) and not self.env.su:
            raise AccessError(self.env._('Alasan memesan tanpa DP diisi lewat tombol “Pesan Tanpa DP”.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(OVERRIDE & set(vals) for vals in vals_list):
            raise AccessError(self.env._('Alasan memesan tanpa DP diisi lewat tombol “Pesan Tanpa DP”.'))
        return super().create(vals_list)

    def button_confirm(self):
        for order in self.filtered(lambda o: o.state in ('draft', 'sent')):
            if order.dp_held:
                raise UserError(self.env._('%(po)s ditahan karena uang muka pelanggan belum diterima: %(so)s. Tunggu pembayarannya, '
                                           'atau klik “Pesan Tanpa DP” dan tulis alasannya.', po=order.name, so=order.dp_note))
        return super().button_confirm()

    def action_order_without_dp(self):
        self.ensure_one()
        self.check_access('write')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pesan Tanpa DP'), 'res_model': 'clickerp.purchase.without.dp', 'view_mode': 'form',
                'target': 'new', 'context': {'default_order_id': self.id}}


class PurchaseWithoutDp(models.TransientModel):
    _name = 'clickerp.purchase.without.dp'
    _description = 'Pesan Tanpa DP'

    order_id = fields.Many2one('purchase.order', 'Pesanan Pembelian', required=True, readonly=True, ondelete='cascade')
    dp_note = fields.Char(related='order_id.dp_note')
    reason = fields.Char('Alasan', required=True)

    def action_confirm(self):
        self.ensure_one()
        order, reason = self.order_id, (self.reason or '').strip()
        order.check_access('write')
        if not reason:
            raise UserError(self.env._('Tulis alasannya lebih dulu.'))
        if order.state not in ('draft', 'sent'):
            raise UserError(self.env._('Pesanan pembelian ini sudah dikonfirmasi atau dibatalkan.'))
        note = order.dp_note
        order.sudo().write({'dp_override_reason': reason, 'dp_override_uid': self.env.uid, 'dp_override_date': fields.Datetime.now()})
        order.message_post(body=self.env._('Dipesan tanpa menunggu uang muka: %(so)s. Alasan: %(reason)s', so=note or '-', reason=reason))
        order.button_confirm()
        return {'type': 'ir.actions.act_window_close'}
