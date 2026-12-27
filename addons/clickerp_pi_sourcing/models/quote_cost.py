"""Harga beli naik lewat revisi kutipan pemasok → penawaran pelanggan yang masih terbuka diberi tanda untuk ditinjau.

Yang terbaca sales hanya nama produknya. Harga beli, nama pemasok, dan besar kenaikannya tidak pernah ikut."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

OPEN = ('draft', 'sent')
PRICING = {'price_unit', 'discount', 'product_id'}


class SourcingEvents(models.AbstractModel):
    _inherit = 'pi.sourcing.events'

    @on_event('pi.purchase.price.changed')
    def _flag_open_quotes(self, event, payload):
        """Tandai baris yang dibuat sebelum perubahan, bila harga beli untuk jumlahnya memang naik."""
        old = self.env['pi.supplier.quotation'].sudo().browse(event.res_id).exists()
        if not old:
            return
        lines = self.env['sale.order.line'].sudo().search([
            ('product_id.product_tmpl_id', 'in', old.line_ids.product_tmpl_id.ids), ('order_id.state', 'in', OPEN), ('company_id', '=', old.company_id.id), ('create_date', '<=', event.occurred_at)])
        lines.with_company(old.company_id).filtered(lambda line: line._pi_cost_went_up(old))._pi_mark_cost_raised(event.occurred_at)


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    pi_cost_raised_at = fields.Datetime('Modal Naik Sejak', readonly=True, copy=False, index='btree_not_null')

    def write(self, vals):
        if 'pi_cost_raised_at' in vals and not is_internal(self.env):
            raise AccessError(self.env._('Tanda modal naik ditulis sistem. Ubah harganya, atau klik "Harga Tetap".'))
        before = {line.id: (line.price_unit, line.discount, line.product_id) for line in self.sudo() if line.pi_cost_raised_at} if PRICING & set(vals) else {}
        out = super().write(vals)
        if before:
            internal(self.sudo().filtered(lambda l: l.id in before and before[l.id] != (l.price_unit, l.discount, l.product_id))).write({'pi_cost_raised_at': False})
        return out

    def _pi_cost_went_up(self, old):
        """Harga beli sekarang untuk jumlah ini dibanding harga di kutipan lama, dalam mata uang perusahaan."""
        self.ensure_one()
        company, product, today = self.company_id, self.product_id, self.company_id._clickerp_local_day()
        qty = self.product_uom_id._compute_quantity(self.product_uom_qty, product.uom_id) if self.product_uom_id else self.product_uom_qty
        was = old.line_ids.filtered(lambda l: l.product_tmpl_id == product.product_tmpl_id and l.min_qty <= max(qty, 1)).sorted('min_qty')[-1:]
        now = product._select_seller(quantity=qty, date=today)
        if not was or not now:
            return False

        def money(amount, currency):
            return currency._convert(amount, company.currency_id, company, today, round=False)
        return company.currency_id.compare_amounts(money(now['price_discounted'], now['currency_id']), money(was.unit_price, was.currency_id)) > 0

    def _pi_mark_cost_raised(self, moment):
        internal(self.sudo()).write({'pi_cost_raised_at': moment})
        for order in self.sudo().order_id:
            self.env['clickerp.domain.event']._emit('sale.cost.raised', order, {}, key=f'sale.cost.raised:{order.id}:{moment}')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    pi_cost_note = fields.Char('Tinjau Harga', compute='_compute_pi_cost_note')

    @api.depends('state', 'order_line.pi_cost_raised_at')
    @api.depends_context('lang')
    def _compute_pi_cost_note(self):
        for order in self:
            names = order._pi_raised_names()
            order.pi_cost_note = self.env._('Harga beli naik sejak penawaran ini dibuat: %s. Ubah harganya, atau klik “Harga Tetap” bila tidak perlu diubah.', names) if names else False

    def _pi_raised_lines(self):
        return self.order_line.filtered('pi_cost_raised_at') if self.state in OPEN else self.order_line.browse()

    def _pi_raised_names(self):
        self.ensure_one()
        return ', '.join(dict.fromkeys(line.product_id.name for line in self._pi_raised_lines()))

    def action_pi_keep_price(self):
        """Sales memutuskan harganya tidak berubah. Penawaran yang sudah dikirim tetap bisa disetujui pelanggan."""
        for order in self:
            order.check_access('write')
            names = order._pi_raised_names()
            if names:
                internal(order._pi_raised_lines().sudo()).write({'pi_cost_raised_at': False})
                order.message_post(body=self.env._('Harga dipertahankan walau harga belinya naik: %s.', names))
        return True
