"""Nomor seri di layar pindai: diminta bila jenis operasinya meminta, dan bisa dilewati bila pilihannya mengizinkan."""
from odoo import api, models
from odoo.exceptions import UserError

from .move_line import SKIPS


class BarcodeService(models.AbstractModel):
    _inherit = 'clickerp.barcode.service'

    @api.model
    def _serial_types(self, doc):
        return doc.picking_type_id if doc._name == 'mrp.production' else self._pickings(doc).picking_type_id

    @api.model
    def _serial_modes(self, doc):
        return set(self._pickings(doc).picking_type_id.mapped('serial_mode')) - {False, 'off'}

    @api.model
    def _asks_lot(self, doc, product):
        if any(product._serial_free(kind) for kind in self._serial_types(doc)):
            return False
        return super()._asks_lot(doc, product)

    @api.model
    def _data(self, doc):
        modes, lines = self._serial_modes(doc), self._moves(doc).move_line_ids.filtered(lambda l: l.serial_skip and not l.lot_id)
        names = dict(self.env['stock.move.line']._fields['serial_skip']._description_selection(self.env))
        return {**super()._data(doc), 'serial_skipped': {str(line.id): names.get(line.serial_skip) for line in lines}, 'serial_may_skip': bool(modes) and 'required' not in modes,
                'serial_reasons': [{'id': key, 'name': name} for key, name in SKIPS]}

    # ------------------------------------------------------------------ memindai
    @api.model
    def _apply_lot_name(self, doc, code, ctx):
        """Huruf besar dan kecil dianggap sama, supaya satu alat tidak mendapat dua nomor."""
        products = self._tracked_candidates(doc, ctx).filtered(lambda p: p.tracking == 'serial')
        known = self.env['stock.lot'].search([('product_id', 'in', products.ids), ('name', '=ilike', code.replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_'))])
        return super()._apply_lot_name(doc, known.name if len(known) == 1 else code, ctx)

    @api.model
    def _apply_product(self, doc, product, qty, ctx, lot=None, lot_name=None):
        if product.tracking != 'serial' or not product.product_tmpl_id._serial_wanted() or doc._name == 'mrp.production':
            return super()._apply_product(doc, product, qty, ctx, lot=lot, lot_name=lot_name)
        moves = self._moves(doc).filtered(lambda m: m.product_id == product and m.state not in ('done', 'cancel'))
        if not (lot or lot_name):
            if not self._asks_lot(doc, product) and qty > 1 and moves.move_line_ids.lot_id:      # kardus isi beberapa, stoknya bernomor satu per satu
                for _unit in range(round(qty)):
                    res = super()._apply_product(doc, product, 1.0, ctx)
                return res
            return super()._apply_product(doc, product, qty, ctx)
        number, waiting = lot.name if lot else lot_name, moves.move_line_ids.filtered(lambda l: not l.picked and not l.serial_checked)
        if not moves.move_line_ids.filtered(lambda l: (l.lot_id.name or l.lot_name or '').lower() == number.lower()):
            for line in waiting.filtered(lambda l: l.uom_id != product.uom_id):     # dipesan per pak sebelum bernomor
                line.write({'uom_id': product.uom_id.id, 'quantity': line.quantity_product_uom})
            target = waiting.sorted(lambda l: (bool(l.lot_id), l.id))[:1]           # semua dipilihkan mesin: unit yang dipegang menggantikan salah satunya
            if target:
                target = target._serial_single()
                target._serial_put(number)
                lot, lot_name = target.lot_id or None, target.lot_name or None
        res = super()._apply_product(doc, product, qty, ctx, lot=lot, lot_name=lot_name)
        line = self.env['stock.move.line'].browse(res.get('line_id') or [])
        if line and not line.serial_checked:
            if waiting:
                line.serial_checked = True
            else:       # di luar permintaan: letak dan pemegang nomornya tetap diperiksa
                line._serial_put(number)
        line._serial_check_old_stock()
        return res

    @api.model
    def serial_skip(self, model, res_id, product_id, reason, note='', ctx=None, line_id=False):
        """Satu unit yang sedang dipegang memang tidak bernomor."""
        self._check_access()
        doc, ctx = self._container(model, res_id), dict(ctx or {})
        modes = self._serial_modes(doc)
        if not modes or 'required' in modes:
            raise UserError(self.env._('Untuk operasi ini nomornya wajib diisi.'))
        if reason not in dict(SKIPS):
            raise UserError(self.env._('Pilih alasannya.'))
        if reason == 'other' and not (note or '').strip():
            raise UserError(self.env._('Tulis keterangannya.'))
        waiting = self._moves(doc).move_line_ids._serial_open().filtered(lambda l: l.product_id.id == int(product_id) and (not line_id or l.id == int(line_id)))
        line = waiting.sorted(lambda l: (bool(l.lot_id), l.picked, l.id))[:1]
        if not line:
            raise UserError(self.env._('Semua barang ini sudah bernomor.'))
        line = line._serial_single()
        line._serial_clear()
        line.picked = True
        line._serial_mark(reason, note)
        line._serial_check_old_stock()
        ctx.pop('product_id', None)
        return self._res('ok', self.env._('%s dicatat tanpa nomor.', line.product_id.display_name), ctx=ctx, line_id=line.id, data=self._data(doc))

    @api.model
    def validate(self, model, res_id, backorder=None):
        self._check_access()
        doc = self._container(model, res_id)
        lines = self._pickings(doc)._serial_leaving() if doc._name != 'mrp.production' else self.env['stock.move.line']
        lines.filtered(lambda l: l.picking_id.picking_type_id.serial_mode == 'optional')._serial_empty()._serial_mark('skipped')
        lines = lines.filtered(lambda l: l.picking_id.picking_type_id.serial_mode != 'optional')._serial_open()
        if lines:
            waiting = ', '.join(f'{product.display_name} ({round(sum(own.mapped("quantity_product_uom")))})' for product, own in lines.grouped('product_id').items())
            return self._res('warning', self.env._('Nomor serinya belum lengkap: %s. Pindai barangnya, lalu nomornya.', waiting), data=self._data(doc))
        return super(BarcodeService, self.with_context(serial_answered=True)).validate(model, res_id, backorder)

    # ------------------------------------------------------------------ menghitung stok
    @api.model
    def _count_asks_lot(self, product, location):
        """Stok lama dihitung tanpa nomor. Nomor hanya dituntut bila semua stok di lokasi itu memang sudah bernomor."""
        if product.tracking == 'serial' and product.product_tmpl_id._serial_wanted():
            quants = self.env['stock.quant'].search([('product_id', '=', product.id), ('location_id', '=', location.id), ('quantity', '>', 0)]) if location else self.env['stock.quant']
            return bool(quants) and all(quant.lot_id for quant in quants)
        return super()._count_asks_lot(product, location)

    @api.model
    def _count_scan(self, code, ctx, times=1.0):
        """Nomor yang sudah dikenal, dipindai tepat setelah barangnya, menggantikan hitungan tanpa nomor tadi. Kode asing tetap ditolak seperti biasa."""
        old = self.env['stock.quant'].with_context(inventory_mode=True).browse(ctx.pop('serial_quant', None) or []).exists()
        found = self.resolve(code) if old else {}
        if found.get('type') == 'lot' and old.product_id.id in [lot['product']['id'] for lot in found['lots']]:
            ctx['product_id'] = old.product_id.id
            old.inventory_quantity = max(old.inventory_quantity - 1, 0)
            old.inventory_quantity_set = True
            return super()._count_scan(code, ctx, times)
        res = super()._count_scan(code, ctx, times)
        quant = self.env['stock.quant'].browse(res.get('quant_id') or [])
        if quant and not quant.lot_id and quant.product_id.tracking == 'serial':
            ctx['serial_quant'] = quant.id
        return res
