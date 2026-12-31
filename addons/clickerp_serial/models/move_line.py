"""Barang yang memang tidak bernomor: dicatat alasannya, lalu diperlakukan mesin stok seperti barang biasa."""
from odoo import api, fields, models
from odoo.exceptions import UserError

SKIPS = [('none', 'Barangnya tidak bernomor'), ('unreadable', 'Nomornya tidak terbaca'), ('other', 'Alasan lain')]
NO_SKIP = {'serial_skip': False, 'serial_note': False, 'serial_skip_user_id': False}


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    tracking = fields.Selection(related=None, compute='_compute_tracking', selection='_serial_tracking_choices')
    serial_checked = fields.Boolean('Nomor Dicocokkan', readonly=True, copy=False, help='Dipindai atau dikonfirmasi orang, bukan sekadar dipilihkan mesin stok.')
    serial_skip = fields.Selection(SKIPS + [('skipped', 'Dilewati')], 'Tanpa Nomor Karena', readonly=True, copy=False, index='btree_not_null')
    serial_note = fields.Char('Keterangan', readonly=True, copy=False)
    serial_skip_user_id = fields.Many2one('res.users', 'Dicatat Oleh', readonly=True, copy=False)

    @api.depends('product_id.tracking', 'serial_skip', 'lot_id', 'lot_name', 'picking_type_id.serial_mode', 'product_id.serial_rule', 'product_id.categ_id.serial_effective')
    def _compute_tracking(self):
        for line in self:
            free = not line.lot_id and not line.lot_name and line.product_id and (line.serial_skip or line.product_id._serial_free(line.move_id.picking_type_id))
            line.tracking = False if free else line.product_id.tracking

    def _serial_tracking_choices(self):
        return self.env['product.product'].fields_get(['tracking'], ['selection'])['tracking']['selection']

    def _serial_all(self):
        """Baris yang nomornya diminta, sudah terisi atau belum."""
        return self.filtered(lambda l: l.product_id.tracking == 'serial' and l.state not in ('done', 'cancel') and l.uom_id.compare(l.quantity, 0) > 0
                             and l.picking_id.picking_type_id.serial_mode not in (False, 'off'))

    def _serial_empty(self):
        return self._serial_all().filtered(lambda l: not l.lot_id and not l.lot_name and not l.serial_skip)

    def _serial_open(self):
        """Belum terisi, atau nomornya baru dipilihkan mesin dan belum dicocokkan dengan barangnya."""
        return self._serial_all().filtered(lambda l: not l.serial_skip and not ((l.lot_id or l.lot_name) and l.serial_checked))

    def _serial_mark(self, reason, note=''):
        self.sudo().write({'serial_skip': reason, 'serial_note': (note or '').strip() or False, 'serial_skip_user_id': self.env.uid})

    def _serial_single(self):
        """Satu unit dari baris ini, dalam satuan produknya. Sisanya tetap di baris semula."""
        self.ensure_one()
        unit, left = self.product_id.uom_id, self.quantity_product_uom - 1
        if unit.compare(left, 0) <= 0:
            return self
        self.write({'uom_id': unit.id, 'quantity': left})
        return self.copy({'uom_id': unit.id, 'quantity': 1, 'picked': self.picked})

    def _serial_old_place(self):
        """Letak stok tanpa nomor, untuk baris yang nomornya dilepas. Yang masih bebas didahulukan."""
        self.ensure_one()
        source = self.move_id.location_id or self.picking_id.location_id
        if source.should_bypass_reservation():
            return {}
        quants = self.env['stock.quant'].sudo().search([('product_id', '=', self.product_id.id), ('location_id', 'child_of', source.id), ('lot_id', '=', False), ('quantity', '>', 0)])
        quant = quants.filtered(lambda q: q.available_quantity > 0)[:1] or quants[:1]
        return quant._serial_place() if quant else {}

    def _serial_put(self, number, mine=None):
        """Pasang satu nomor di baris satu unit ini. Bila mesin sudah menyisihkannya untuk baris lain, keduanya bertukar: jumlah dan isian di sana tidak berubah."""
        self.ensure_one()
        source = self.move_id.location_id or self.picking_id.location_id
        lot, quant = self.product_id._serial_lookup(number, source, self.company_id)
        old = {'lot_id': self.lot_id.id, 'lot_name': False, 'location_id': self.location_id.id, 'package_id': self.package_id.id, 'owner_id': self.owner_id.id}
        holder = self.browse()
        if quant:
            holder = self.sudo().search([('lot_id', '=', lot.id), ('state', 'not in', ('done', 'cancel')), ('id', '!=', self.id), ('quantity', '>', 0)], limit=1)
            if holder and (holder.picked or holder.serial_checked) and holder not in (mine or self):
                raise UserError(self.env._('Nomor %(n)s sedang dipakai di %(d)s.', n=lot.name, d=holder.picking_id.name or holder.reference or holder.move_id.display_name))
            place = quant._serial_place()
        else:
            place = self._serial_old_place() if self.lot_id else {}
        self.write({'lot_id': lot.id, 'lot_name': False if lot else number, 'serial_checked': True, **place})
        if holder:
            holder.write({**old, 'serial_checked': False})

    def _serial_clear(self):
        """Lepas nomornya; unitnya diambil dari stok yang belum bernomor."""
        for line in self.filtered(lambda l: l.lot_id or l.lot_name):
            line.write({'lot_id': False, 'lot_name': False, 'serial_checked': False, **(line._serial_old_place() if line.lot_id else {})})

    def _serial_check_old_stock(self):
        """Hitung semua unit tanpa nomor atau bernomor baru di dokumennya, bukan hanya baris yang sedang diisi."""
        for (picking, product), lines in self.grouped(lambda l: (l.picking_id, l.product_id)).items():
            loose = picking.move_line_ids.filtered(lambda l: l.product_id == product and not l.lot_id and l.state not in ('done', 'cancel') and (l.lot_name or l.serial_skip))
            product._serial_old_stock(lines[0].move_id.location_id or picking.location_id, sum(loose.mapped('quantity_product_uom')))

    def write(self, vals):
        if (vals.get('lot_id') or vals.get('lot_name')) and 'serial_skip' not in vals:    # nomornya ketemu belakangan
            vals = {**vals, **NO_SKIP}
        return super().write(vals)
