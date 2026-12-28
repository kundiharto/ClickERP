from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html_escape as esc

from .move import DRAFT, plain

RELINK = {'product_id', 'product_qty', 'uom_id'}


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.model_create_multi
    def create(self, vals_list):
        orders = super(PurchaseOrder, self.with_context(supply_skip=True)).create(vals_list).with_env(self.env)
        orders._supply_refresh()
        return orders

    def write(self, vals):
        if 'order_line' in vals:        # sekali untuk seluruh PO, bukan sekali per baris
            out = super(PurchaseOrder, self.with_context(supply_skip=True)).write(vals)
        else:
            out = super().write(vals)
        if {'origin', 'company_id', 'order_line', 'picking_type_id'} & set(vals):
            self._supply_refresh()
        return out

    def _supply_refresh(self):
        """Kaitkan ulang PO yang masih draf ke pesanan yang disebut di Dokumen Sumber."""
        if self.env.context.get('supply_skip'):
            return
        Link = self.env['clickerp.supply.link']
        for order in self.sudo().filtered(lambda o: o.state in DRAFT):
            lines, company = order.order_line.filtered(lambda l: l.product_id.is_storable), order.company_id
            tied = order.order_line.move_dest_ids.filtered('sale_line_id')
            touched = tied.sale_line_id.order_id
            wrong = tied if company.supply_link_origin else tied.filtered(lambda m: any(l.product_id != m.product_id for l in m.created_purchase_line_ids & order.order_line))
            Link._unlink(wrong, order.order_line)
            named = order._dp_sale_orders().filtered(lambda s: s.state == 'sale') if company.supply_link_origin else self.env['sale.order']
            anyone = company.supply_link_waiting and not order.origin
            if lines and (named or anyone):
                for line in lines:
                    moves = Link._waiting_moves(line.product_id, company, None if anyone else named)
                    Link._link(line, moves)
                    touched |= moves.sale_line_id.order_id
            touched._sync_ready_date()

    def button_approve(self, force=False):
        """Kaitan draf dipindahkan ke penerimaannya. Dilepas dulu, karena bawaannya memesan sebanyak kebutuhan, bukan sebanyak jumlah PO."""
        self.filtered(lambda o: any(l.product_id.is_storable and not l.move_dest_ids.filtered(lambda m: m.state not in ('done', 'cancel')) for l in o.sudo().order_line))._supply_refresh()
        Link, tied = self.env['clickerp.supply.link'], {}
        for line in self.sudo().order_line:
            moves = line.move_dest_ids.filtered(lambda m: m.sale_line_id and m.state not in ('done', 'cancel') and not m._supply_is_native())
            if moves:
                tied[line] = moves.sale_line_id
                Link._unlink(moves, line)
        out = super().button_approve(force=force)
        for line, sale_lines in tied.items():
            Link._link(line, sale_lines.move_ids)
        self.env['sale.order.line'].concat(*tied.values()).sudo().order_id._sync_ready_date()
        return out

    def button_cancel(self):
        Link, news = self.env['clickerp.supply.link'], {}
        lines = self.sudo().order_line
        moves = (lines.move_dest_ids | lines.move_ids.filtered(lambda m: m.state != 'done').move_dest_ids).filtered(lambda m: m.sale_line_id and m.state not in ('done', 'cancel') and not m._supply_is_native())
        orders = moves.sale_line_id.order_id
        for order in self.sudo().filtered(lambda o: o.state == 'purchase'):
            waiting = order.order_line.move_ids.filtered(lambda m: m.state != 'done').move_dest_ids & moves
            if waiting:
                news[order] = waiting.sale_line_id.order_id
        Link._unlink(moves, lines)
        out = super().button_cancel()
        for order, sales in news.items():
            order._supply_tell(self.env._('Pesan ulang barang pesanan'), self.env._('PO ini batal, padahal barangnya ditunggu %s. Barangnya kembali ke Kebutuhan Pesanan.', ', '.join(sales.mapped('name'))))
        orders._sync_ready_date()
        return out

    def _supply_tell(self, summary, note):
        self.ensure_one()
        self.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=(self.user_id or self.env.user).id, summary=summary, note=esc(note))

    def action_supply_allocate(self):
        """Layar Alokasi untuk barang PO ini yang belum datang."""
        self.ensure_one()
        self.check_access('read')
        pickings = self.sudo().order_line.mapped(lambda line: line._supply_receipts()).picking_id
        if not pickings:
            raise UserError(self.env._('Semua barang PO ini sudah diterima.'))
        action = self.env['ir.actions.actions'].sudo()._for_xml_id('stock.allocation_report_action')
        return {**action, 'name': self.env._('Atur Alokasi'), 'context': {'active_model': 'stock.picking', 'active_ids': pickings.ids}}

    def button_draft(self):
        out = super().button_draft()
        self._supply_refresh()
        return out


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    supply_for = fields.Char('Untuk Pesanan', compute='_compute_supply_for', help='Pesanan pelanggan yang dipenuhi baris ini beserta jumlahnya. Selebihnya menjadi stok biasa.')

    @api.depends('move_dest_ids', 'move_ids.move_dest_ids', 'product_qty', 'order_id.state')
    def _compute_supply_for(self):
        for line in self:
            source, totals = line.sudo(), {}
            sources = source if source.order_id.state in DRAFT else source._supply_receipts()
            for move, parts in sources.move_dest_ids._supply_waiting()._supply_links().items():
                for part in parts:
                    if move.sale_line_id and part[3]._name == sources._name and part[3] in sources:
                        name = move.sale_line_id.order_id.name
                        totals[name] = totals.get(name, 0) + part[1]
            line.supply_for = ', '.join(f'{name} ({plain(self.env, source.product_id.uom_id._compute_quantity(qty, source.uom_id, round=False))})' for name, qty in totals.items()) or False

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.order_id._supply_refresh()
        return lines

    def write(self, vals):
        if not RELINK & set(vals):
            return super().write(vals)
        # PO yang sudah dikonfirmasi: lepas dulu supaya penerimaannya ikut jumlah baru, lalu kaitkan lagi sebanyak yang masih cukup
        Link, tied = self.env['clickerp.supply.link'], {}
        if 'product_qty' in vals:
            for line in self.sudo().filtered(lambda l: l.order_id.state == 'purchase' and l.uom_id.compare(l.product_qty, vals['product_qty']) != 0):
                moves = line._supply_receipts().move_dest_ids.filtered(lambda m: m.sale_line_id and not m._supply_is_native())
                if moves:
                    tied[line] = moves.sale_line_id
                    Link._unlink(moves, line)
        out = super().write(vals)
        for line, sale_lines in tied.items():
            Link._link(line, sale_lines.move_ids)
            sale_lines.order_id._sync_ready_date()
        self.order_id._supply_refresh()
        return out

    def unlink(self):
        orders, moves = self.order_id, self.sudo().move_dest_ids.filtered('sale_line_id')
        sales = moves.sale_line_id.order_id
        self.env['clickerp.supply.link']._unlink(moves, self.sudo())
        out = super().unlink()
        sales._sync_ready_date()
        orders.exists()._supply_refresh()
        return out

    def _supply_serves(self, move):
        """Barang yang sama, untuk perusahaan dan gudang yang sama. Kiriman langsung dari pemasok ke pelanggan tidak lewat gudang."""
        kind = self.order_id.picking_type_id
        return move.product_id == self.product_id and move.company_id == self.company_id and kind.code == 'incoming' and kind.warehouse_id == move.location_id.warehouse_id

    def _supply_receipts(self):
        """Penerimaan yang belum selesai, tanpa retur ke pemasok."""
        self.ensure_one()
        return self.move_ids.filtered(lambda m: m.state not in ('draft', 'done', 'cancel') and m.product_id == self.product_id and m.location_dest_id.usage != 'supplier')

    def _supply_free_qty(self):
        """Jumlah di baris ini yang belum dijanjikan ke pesanan mana pun, dalam satuan produk."""
        self.ensure_one()
        uom, draft = self.product_id.uom_id, self.order_id.state in DRAFT
        sources = self if draft else self._supply_receipts()
        # jumlah PO yang dikurangi bisa muncul sebagai retur yang menunggu, bukan penerimaan yang mengecil
        leaving = self.move_ids.filtered(lambda m: m.state not in ('draft', 'done', 'cancel') and m.location_dest_id.usage == 'supplier')
        total = self.uom_id._compute_quantity(self.product_qty, uom, rounding_method='HALF-UP') if draft else sum(sources.mapped('product_qty')) - sum(leaving.mapped('product_qty'))
        links = sources.move_dest_ids._supply_waiting()._supply_links()
        return total - sum(part[1] for parts in links.values() for part in parts if part[3]._name == sources._name and part[3] in sources)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _action_done(self):
        out = super()._action_done()
        self.sudo().move_ids.sale_line_id.order_id._sync_ready_date()        # yang terkirim langsung terlihat, juga bila belum sempat dihitung sebelumnya
        self.env['sale.order']._wake_ready_date()
        return out
