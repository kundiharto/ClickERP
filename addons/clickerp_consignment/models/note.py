"""Catatan titipan: kirim, laku, dan tarik kembali. Barangnya berpindah lewat transfer biasa, dan yang laku menjadi pesanan biasa."""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

KINDS = [('send', 'Kirim Barang'), ('sold', 'Barang Laku'), ('back', 'Tarik Kembali')]
STATES = [('draft', 'Draf'), ('ready', 'Disiapkan Gudang'), ('done', 'Selesai'), ('cancel', 'Batal')]


class ConsignNote(models.Model):
    _name = 'clickerp.consign.note'
    _description = 'Catatan Titipan'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nomor', default='/', readonly=True, copy=False)
    kind = fields.Selection(KINDS, 'Jenis', required=True, default='send')
    point_id = fields.Many2one('clickerp.consign.point', 'Penerima Titipan', required=True, index=True, ondelete='restrict', tracking=True)
    company_id = fields.Many2one(related='point_id.company_id', store=True, index=True)
    user_id = fields.Many2one(related='point_id.user_id', store=True, string='Sales')
    date = fields.Date('Tanggal', required=True, default=lambda s: s.env.company._clickerp_local_day())
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    line_ids = fields.One2many('clickerp.consign.note.line', 'note_id', 'Barang', copy=True)
    note = fields.Text('Catatan')
    picking_ids = fields.One2many('stock.picking', 'consign_note_id', 'Transfer', readonly=True)
    picking_count = fields.Integer(compute='_compute_picking_count', compute_sudo=True)
    order_id = fields.Many2one('sale.order', 'Pesanan', readonly=True, copy=False, ondelete='set null', index='btree_not_null')
    held_note = fields.Char('Belum Dikonfirmasi Karena', readonly=True, copy=False)
    order_open = fields.Boolean(compute='_compute_order_open', compute_sudo=True)
    mine_to_change = fields.Boolean(compute='_compute_mine_to_change')

    @api.depends('name', 'kind', 'point_id')
    def _compute_display_name(self):
        labels = dict(self._fields['kind']._description_selection(self.env))
        for note in self:
            note.display_name = f'{labels.get(note.kind)} · {note.point_id.sudo().partner_id.name}' if note.point_id else note.name

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for note in self:
            note.picking_count = len(note.picking_ids)

    @api.depends('order_id.state')
    def _compute_order_open(self):
        for note in self:
            note.order_open = note.order_id.state in ('draft', 'sent')

    @api.depends_context('uid')
    def _compute_mine_to_change(self):
        for note in self:
            note.mine_to_change = not note._origin.id or note._origin.has_access('write')

    # ------------------------------------------------------------------ isian
    def _stock_lines(self):
        """Isi lokasi titipan sekarang. Yang ditarik diusulkan semuanya; yang laku diisi penggunanya."""
        return [Command.create({'product_id': product.id, 'lot_id': lot.id, 'qty': qty if self.kind == 'back' else 0}) for (product, lot), qty in self.point_id._free().items()]

    @api.onchange('point_id', 'kind')
    def _onchange_point(self):
        if self.point_id and self.kind != 'send':
            self.line_ids = [Command.clear(), *self._stock_lines()]
        elif self._origin.kind != self.kind and not self._origin.id and self.line_ids.filtered('stock_qty'):
            self.line_ids = [Command.clear()]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                vals.update(state='draft', order_id=False, held_note=False)
                vals.pop('picking_ids', None)
            vals['name'] = self.env['ir.sequence'].sudo().next_by_code('clickerp.consign.note') or '/'
        notes = super().create(vals_list)
        for note, vals in zip(notes, vals_list):
            if note.kind != 'send' and not vals.get('line_ids'):
                note.line_ids = note._stock_lines()
        return notes

    def write(self, vals):
        if not self.env.su:
            if {'state', 'order_id', 'held_note', 'name', 'picking_ids'} & set(vals):
                raise AccessError(self.env._('Statusnya berubah lewat tombol dan transfer Gudang.'))
            if {'kind', 'point_id', 'line_ids', 'date'} & set(vals) and self.filtered(lambda n: n.state != 'draft'):
                raise UserError(self.env._('Yang sudah diproses tidak bisa diubah. Buat catatan baru untuk perbedaannya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        if self.filtered(lambda n: n.state not in ('draft', 'cancel') or n.sudo().picking_ids):
            raise UserError(self.env._('Yang sudah disiapkan tidak dihapus. Klik “Batalkan”.'))

    def _locked(self, *states):
        """Catatan untuk penerima yang sama bergantian, supaya satu barang tidak tercatat dua kali."""
        self.ensure_one()
        self.check_access('write')
        point = self.sudo().point_id
        point.lock_for_update()
        self.sudo().lock_for_update()
        self.env.flush_all()
        self.env.invalidate_all()
        point.turn += 1         # proses yang bersamaan diulang dengan data terbaru, bukan memakai keadaan lama
        self.env.flush_all()
        if self.state not in states:
            raise UserError(self.env._('Catatan ini berstatus %s. Muat ulang halamannya.', dict(STATES)[self.state]))
        return self.sudo()

    def _check_there(self, lines):
        """Yang laku atau ditarik tidak boleh lebih dari yang tercatat di sana."""
        free = self.point_id._free()
        for line in lines:
            left = free.get((line.product_id, line.lot_id), 0)
            if line.product_id.uom_id.compare(line.qty, left) > 0:
                raise UserError(self.env._('%(p)s di %(w)s tinggal %(q)g menurut catatan. Periksa lagi jumlahnya, atau catat dulu kiriman yang belum tercatat.', p=line._label(), w=self.point_id.partner_id.display_name, q=left))

    # ------------------------------------------------------------------ kirim dan tarik
    def action_prepare(self):
        """Transfernya disiapkan; barangnya baru tercatat berpindah setelah Gudang memvalidasinya."""
        note = self._locked('draft')
        point, lines = note.point_id, note.line_ids.filtered(lambda l: l.product_id.uom_id.compare(l.qty, 0) > 0)
        if note.kind == 'sold':
            raise UserError(self.env._('Klik “Buat Pesanan” untuk barang yang laku.'))
        if not lines:
            raise UserError(self.env._('Isi barang dan jumlahnya.'))
        shelf = point.warehouse_id.lot_stock_id
        source, target = (shelf, point.location_id) if note.kind == 'send' else (point.location_id, shelf)
        if note.kind == 'back':
            note._check_there(lines)
        else:
            wanted = {}
            for line in lines:
                wanted[line.product_id, line.lot_id] = wanted.get((line.product_id, line.lot_id), 0) + line.qty
            for (product, lot), qty in wanted.items():
                free = self.env['stock.quant'].sudo().with_context(sale_ready_only=True)._get_available_quantity(product, source, lot_id=lot or None)
                if product.uom_id.compare(free, qty) < 0:
                    raise UserError(self.env._('%(p)s di %(l)s tinggal %(q)g yang bebas.', p=product.display_name + (f' {lot.name}' if lot else ''), l=source.display_name, q=max(free, 0)))
        kind = point.warehouse_id.int_type_id
        picking = self.env['stock.picking'].sudo().with_company(note.company_id).create({
            'picking_type_id': kind.id, 'partner_id': point.partner_id.id, 'location_id': source.id, 'location_dest_id': target.id, 'origin': note.name, 'consign_note_id': note.id, 'company_id': note.company_id.id,
            'scheduled_date': fields.Datetime.to_datetime(note.date),
            'move_ids': [Command.create({'product_id': line.product_id.id, 'product_uom_qty': line.qty, 'uom_id': line.product_id.uom_id.id, 'location_id': source.id, 'location_dest_id': target.id, 'company_id': note.company_id.id,
                                         'consign_line_id': line.id}) for line in lines]})
        picking.action_confirm()
        for move in picking.move_ids:
            move._consign_reserve(source, {move.consign_line_id.lot_id: move.product_qty})
        note.state = 'ready'
        self.message_post(body=self.env._('Transfer %s disiapkan untuk Gudang.', picking.name))
        return True

    def action_cancel(self):
        note = self._locked('draft', 'ready')
        note.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).with_context(consign_cancel=True).action_cancel()
        note.state = 'done' if note.picking_ids.filtered(lambda p: p.state == 'done') else 'cancel'
        return True

    def _settle(self):
        """Dipanggil setelah transfernya selesai."""
        for note in self.sudo().filtered(lambda n: n.state == 'ready' and n.kind != 'sold'):
            if note.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
                continue
            note.state = 'done'
            point = note.point_id
            point.invalidate_recordset(['stock_qty'])
            sent = sum(note.picking_ids.filtered(lambda p: p.state == 'done').move_ids.mapped('product_qty'))
            if note.kind == 'send' and (not point.count_from or point.stock_qty <= sent):
                point.count_from = note.company_id._clickerp_local_day()      # hitungannya mulai dari kiriman pertama
            note.message_post(body=self.env._('Barangnya sudah di penerima titipan.') if note.kind == 'send' else self.env._('Barangnya sudah kembali ke gudang.'), partner_ids=point.user_id.partner_id.ids)

    # ------------------------------------------------------------------ laku
    def action_sell(self):
        """Pesanan dan pengeluarannya dari lokasi titipan. Penahan harga, kredit, dan persetujuan yang biasa tetap berlaku."""
        note, _ = self._locked('draft'), self.env._
        if note.kind != 'sold':
            raise UserError(_('Tombol ini untuk barang yang laku.'))
        lines, point = note.line_ids.filtered(lambda l: l.product_id.uom_id.compare(l.qty, 0) > 0), note.point_id
        if note.date > note.company_id._clickerp_local_day():
            raise UserError(_('Tanggal hitungannya paling lambat hari ini.'))
        note._check_there(lines)
        for line in note.line_ids:
            line.stock_was = line.stock_qty
        if not lines:
            note.state = 'done'
            point._counted(note.date)
            self.message_post(body=_('Stoknya dihitung. Tidak ada yang laku.'))
            return True
        order = self.env['sale.order'].with_company(note.company_id).create({
            'partner_id': point.partner_id.id, 'company_id': note.company_id.id, 'warehouse_id': point.warehouse_id.id, 'user_id': point.user_id.id, 'origin': note.name,
            **({'pricelist_id': point.pricelist_id.id} if point.pricelist_id else {}),
            'order_line': [Command.create({'product_id': product.id, 'product_uom_id': product.uom_id.id, 'product_uom_qty': sum(group.mapped('qty'))}) for product, group in lines.grouped('product_id').items()]})
        order.sudo().consign_note_id = note
        order.sudo().order_line.write({'consign_point_id': point.id, 'consign_commission': point.commission})
        for row in order.sudo().order_line:
            lines.filtered(lambda l: l.product_id == row.product_id).sale_line_id = row
        note.write({'order_id': order.id, 'state': 'done'})
        point._counted(note.date)
        return self._confirm_order()

    def _confirm_order(self):
        """Dicoba dikonfirmasi sebagai penggunanya. Bila ada yang menahannya, pesanannya tetap draf beserta sebabnya."""
        order, note, result = self.order_id, self.sudo(), None
        try:
            with self.env.cr.savepoint():
                result = order.action_confirm()
                note.held_note = False
        except UserError as error:
            note.held_note = str(error)
        if order.state != 'sale' and isinstance(result, dict) and result.get('type') == 'ir.actions.act_window' and result.get('target') == 'new':
            return result
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'views': [(False, 'form')]}

    def _deliver_now(self):
        """Bila perusahaannya memilih begitu, pengeluarannya langsung divalidasi: barangnya memang sudah tidak ada."""
        if not self.company_id.consign_out_auto:
            return
        for picking in self.order_id.picking_ids.filtered(lambda p: p.location_id == self.point_id.location_id and p.state == 'assigned'):
            try:
                with self.env.cr.savepoint():
                    picking.move_ids.picked = True
                    picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            except UserError as error:
                self.message_post(body=self.env._('%(p)s menunggu divalidasi Gudang: %(e)s', p=picking.name, e=str(error)))

    def action_open_order(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.sudo().order_id.id, 'views': [(False, 'form')]}

    def action_open_pickings(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Transfer'), 'res_model': 'stock.picking', 'domain': [('consign_note_id', '=', self.id)], 'views': [(False, 'list'), (False, 'form')]}


class ConsignNoteLine(models.Model):
    _name = 'clickerp.consign.note.line'
    _description = 'Barang di Catatan Titipan'

    note_id = fields.Many2one('clickerp.consign.note', required=True, index=True, ondelete='cascade')
    kind = fields.Selection(related='note_id.kind')
    product_id = fields.Many2one('product.product', 'Barang', required=True, domain="[('is_storable', '=', True)]", ondelete='restrict')
    tracking = fields.Selection(related='product_id.tracking')
    lot_id = fields.Many2one('stock.lot', 'Nomor Seri', domain="[('product_id', '=', product_id)]", ondelete='restrict')
    stock_qty = fields.Float('Tercatat', compute='_compute_stock_qty', digits='Product Unit', help='Menurut catatan kita.')
    stock_was = fields.Float(readonly=True, copy=False, digits='Product Unit')
    counted = fields.Float('Sisa Dihitung', compute='_compute_counted', inverse='_inverse_counted', digits='Product Unit', help='Sisa barang yang benar-benar ada di sana. Yang laku dihitung dari selisihnya.')
    qty = fields.Float('Jumlah', required=True, digits='Product Unit')
    sale_line_id = fields.Many2one('sale.order.line', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    # ------------------------------------------------------------------ simpan
    def _only_draft(self):
        """Barisnya mengikuti catatannya, juga bila ditulis langsung tanpa lewat catatannya."""
        if not self.env.su and self.note_id.filtered(lambda n: n.state != 'draft'):
            raise UserError(self.env._('Yang sudah diproses tidak bisa diubah. Buat catatan baru untuk perbedaannya.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{**vals, 'sale_line_id': False, 'stock_was': 0} for vals in vals_list]
        lines = super().create(vals_list)
        lines._only_draft()
        return lines

    def write(self, vals):
        if not self.env.su and {'sale_line_id', 'stock_was'} & set(vals):
            raise AccessError(self.env._('Isian itu diatur sistem.'))
        self._only_draft()
        res = super().write(vals)
        if 'note_id' in vals:
            self._only_draft()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        self._only_draft()

    @api.depends('product_id', 'lot_id', 'note_id.point_id', 'note_id.kind', 'note_id.state')
    def _compute_stock_qty(self):
        for note, lines in self.grouped('note_id').items():
            live = note.state == 'draft' and note.kind != 'send' and note.point_id
            free = note.point_id._free() if live else {}
            for line in lines:
                line.stock_qty = free.get((line.product_id._origin, line.lot_id._origin), 0) if live else line.stock_was

    @api.depends('stock_qty', 'qty')
    def _compute_counted(self):
        for line in self:
            line.counted = line.stock_qty - line.qty

    def _inverse_counted(self):
        for line in self:
            line.qty = line.stock_qty - line.counted

    @api.onchange('counted')
    def _onchange_counted(self):
        self.qty = self.stock_qty - self.counted

    @api.constrains('qty')
    def _check_qty(self):
        for line in self:
            if line.product_id.uom_id.compare(line.qty, 0) < 0:
                raise ValidationError(self.env._('%s: hitungannya lebih banyak dari yang tercatat. Catat dulu kiriman yang belum tercatat.', line._label()))

    @api.constrains('lot_id', 'product_id', 'qty')
    def _check_serial(self):
        for line in self:
            if line.lot_id and line.lot_id.product_id != line.product_id:
                raise ValidationError(self.env._('Nomor seri %s bukan milik barang ini.', line.lot_id.name))
            if line.product_id.tracking == 'serial' and line.lot_id and line.qty not in (0, 1):
                raise ValidationError(self.env._('Satu nomor seri untuk satu unit. Tambahkan baris untuk unit lain.'))

    def _label(self):
        return self.product_id.display_name + (f' {self.lot_id.name}' if self.lot_id else '')
