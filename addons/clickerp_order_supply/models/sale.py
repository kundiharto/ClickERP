"""Status pasokan tiap barang di pesanan. Isinya tidak pernah memuat pemasok, nomor PO, atau harga beli."""
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

from .move import DRAFT, plain

STAGES = ('open', 'preparing', 'incoming', 'ordered', 'making', 'shipped', 'ready', 'done')        # dari yang paling tertinggal
FIELDS = ('supply_state', 'supply_date', 'supply_text', 'supply_open_qty')


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    supply_state = fields.Selection([
        ('open', 'Belum diproses'), ('preparing', 'Disiapkan Pembelian'), ('incoming', 'Menunggu stok masuk'), ('ordered', 'Dipesan'),
        ('making', 'Diproduksi'), ('shipped', 'Dalam pengiriman'), ('ready', 'Siap dikirim'), ('done', 'Terkirim')], 'Status Pasokan', readonly=True, copy=False, index='btree_not_null')
    supply_date = fields.Date('Perkiraan Tiba', readonly=True, copy=False)
    supply_text = fields.Char('Pasokan', readonly=True, copy=False)
    supply_open_qty = fields.Float('Belum Diproses', digits='Product Unit', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get(name) for vals in vals_list for name in FIELDS):
            raise AccessError(self.env._('Status pasokan dihitung sistem dari stok dan pembelian.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and any(name in vals for name in FIELDS):
            raise AccessError(self.env._('Status pasokan dihitung sistem dari stok dan pembelian.'))
        if 'product_uom_qty' not in vals:
            return super().write(vals)
        # jumlah yang berubah setelah terkait: lepas dulu, sesuaikan, lalu kaitkan lagi sebanyak jumlah barunya
        Link, tied = self.env['clickerp.supply.link'], {}
        for line in self.sudo().filtered(lambda l: l.state == 'sale' and l.product_uom_id.compare(l.product_uom_qty, vals['product_uom_qty']) != 0):
            moves = line.move_ids._supply_waiting().filtered(lambda m: not m._supply_is_native() and (m.created_purchase_line_ids or m.move_orig_ids.purchase_line_id))
            if moves:
                tied[line] = moves._supply_purchase_lines()
                Link._unlink(moves)
        out = super().write(vals)
        for line, purchases in tied.items():
            Link._link(purchases, line.move_ids)
        if tied:
            self.sudo().order_id._sync_ready_date()
        return out

    def _supply_values(self, parts=None):
        self.ensure_one()
        moves = self.move_ids.filtered(lambda m: m.product_id.is_storable and m.state != 'cancel')
        if self.state != 'sale' or not moves:
            return dict.fromkeys(FIELDS[:3], False) | {'supply_open_qty': 0}
        waiting = self.move_ids._supply_waiting()
        parts = parts if parts is not None else waiting._supply_parts()
        total, dates = defaultdict(float), []
        for kind, qty, date in (part for move in waiting for part in parts.get(move, [])):
            total[kind] += qty
            if date:
                dates.append(self.company_id._clickerp_local_day(date))
        kit = moves.product_id != self.product_id
        if not kit and self.qty_delivered > 0:
            total['done'] = self.product_uom_id._compute_quantity(self.qty_delivered, self.product_id.uom_id, rounding_method='HALF-UP')
        state = next((stage for stage in STAGES if total.get(stage)), 'done' if self.qty_delivered > 0 else False)
        day = max(dates, default=False)
        return {'supply_state': state, 'supply_date': day, 'supply_text': self._supply_label(state, {} if kit else total, day), 'supply_open_qty': total['open']}

    def _supply_label(self, state, total, day):
        """"Dipesan · tiba 8 Jan", atau rinciannya bila jumlahnya terbagi. Memakai bahasa perusahaan karena teksnya disimpan."""
        if not state:
            return False
        lang = self.company_id.partner_id.lang or self.env.lang or 'en_US'
        line = self.with_context(lang=lang)
        _ = line.env._
        stages = [stage for stage in reversed(STAGES) if total.get(stage)]
        if len(stages) > 1:
            words = {'done': _('terkirim'), 'ready': _('siap'), 'shipped': _('dalam pengiriman'), 'making': _('diproduksi'), 'ordered': _('dipesan'), 'incoming': _('menunggu stok masuk'), 'preparing': _('disiapkan'), 'open': _('belum diproses')}
            text = ', '.join(f'{line._supply_number(total[stage])} {words[stage]}' for stage in stages)
        elif state == 'done' and line.product_uom_id.compare(line.qty_delivered, line.product_uom_qty) < 0:
            text = _('%(done)s dari %(all)s terkirim', done=plain(line.env, line.qty_delivered), all=plain(line.env, line.product_uom_qty))
        else:
            text = dict(line._fields['supply_state']._description_selection(line.env))[state]
        if not day:
            return text
        today = line.company_id._clickerp_local_day()
        shown = format_date(line.env, day, lang_code=lang, date_format='d MMM' if day.year == today.year else 'd MMM y')
        return _('%(text)s · %(day)s, belum datang', text=text, day=shown) if day < today else _('%(text)s · tiba %(day)s', text=text, day=shown)

    def _supply_number(self, qty):
        """Jumlah dalam satuan pesanan, tanpa nol di belakang koma."""
        return plain(self.env, self.product_id.uom_id._compute_quantity(qty, self.product_uom_id, round=False))

    def action_supply_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'views': [(False, 'form')], 'name': self.order_id.display_name}

    def _sync_supply(self):
        """Simpan yang berubah saja."""
        lines = self.sudo()
        waiting = lines.filtered(lambda l: l.state == 'sale').move_ids._supply_waiting()
        parts = waiting._supply_parts()
        for line in lines:
            vals = line._supply_values(parts)
            if any((line[name] or False) != (value or False) for name, value in vals.items()):
                line.write(vals)
        for move in lines.move_ids:
            qty = sum(part[1] for part in parts.get(move, []) if part[0] == 'open')
            if move.product_id.uom_id.compare(move.supply_open_qty, qty):
                move.supply_open_qty = qty


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.depends('order_line.supply_state')
    def _compute_ready_label(self):
        super()._compute_ready_label()
        for order in self.filtered(lambda o: o.ready_state == 'short'):
            states = set(order.order_line.mapped('supply_state'))
            if 'preparing' in states and 'open' not in states:
                order.ready_label = self.env._('Disiapkan Pembelian')

    def _action_confirm(self):
        """PO yang sudah lebih dulu menyebut nomor pesanan ini ikut terkait."""
        out = super()._action_confirm()
        for order in self:
            self.env['purchase.order'].sudo().search([('state', 'in', DRAFT), ('origin', 'like', order.name), ('company_id', '=', order.company_id.id)])._supply_refresh()
        return out

    def _action_cancel(self):
        """Barang yang sudah dipesan untuk pesanan ini tetap datang, sebagai stok biasa."""
        purchases = {}
        for order in self.sudo():
            moves = order.order_line.move_ids._supply_waiting().filtered(lambda m: not m._supply_is_native())
            for purchase in moves._supply_purchase_lines().order_id:
                purchases[purchase] = purchases.get(purchase, self.browse()) | order
            self.env['clickerp.supply.link']._unlink(moves)
        out = super()._action_cancel()
        for purchase, orders in purchases.items():
            purchase._supply_tell(self.env._('Pesanan pelanggannya batal'), self.env._('%s batal. Kurangi atau batalkan PO ini bila barangnya tidak perlu lagi; kalau tidak, barangnya menjadi stok biasa.', ', '.join(orders.mapped('name'))))
        self.sudo()._sync_ready_date()
        return out

    @api.model
    def _cron_sync_ready_date(self):
        companies = self.env['res.company'].sudo().search([])
        for company in companies.filtered('supply_release_auto'):
            Link = self.env['clickerp.supply.link'].with_company(company)
            Link._take_from_stock(Link._releasable_moves(company))
        super()._cron_sync_ready_date()
        for company in companies:
            self.env['clickerp.supply.link'].with_company(company)._sync_releasable(company)

    def _sync_ready_date(self):
        out = super()._sync_ready_date()
        for company, orders in self.sudo().grouped('company_id').items():
            orders.with_company(company).order_line._sync_supply()
        return out
