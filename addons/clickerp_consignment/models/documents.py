"""Tagihan dan PO barang titipan. Barangnya sudah laku, jadi tidak ada penerimaan baru dan nilainya langsung menjadi pokok penjualan, bukan persediaan."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error


class AccountMove(models.Model):
    _inherit = 'account.move'

    consign_settlement_id = fields.Many2one('clickerp.consign.settlement', 'Penagihan Barang Titipan', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')
    consign_diff_note = fields.Char(related='consign_settlement_id.diff_note', related_sudo=True)

    def _consign_own(self):
        """Penagihan yang dokumennya memang tagihan ini, bukan nota kredit atau salinannya."""
        return self.sudo().consign_settlement_id.filtered(lambda s: s.bill_id in self)

    def _consign_reversed(self):
        """Penagihan yang tagihannya dibalik penuh oleh dokumen ini."""
        return self.sudo().filtered(lambda m: m.reversed_entry_id and m.consign_settlement_id and m.state == 'posted').reversed_entry_id._consign_own().filtered(
            lambda s: s.currency_id.compare_amounts(sum(s.bill_id.reversal_move_ids.filtered(lambda r: r.state == 'posted').mapped('amount_total')), s.bill_id.amount_total) >= 0)

    def _reverse_moves(self, default_values_list=None, cancel=False):
        """Dokumen pembaliknya ikut mengenal penagihannya."""
        values = default_values_list or [{} for _move in self]
        for move, vals in zip(self, values):
            if move.sudo().consign_settlement_id:
                vals['consign_settlement_id'] = move.sudo().consign_settlement_id.id
        return super()._reverse_moves(values, cancel=cancel)

    def _post(self, soft=True):
        for move in self.filtered(lambda m: m.move_type in ('in_invoice', 'in_refund') and not m.reversed_entry_id):
            if move.invoice_line_ids.filtered(lambda l: l.consign_sold and not l.purchase_line_id) and not move._consign_own():
                raise guide_error(self.env, self.env._('Salinan tagihan barang titipan tidak bisa dikonfirmasi, supaya barangnya tidak ditagihkan dua kali. Hapus salinan ini, lalu klik “Tagihkan yang Laku” di Pembelian ▸ Order ▸ Pemasok Penitip.'),
                                  'clickerp_consignment.action_vendor', self.env._('Buka Pemasok Penitip'), operation='read')
        posted = super()._post(soft)
        posted._consign_reversed()._release()
        return posted

    def button_cancel(self):
        self._consign_keep_reversal()
        res = super().button_cancel()
        self._consign_own()._release()
        return res

    def button_draft(self):
        self._consign_keep_reversal()
        if gone := self._consign_own().filtered('cancelled'):
            raise guide_error(self.env, self.env._('Tagihan %s sudah dibatalkan dan barangnya bisa ditagihkan lagi. Buat yang baru di Pembelian ▸ Order ▸ Pemasok Penitip.', ', '.join(gone.mapped('name'))),
                              'clickerp_consignment.action_vendor', self.env._('Buka Pemasok Penitip'), operation='read')
        return super().button_draft()

    def _consign_keep_reversal(self):
        """Setelah dibalik penuh, barangnya sudah boleh ditagihkan lagi, jadi pembaliknya tidak boleh dicabut."""
        if self._consign_reversed().filtered('cancelled'):
            raise guide_error(self.env, self.env._('Dokumen ini membatalkan tagihan barang titipan, dan barangnya sudah bisa ditagihkan lagi. Buat tagihan yang baru di Pembelian ▸ Order ▸ Pemasok Penitip.'),
                              'clickerp_consignment.action_vendor', self.env._('Buka Pemasok Penitip'), operation='read')

    def unlink(self):
        self._consign_own()._release()
        self.filtered('consign_settlement_id').sudo().consign_settlement_id = False
        return super().unlink()

    # ------------------------------------------------------------------ pokok penjualan
    def _get_cogs_lines_vals(self):
        """Faktur yang terbit sebelum barangnya keluar memakai harga pokok produk. Bila ternyata yang keluar milik pemasok, pokoknya nol, dan bawaannya
        melewati baris bernilai nol tanpa mengoreksi yang sudah tercatat."""
        vals_list = super()._get_cogs_lines_vals()
        lines = self.env['account.move.line'].browse(self.env.context.get('cogs_origin_line_id')) or self.invoice_line_ids
        booked = (self.env['account.move.line'].browse(self.env.context.get('cogs_invoice_line_ids')) or self.line_ids).filtered(lambda l: l.display_type == 'cogs').grouped('cogs_origin_id')
        for line in lines.filtered(lambda l: l in booked and l.id not in {vals['cogs_origin_id'] for vals in vals_list}):
            if not line._use_inventory_valuation() or not line.cogs_move_ids._consigned() or not self.company_currency_id.is_zero(line._get_cogs_value()):
                continue
            for account, rows in booked[line].grouped('account_id').items():
                balance = sum(rows.mapped('balance'))
                if not self.company_currency_id.is_zero(balance):
                    vals_list.append({**self._get_cogs_common_vals(line), 'price_unit': 0, 'balance': -balance, 'account_id': account.id})
        return vals_list


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    consign_sold = fields.Boolean(readonly=True)        # barangnya milik pemasok sampai terjual, jadi tidak pernah masuk persediaan kita

    def _use_inventory_valuation(self):
        return False if self.consign_sold else super()._use_inventory_valuation()

    @api.depends('consign_sold')
    def _compute_account_id(self):
        super()._compute_account_id()
        for line in self:
            account = line.consign_sold and line.display_type == 'product' and line.company_id.sudo().consign_in_account_id
            if account:
                line.account_id = account


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    consign_settlement_id = fields.Many2one('clickerp.consign.settlement', 'Penagihan Barang Titipan', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')
    consign_diff_note = fields.Char(related='consign_settlement_id.diff_note', related_sudo=True)

    def _consign_own(self):
        return self.sudo().consign_settlement_id.filtered(lambda s: s.purchase_id in self)

    def button_approve(self, force=False):
        res = super().button_approve(force=force)
        for line in self.sudo().filtered(lambda o: o.state == 'purchase').order_line.filtered('consign_sold'):
            line.qty_received_manual = line.product_qty      # sudah diterima dulu sebagai titipan
        return res

    def _create_picking(self):
        """PO barang laku tidak punya penerimaan."""
        goods = self.filtered(lambda o: not o.sudo().consign_settlement_id)
        return super(PurchaseOrder, goods)._create_picking() if goods else True

    def action_merge(self):
        if mine := self.filtered(lambda o: o.sudo().consign_settlement_id and o.state in ('draft', 'sent')):
            raise UserError(self.env._('%s berisi barang titipan yang sudah laku, jadi tidak bisa digabung dengan PO lain. Keluarkan dari pilihan Anda.', ', '.join(mine.mapped('name'))))
        return super().action_merge()

    def _prepare_grouped_data(self, rfq):
        return (*super()._prepare_grouped_data(rfq), rfq.sudo().consign_settlement_id.id)

    def button_cancel(self):
        res = super().button_cancel()
        self._consign_own()._release()
        return res

    def button_draft(self):
        if self.filtered(lambda o: o.state == 'cancel')._consign_own().filtered('cancelled'):
            raise guide_error(self.env, self.env._('PO ini sudah dibatalkan dan barangnya bisa ditagihkan lagi. Buat yang baru di Pembelian ▸ Order ▸ Pemasok Penitip.'),
                              'clickerp_consignment.action_vendor', self.env._('Buka Pemasok Penitip'), operation='read')
        return super().button_draft()

    def unlink(self):
        self._consign_own()._release()
        self.filtered('consign_settlement_id').sudo().consign_settlement_id = False
        return super().unlink()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    consign_sold = fields.Boolean(readonly=True, copy=False)

    def _consign_alone(self):
        """Barang laku dan barang yang benar-benar dibeli tidak pernah dalam satu PO: yang satu tanpa penerimaan, yang lain harus diterima."""
        for line in self.sudo().filtered('product_id'):
            if bool(line.order_id.consign_settlement_id) != line.consign_sold:
                raise UserError(self.env._('%s khusus untuk barang titipan yang sudah laku. Buat PO lain untuk barang yang dibeli.', line.order_id.name) if line.order_id.consign_settlement_id
                                else self.env._('Baris barang titipan tidak bisa dipindahkan ke PO lain.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._consign_alone()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if {'order_id', 'consign_sold'} & set(vals):
            self._consign_alone()
        return res

    @api.depends('consign_sold')
    def _compute_qty_received_method(self):
        super()._compute_qty_received_method()
        self.filtered('consign_sold').qty_received_method = 'manual'

    def _prepare_stock_moves(self, picking=False):
        return [] if self.consign_sold else super()._prepare_stock_moves(picking)

    def _create_or_update_picking(self):
        return super(PurchaseOrderLine, self.filtered(lambda l: not l.consign_sold))._create_or_update_picking()

    def _prepare_account_move_line(self, move=False):
        return {**super()._prepare_account_move_line(move), 'consign_sold': self.consign_sold}


class StockRule(models.Model):
    _inherit = 'stock.rule'

    def _make_po_get_domain(self, company_id, values, partner):
        """Pengisian stok otomatis tidak menambah ke PO barang laku."""
        return (*super()._make_po_get_domain(company_id, values, partner), ('consign_settlement_id', '=', False))
