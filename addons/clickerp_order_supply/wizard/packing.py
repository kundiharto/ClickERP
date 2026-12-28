from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from ..models.move import plain

HEADER = ('list_ref', 'waybill_ref', 'etd', 'eta')


class PackingBuild(models.TransientModel):
    """Isi satu kiriman pemasok. Yang diketik hanya jumlah yang dikirim; bawaannya semua sisa."""
    _name = 'clickerp.packing.build'
    _description = 'Isi Packing List'

    packing_id = fields.Many2one('stock.picking.batch', readonly=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    purchase_ids = fields.Many2many('purchase.order', string='PO', domain="[('state', '=', 'purchase'), ('receipt_status', 'in', ('pending', 'partial')), ('company_id', '=', company_id)]")
    list_ref = fields.Char('Nomor Packing List')
    waybill_ref = fields.Char('Nomor Resi')
    etd = fields.Date('Berangkat')
    eta = fields.Date('Perkiraan Tiba')
    line_ids = fields.One2many('clickerp.packing.build.line', 'wizard_id', 'Barang')
    same_note = fields.Char(compute='_compute_same_note')

    @api.depends('list_ref', 'waybill_ref', 'packing_id')
    def _compute_same_note(self):
        """Hanya mengingatkan: satu packing list memang bisa dikirim dalam dua resi."""
        for rec in self:
            seen = []
            for name in ('list_ref', 'waybill_ref'):
                value = (rec[name] or '').strip()
                exact = value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
                same = self.env['stock.picking.batch'].search([('packing_list', '=', True), ('state', '!=', 'cancel'), ('id', '!=', rec.packing_id.id), ('company_id', '=', rec.company_id.id), (name, '=ilike', exact)], limit=1) if value else False
                if same:
                    seen.append(self.env._('%(label)s %(value)s sudah ada di %(other)s.', label=rec._fields[name]._description_string(self.env), value=same[name], other=same.name))
            rec.same_note = ' '.join(seen) or False

    # ------------------------------------------------------------------ membuka
    @api.model
    def _open(self, purchases, packing=None):
        self.env['stock.picking.batch']._check_buyer()
        packing = packing or self.env['stock.picking.batch']
        purchases.check_access('read')
        if len(purchases.company_id) > 1:
            raise UserError(self.env._('PO yang dipilih milik perusahaan yang berbeda.'))
        rows = self._rows(purchases, packing)
        if purchases and not rows:
            raise UserError(self.env._('Tidak ada barang yang masih menunggu di PO ini. PO-nya harus sudah dikonfirmasi, dan barangnya belum masuk packing list lain.'))
        wizard = self.create({'packing_id': packing.id, 'company_id': (purchases.company_id or packing.company_id or self.env.company).id, 'purchase_ids': [Command.set(purchases.ids)],
                              'line_ids': [Command.create(row) for row in rows]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ubah Isi') if packing else self.env._('Buat Packing List'), 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'dialog_size': 'extra-large'}}

    @api.model
    def _rows(self, purchases, packing):
        moves = self.env['stock.picking.batch']._packing_moves_of(purchases)
        kinds = moves.filtered(lambda m: not m.picking_id.packing_list_id or m.picking_id.packing_list_id == packing).picking_id.picking_type_id
        if len(kinds) > 1:
            raise UserError(self.env._('Barangnya dikirim ke gudang yang berbeda: %s. Buat satu packing list untuk tiap gudang.', ', '.join(kinds.warehouse_id.mapped('name'))))
        rows = []
        for (line, product), group in moves.grouped(lambda m: (m.purchase_line_id, m.product_id)).items():
            uom = line.uom_id if product == line.product_id else product.uom_id      # satuan yang tertulis di PO; komponen paket memakai satuannya sendiri
            exact = [sum(part.mapped('product_qty')) for part in (group.filtered(lambda m: packing and m.picking_id.packing_list_id == packing), group.filtered(lambda m: not m.picking_id.packing_list_id))]
            inside, left = (product.uom_id._compute_quantity(qty, uom, rounding_method='HALF-UP') for qty in (exact[0], sum(exact)))
            if product.uom_id.compare(sum(exact), 0) > 0:
                rows.append({'purchase_line_id': line.id, 'product_id': product.id, 'uom_id': uom.id, 'left': left, 'qty': inside if packing else left, 'date_planned': line.date_planned,
                             'start': inside, 'left_exact': sum(exact), 'start_exact': exact[0]})
        return rows

    @api.onchange('purchase_ids')
    def _onchange_purchase_ids(self):
        """Tambah atau hapus PO tanpa menghilangkan jumlah yang sudah diketik."""
        typed = {(line.purchase_line_id.id, line.product_id.id): line.qty for line in self.line_ids}
        rows = self._rows(self.purchase_ids._origin, self.packing_id._origin)
        for row in rows:
            row['qty'] = min(typed.get((row['purchase_line_id'], row['product_id']), 0 if self.packing_id else row['left']), row['left'])
        self.line_ids = [Command.clear(), *(Command.create(row) for row in rows)]

    # ------------------------------------------------------------------ menyimpan
    def action_apply(self):
        self.ensure_one()
        Batch = self.env['stock.picking.batch']
        Batch._check_buyer()
        self.purchase_ids.check_access('read')
        targets = {}
        for line in self.line_ids:
            if line.uom_id.compare(line.qty, 0) < 0 or line.uom_id.compare(line.qty, line.left) > 0:
                raise UserError(self.env._('%(product)s: jumlah yang dikirim antara 0 dan %(left)s.', product=line.product_id.display_name, left=plain(self.env, line.left)))
            key = (line.purchase_line_id.sudo(), line.product_id.sudo())
            targets[key] = targets.get(key, 0) + line._exact_qty()
        packing = self.packing_id
        if packing:     # PO yang dihapus dari layar berarti barangnya dikeluarkan
            targets = {**dict.fromkeys(packing._packing_amounts(), 0), **targets}
        if not any(targets.values()) and not packing.sudo().list_picking_ids.filtered(lambda p: p.state == 'done'):
            raise UserError(self.env._('Isi jumlah yang dikirim, paling sedikit untuk satu barang.'))
        if packing and packing.state != 'in_progress':
            raise UserError(self.env._('Packing list ini sudah selesai.'))
        if not packing:
            kind = Batch._packing_moves_of(self.purchase_ids).filtered(lambda m: not m.picking_id.packing_list_id).picking_id.picking_type_id
            if len(kind) != 1:
                raise UserError(self.env._('Barang di PO ini baru saja berubah. Tutup layar ini, lalu buat lagi.'))
            packing = Batch.sudo().create({'packing_list': True, 'company_id': self.company_id.id, 'picking_type_id': kind.id, **{name: self[name] for name in HEADER}}).sudo(False)
        before = packing._packing_amounts()
        orders = packing.sudo().list_picking_ids.move_ids.move_dest_ids.sale_line_id.order_id
        packing._packing_set(targets)
        if packing.state == 'draft':
            packing.sudo().action_confirm()
        packing._packing_tell(before)
        packing._packing_sync(orders | packing.sudo().list_picking_ids.move_ids.move_dest_ids.sale_line_id.order_id)
        return {'type': 'ir.actions.act_window', 'name': packing.display_name, 'res_model': packing._name, 'res_id': packing.id, 'view_mode': 'form',
                'views': [(self.env.ref('clickerp_order_supply.view_packing_list_form').id, 'form')], 'target': 'current'}


class PackingBuildLine(models.TransientModel):
    _name = 'clickerp.packing.build.line'
    _description = 'Barang di Packing List'

    wizard_id = fields.Many2one('clickerp.packing.build', required=True, ondelete='cascade')
    purchase_line_id = fields.Many2one('purchase.order.line', required=True, readonly=True, ondelete='cascade')
    order_id = fields.Many2one(related='purchase_line_id.order_id', string='PO')
    partner_id = fields.Many2one(related='purchase_line_id.order_id.partner_id', string='Pemasok')
    supply_for = fields.Char(related='purchase_line_id.supply_for')
    product_id = fields.Many2one('product.product', 'Produk', required=True, readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', required=True, readonly=True)
    date_planned = fields.Datetime('Jadwal PO', readonly=True)
    left = fields.Float('Sisa', digits='Product Unit', readonly=True)
    qty = fields.Float('Dikirim', digits='Product Unit')
    start = fields.Float(readonly=True)
    # dalam satuan produk: 7 buah dari PO berlusin tampil 0,58, dan tidak boleh kembali menjadi 6,96
    left_exact = fields.Float(readonly=True)
    start_exact = fields.Float(readonly=True)

    def _exact_qty(self):
        self.ensure_one()
        for shown, exact in ((self.left, self.left_exact), (self.start, self.start_exact)):
            if self.uom_id.compare(self.qty, shown) == 0:
                return exact
        return self.uom_id._compute_quantity(self.qty, self.product_id.uom_id, rounding_method='HALF-UP')
