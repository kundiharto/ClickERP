"""Layar “Ajukan Diskon”. Yang wajib hanya diskon atau harga baru; alasan diminta bila perlu persetujuan."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare

from odoo.addons.clickerp_pi_pricing.models.override import APPROVER, REASONS

from .discount import LIMIT_VIEWERS

STATUS = [('same', 'Tidak berubah'), ('direct', 'Langsung berlaku'), ('l1', 'Perlu persetujuan'), ('l2', 'Perlu persetujuan (besar)')]


class DiscountWizard(models.TransientModel):
    _name = 'clickerp.quotation.discount.wizard'
    _description = 'Ajukan Diskon'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='order_id.currency_id')
    percent = fields.Float('Diskon Semua Baris (%)', help='Mengisi Disc.% semua baris sekaligus. Setelah itu tiap baris masih dapat diubah.')
    line_ids = fields.One2many('clickerp.quotation.discount.wizard.line', 'wizard_id', 'Baris')
    needs_approval = fields.Boolean(compute='_compute_summary')
    can_self_approve = fields.Boolean(compute='_compute_summary')
    superior_name = fields.Char('Diputuskan Atasan Anda', compute='_compute_summary')
    self_warning = fields.Char(compute='_compute_summary')
    amount_cut = fields.Monetary('Total Potongan', compute='_compute_summary')
    reason_code = fields.Selection(REASONS, 'Alasan')
    reason_note = fields.Text('Catatan')
    competitor_ref = fields.Char('Referensi Pesaing')

    @api.model
    def _open(self, order):
        order.check_access('write')
        blocker = order._discount_blocker()
        if blocker:
            raise UserError(blocker)
        lines = order._discount_lines()
        held = order._quote_held_lines()
        wizard = self.create({'order_id': order.id, 'line_ids': [(0, 0, {
            'order_line_id': line.id, 'discount': line.discount, 'target_price': line._quote_net_price(), 'is_held': line in held}) for line in lines]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ajukan Diskon'), 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'target': 'new'}

    @api.depends_context('uid')
    @api.depends('line_ids.status', 'line_ids.target_price')
    def _compute_summary(self):
        for wizard in self:
            asked = wizard.line_ids.filtered(lambda line: line.status in ('l1', 'l2'))
            wizard.needs_approval = bool(asked)
            superior = self.env['clickerp.quotation.discount']._approval_superior(self.env.user, wizard.order_id.company_id) if asked else None
            wizard.superior_name = superior.name if superior else False
            wizard.can_self_approve = bool(asked) and not superior and self.env.user.has_group(APPROVER)
            wizard.self_warning = wizard.can_self_approve and asked._profit_warning()
            wizard.amount_cut = sum((line.current_price - line.target_price) * line.qty for line in wizard.line_ids)

    @api.onchange('percent')
    def _onchange_percent(self):
        if self.percent:
            for line in self.line_ids:
                line.discount = self.percent
                line.target_price = line._discounted()

    def action_submit_approve(self):
        """Pemegang hak penyetuju mengajukan dan memutuskan sekaligus. Pengajuannya tetap tercatat lengkap."""
        return self._submit(self_approve=True)

    def action_submit(self):
        return self._submit()

    def _submit(self, self_approve=False):
        self.ensure_one()
        order = self.order_id
        changes = []
        for line in self.line_ids:
            source, target = line.order_line_id, line.target_price
            if order.currency_id.compare_amounts(target, line.current_price) > 0:
                raise UserError(self.env._('Harga baru “%s” lebih tinggi dari harga sekarang. Untuk menaikkan harga, ubah langsung di penawaran.', line.product_id.name))
            if not line.is_held and not order.currency_id.compare_amounts(target, line.current_price):
                continue
            # Diskon ditulis sebagai persen bila hasilnya persis sama, supaya harga asal tetap terlihat pelanggan. Selain itu harganya yang diganti.
            exact = not order.currency_id.compare_amounts(line._discounted(), target)
            changes.append((source, source.price_unit if exact else target, line.discount if exact else 0.0))
        request = self.env['clickerp.quotation.discount']._request(order, changes, self.reason_code, self.reason_note, self.competitor_ref, self_approve=self_approve)
        waiting = request.state == 'pending'
        approver = request.sudo().approval_request_id.approver_ids.user_id if waiting else None
        who = approver.name if approver and len(approver) == 1 else self.env._('penyetuju')
        applied = self.env._('Pesanan langsung memakai harga baru.') if request.after_confirm else self.env._('Penawaran siap dikirim.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'info' if waiting else 'success', 'title': self.env._('Diskon diajukan') if waiting else self.env._('Diskon diterapkan'),
            'message': self.env._('Menunggu keputusan %s. Anda akan diberi tahu.', who) if waiting else applied,
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class DiscountWizardLine(models.TransientModel):
    _name = 'clickerp.quotation.discount.wizard.line'
    _description = 'Baris Ajukan Diskon'

    wizard_id = fields.Many2one('clickerp.quotation.discount.wizard', required=True, ondelete='cascade')
    order_line_id = fields.Many2one('sale.order.line', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='order_line_id.currency_id')
    product_id = fields.Many2one(related='order_line_id.product_id')
    qty = fields.Float('Jumlah', related='order_line_id.product_uom_qty')
    current_price = fields.Monetary('Harga Sekarang', compute='_compute_current_price')
    discount = fields.Float('Disc.%', digits='Discount')
    target_price = fields.Monetary('Harga Baru')
    is_held = fields.Boolean(readonly=True)   # harga yang sudah diketik di bawah batas ikut diajukan walau tidak diubah lagi
    floor_price = fields.Monetary('Batas Bawah', compute='_compute_status', groups=LIMIT_VIEWERS)
    status = fields.Selection(STATUS, 'Status', compute='_compute_status')

    @api.depends('order_line_id')
    def _compute_current_price(self):
        for line in self:
            line.current_price = line.order_line_id._quote_net_price() if line.order_line_id else 0.0

    @api.depends('order_line_id', 'target_price')
    def _compute_status(self):
        for line in self:
            source = line.order_line_id
            info = source._quote_limit(line.target_price) if source else {'limit': 0.0, 'tier': False, 'known': False}
            line.sudo().floor_price = info['limit'] if info['known'] else 0.0
            same = source and not source.currency_id.compare_amounts(line.target_price, line.current_price)
            line.status = 'same' if same and not line.is_held else info['tier'] or 'direct'

    def _profit_warning(self):
        """Untuk penyetuju saja (ia berhak melihat biaya): produk yang rugi atau biayanya belum diisi."""
        loss, unknown = [], []
        for line in self:
            profit = line.order_line_id._quote_limit(line.target_price)['profit']
            if not profit:
                unknown.append(line.product_id.name)
            elif profit['net_profit'] < 0:
                loss.append(line.product_id.name)
        parts = []
        if loss:
            parts.append(self.env._('Dijual rugi: %s.', ', '.join(loss)))
        if unknown:
            parts.append(self.env._('Biaya belum diisi, jadi labanya tidak diketahui: %s.', ', '.join(unknown)))
        return ' '.join(parts) or False

    def _discounted(self):
        self.ensure_one()
        return self.currency_id.round(self.order_line_id.price_unit * (1 - self.discount / 100))

    def _implied_discount(self):
        full = self.order_line_id.price_unit
        return round(min(max((1 - self.target_price / full) * 100, 0.0), 100.0), 2) if full else 0.0

    # Kedua isian saling mengisi. Harga yang diketik tidak boleh bergeser karena dihitung balik dari persen yang sudah dibulatkan.
    @api.onchange('discount')
    def _onchange_discount(self):
        if self.order_line_id and float_compare(self.discount, self._implied_discount(), precision_digits=2):
            self.target_price = self._discounted()

    @api.onchange('target_price')
    def _onchange_target_price(self):
        if self.order_line_id and self.currency_id.compare_amounts(self._discounted(), self.target_price):
            self.discount = self._implied_discount()

    @api.constrains('discount', 'target_price')
    def _check_values(self):
        for line in self:
            if not 0 <= line.discount <= 100 or line.target_price < 0:
                raise ValidationError(self.env._('Diskon harus antara 0 dan 100%, dan harga baru tidak boleh minus.'))
