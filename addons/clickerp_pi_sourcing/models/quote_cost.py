"""Modal naik → penawaran pelanggan yang masih terbuka diberi tanda untuk ditinjau.

Sumbernya tiga: revisi kutipan pemasok, analisis biaya baru yang disetujui dengan biaya mendarat lebih tinggi, dan kurs yang naik melewati ambangnya.
Harga beli yang diubah langsung di daftar harga pemasok tidak terbaca. Yang terbaca sales hanya nama produknya. Harga beli, nama pemasok, dan besar kenaikannya tidak pernah ikut."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

OPEN = ('draft', 'sent')
PRICING = {'price_unit', 'discount', 'product_id'}
THRESHOLD = 'clickerp_pi_sourcing.cost_rise_pct'


def worth_telling(env, before, after):
    """Naik lebih dari batas di Pengaturan Sourcing. Batas 0 berarti setiap kenaikan."""
    limit = max(env['ir.config_parameter'].sudo().get_float(THRESHOLD), 0.0)
    return before > 0 and (after - before) / before * 100 > limit + 1e-6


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

    @on_event('pi.landed.cost.raised')
    def _flag_landed_cost(self, event, payload):
        """Biaya mendarat naik karena analisis baru atau kurs. Baris yang barangnya sekarang dibeli dari pemasok lain tidak ikut."""
        analysis = self.env['pi.cost.analysis'].sudo().browse(event.res_id).exists()
        if not analysis or not worth_telling(self.env, 100, 100 + (payload.get('pct') or 0)):
            return
        lines = self.env['sale.order.line'].sudo().search([
            ('product_id.product_tmpl_id', '=', analysis.product_tmpl_id.id), ('order_id.state', 'in', OPEN), ('company_id', '=', analysis.company_id.id), ('create_date', '<=', event.occurred_at)])
        lines.with_company(analysis.company_id).filtered(lambda line: line._pi_bought_from(analysis.partner_id))._pi_mark_cost_raised(event.occurred_at)


class CostAnalysis(models.Model):
    _inherit = 'pi.cost.analysis'

    def _emit_landed_raised(self, pct, source):
        self.ensure_one()
        self.env['clickerp.domain.event']._emit('pi.landed.cost.raised', self, {'pct': round(pct, 4)}, key=f'pi.landed.cost.raised:{self.id}:{source}')

    def _on_approved(self, request, actor):
        before = self.sudo().search([('product_tmpl_id', '=', self.product_tmpl_id.id), ('partner_id', '=', self.partner_id.id), ('company_id', '=', self.company_id.id),
                                     ('qty', '=', self.qty), ('state', 'in', ('approved', 'superseded')), ('id', '!=', self.id)], order='id desc', limit=1)
        super()._on_approved(request, actor)
        if before and before.landed_per_unit > 0 and self.landed_per_unit > before.landed_per_unit and not self._rise_already_told(before):
            self._emit_landed_raised((self.landed_per_unit - before.landed_per_unit) / before.landed_per_unit * 100, 'analisis')

    def _rise_already_told(self, before):
        """Kenaikannya berasal dari harga kutipan baru atau dari kurs yang sudah pernah dikabarkan."""
        today = fields.Date.context_today(self)

        def money(analysis):
            return analysis.quote_currency_id._convert(analysis.quote_unit_price, analysis.currency_id, analysis.company_id, today, round=False)
        by_quote = before.quotation_id != self.quotation_id and before.quotation_id.state == 'superseded' and money(self) > money(before)
        return by_quote or before.fx_drift_flagged and before.fx_drift_pct > 0 and self.fx_rate > before.fx_rate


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
        return worth_telling(self.env, money(was.unit_price, was.currency_id), money(now['price_discounted'], now['currency_id']))

    def _pi_bought_from(self, vendor):
        """Pemasok yang sekarang terpilih untuk jumlah ini memang `vendor`, atau belum ada harga pemasok sama sekali."""
        self.ensure_one()
        qty = self.product_uom_id._compute_quantity(self.product_uom_qty, self.product_id.uom_id) if self.product_uom_id else self.product_uom_qty
        seller = self.product_id._select_seller(quantity=qty, date=self.company_id._clickerp_local_day())
        return not seller or seller['supplierinfo'].partner_id.commercial_partner_id == vendor.commercial_partner_id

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
            order.pi_cost_note = self.env._('Modal naik sejak penawaran ini dibuat: %s. Ubah harganya, atau klik “Harga Tetap” bila tidak perlu diubah.', names) if names else False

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
                order.message_post(body=self.env._('Harga dipertahankan walau modalnya naik: %s.', names))
        return True
