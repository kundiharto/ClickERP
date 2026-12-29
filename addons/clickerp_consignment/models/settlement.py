"""Penagihan barang titipan yang laku: tiap pengiriman dan retur dihitung tepat satu kali, lalu menjadi tagihan atau PO biasa."""
from collections import defaultdict

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from .vendor import BUYER


class ConsignSettlement(models.Model):
    _name = 'clickerp.consign.settlement'
    _description = 'Penagihan Barang Titipan'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nomor', readonly=True, required=True)
    vendor_id = fields.Many2one('clickerp.consign.vendor', 'Pemasok Penitip', required=True, readonly=True, index=True, ondelete='restrict')
    partner_id = fields.Many2one(related='vendor_id.partner_id', store=True, string='Pemasok')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    date = fields.Date('Tanggal', required=True, readonly=True)
    line_ids = fields.One2many('clickerp.consign.settlement.line', 'settlement_id', 'Rincian', readonly=True)
    date_from = fields.Date('Laku Mulai', compute='_compute_totals', store=True)
    date_to = fields.Date('Laku Sampai', compute='_compute_totals', store=True)
    amount = fields.Monetary('Nilai', compute='_compute_totals', store=True)
    bill_id = fields.Many2one('account.move', 'Tagihan', readonly=True, ondelete='set null', index='btree_not_null')
    purchase_id = fields.Many2one('purchase.order', 'Order Pembelian', readonly=True, ondelete='set null', index='btree_not_null')
    turn = fields.Integer(readonly=True)
    diff_note = fields.Char('Selisih', compute='_compute_diff_note', compute_sudo=True)
    cancelled = fields.Boolean('Dibatalkan', readonly=True, tracking=True)

    _turn_unique = models.UniqueIndex('(vendor_id, turn) WHERE turn IS NOT NULL', 'Penagihan ini baru saja dibuat orang lain. Muat ulang halamannya.')

    @api.depends('line_ids.amount', 'line_ids.date')
    def _compute_totals(self):
        for rec in self:
            days = [rec.company_id._clickerp_local_day(moment) for moment in rec.line_ids.mapped('date')]
            rec.date_from, rec.date_to, rec.amount = min(days, default=False), max(days, default=False), sum(rec.line_ids.mapped('amount'))

    @api.depends('amount', 'cancelled', 'bill_id.invoice_line_ids.quantity', 'bill_id.invoice_line_ids.price_unit', 'bill_id.invoice_line_ids.discount', 'purchase_id.order_line.product_qty', 'purchase_id.order_line.price_unit',
                 'purchase_id.order_line.discount')
    def _compute_diff_note(self):
        """Dokumennya boleh dibetulkan, tetapi barangnya tetap dianggap sudah ditagihkan seluruhnya."""
        for rec in self:
            document = rec.bill_id or rec.purchase_id
            total = sum(line.quantity * line.price_unit * (1 - line.discount / 100) for line in rec.bill_id.invoice_line_ids.filtered('consign_sold')) * (-1 if rec.bill_id.move_type == 'in_refund' else 1) if rec.bill_id \
                else sum(line.product_qty * line.price_unit * (1 - line.discount / 100) for line in rec.purchase_id.order_line.filtered('consign_sold'))
            same = rec.cancelled or not document or not rec.currency_id.compare_amounts(total, rec.amount)
            rec.diff_note = False if same else self.env._('Nilai barang titipan di %(d)s %(a)s, sedangkan yang laku %(b)s. Selisihnya tidak ditagihkan lagi. Batalkan penagihannya bila ingin menyusun ulang.',
                                                          d=document.display_name, a=rec.currency_id.format(total), b=rec.currency_id.format(rec.amount))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Riwayat penagihan tidak dihapus. Klik “Batalkan” supaya barangnya bisa ditagihkan lagi.'))

    # ------------------------------------------------------------------ menyusun
    @api.model
    def _settle(self, vendor):
        """Dijalankan sebagai sistem setelah hak dan kuncinya diperiksa di pemasoknya."""
        rows, _, order = vendor._open_rows(), self.env._, vendor.company_id.consign_in_document == 'order'
        by_product = rows.grouped('product_id')
        net = {product: sum(group.mapped('open_qty')) for product, group in by_product.items()}
        sign = lambda product: product.uom_id.compare(net[product], 0)      # noqa: E731
        if order:       # PO tidak memuat jumlah minus; returnya dipotong dari penjualan berikutnya
            by_product = {product: group for product, group in by_product.items() if sign(product) >= 0}
        billed = [product for product in by_product if sign(product)]
        if not billed:
            raise UserError(_('Yang belum ditagihkan hanya retur. Returnya dipotong dari penjualan berikutnya.') if rows and any(sign(p) for p in net) else _('Belum ada barang titipan yang laku dan belum ditagihkan.'))
        if missing := [product for product in billed if product not in vendor._priced()]:
            raise UserError(_('Isi dulu harga titipnya: %s.', ', '.join(product.display_name for product in missing)))
        price = {line.product_id: line.price for line in vendor.line_ids}
        rec = self.create({
            'name': self.env['ir.sequence'].with_company(vendor.company_id).next_by_code('clickerp.consign.settlement') or '/', 'vendor_id': vendor.id, 'company_id': vendor.company_id.id, 'currency_id': vendor.currency_id.id,
            'date': vendor.company_id._clickerp_local_day(), 'turn': vendor.settle_no,
            'line_ids': [Command.create({'move_line_id': row.move_line_id.id, 'date': row.date, 'product_id': row.product_id.id, 'lot_id': row.lot_id.id, 'reference': row.reference, 'qty': row.open_qty, 'price': price.get(row.product_id, 0)})
                         for group in by_product.values() for row in group]})
        goods = [(product, net[product], price[product]) for product in billed]
        rec._make_order(goods) if order else rec._make_bill(goods)
        return rec

    def _make_bill(self, goods):
        """Bila returnya lebih besar dari yang laku, dokumennya nota kredit."""
        self.ensure_one()
        back = self.currency_id.compare_amounts(sum(qty * price for _product, qty, price in goods), 0) < 0
        self.bill_id = self.env['account.move'].with_company(self.company_id).create({
            'move_type': 'in_refund' if back else 'in_invoice', 'partner_id': self.partner_id.id, 'currency_id': self.currency_id.id, 'company_id': self.company_id.id, 'invoice_origin': self.name, 'consign_settlement_id': self.id,
            'invoice_line_ids': [Command.create({'product_id': product.id, 'product_uom_id': product.uom_id.id, 'quantity': -qty if back else qty, 'price_unit': price, 'consign_sold': True}) for product, qty, price in goods]})

    def _make_order(self, goods):
        self.ensure_one()
        self.purchase_id = self.env['purchase.order'].with_company(self.company_id).create({
            'partner_id': self.partner_id.id, 'currency_id': self.currency_id.id, 'company_id': self.company_id.id, 'origin': self.name, 'user_id': self.env.uid, 'consign_settlement_id': self.id,
            'order_line': [Command.create({'product_id': product.id, 'uom_id': product.uom_id.id, 'product_qty': qty, 'price_unit': price, 'consign_sold': True}) for product, qty, price in goods]})

    def _open_document(self):
        record = self.sudo().bill_id or self.sudo().purchase_id
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'views': [(False, 'form')]}

    def action_open_document(self):
        self.ensure_one()
        self.check_access('read')
        return self._open_document()

    # ------------------------------------------------------------------ membatalkan
    def action_cancel(self):
        self.ensure_one()
        if not self.env.su and not self.env.user.has_group(BUYER):
            raise AccessError(self.env._('Dibatalkan oleh Pembelian.'))
        rec = self.sudo()
        rec.vendor_id._turn()
        if rec.bill_id.state == 'posted' or rec.purchase_id.state == 'purchase':
            raise UserError(self.env._('%s sudah dikonfirmasi. Batalkan dokumen itu dulu.', (rec.bill_id or rec.purchase_id).display_name))
        if rec.bill_id.state == 'draft':
            rec.bill_id.button_cancel()
        elif rec.purchase_id.state in ('draft', 'sent', 'to approve'):
            rec.purchase_id.button_cancel()
        rec._release()
        return True

    def _release(self):
        """Barangnya kembali belum ditagihkan."""
        for rec in self.sudo().filtered(lambda r: not r.cancelled):
            rec.cancelled = True
            rec.message_post(body=self.env._('Penagihannya dibatalkan, jadi barangnya bisa ditagihkan lagi.'))

    def _by_product(self):
        """[(barang, laku, retur, bersih, harga, nilai)] untuk cetakannya."""
        self.ensure_one()
        groups = defaultdict(lambda: [0, 0, 0])
        for line in self.line_ids:
            row = groups[line.product_id]
            row[0 if line.qty > 0 else 1] += abs(line.qty)
            row[2] = line.price
        return [(product, sold, back, sold - back, price, (sold - back) * price) for product, (sold, back, price) in groups.items()]


class ConsignSettlementLine(models.Model):
    _name = 'clickerp.consign.settlement.line'
    _description = 'Rincian Penagihan Barang Titipan'
    _order = 'product_id, date, id'

    _move_once = models.Constraint('unique(settlement_id, move_line_id)', 'Satu pengiriman hanya sekali dalam satu penagihan.')

    settlement_id = fields.Many2one('clickerp.consign.settlement', required=True, index=True, ondelete='cascade')
    move_line_id = fields.Many2one('stock.move.line', required=True, index=True, ondelete='restrict')
    date = fields.Datetime('Tanggal')
    reference = fields.Char('Pengiriman')
    product_id = fields.Many2one('product.product', 'Barang', required=True, ondelete='restrict')
    lot_id = fields.Many2one('stock.lot', 'Nomor Seri', ondelete='restrict')
    qty = fields.Float('Laku', digits='Product Unit', help='Retur bertanda minus.')
    currency_id = fields.Many2one(related='settlement_id.currency_id')
    price = fields.Float('Harga Titip', digits='Product Price', aggregator=None)
    amount = fields.Monetary('Nilai', compute='_compute_amount', store=True)

    @api.depends('qty', 'price')
    def _compute_amount(self):
        for line in self:
            line.amount = line.qty * line.price
