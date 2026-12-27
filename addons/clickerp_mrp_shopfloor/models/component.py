import difflib
import re

from odoo import fields, models


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    sf_recorded = fields.Boolean('Dicatat Operator', copy=False, readonly=True,
                                 help='Nomor ini dicatat operator di Shop Floor sebagai yang benar-benar dipasang, bukan sekadar dipesankan sistem.')


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _sf_recorded_lines(self):
        return self.move_line_ids.filtered('sf_recorded')

    def _sf_sum(self, lines):
        """Jumlah baris dalam satuan komponen di pesanan produksi."""
        self.ensure_one()
        return sum(l.uom_id._compute_quantity(l.quantity, self.uom_id, round=False) for l in lines)

    def _sf_need(self):
        """Kebutuhan untuk jumlah yang sedang dikerjakan; sebelum mulai, untuk seluruh pesanan."""
        self.ensure_one()
        return self.should_consume_qty if self.raw_material_production_id.qty_producing else self.product_uom_qty

    def _sf_align(self):
        """Samakan jumlah dengan kebutuhan tanpa menyentuh nomor yang dicatat operator.

        Inti sistem berhenti menyesuaikan jumlah begitu ada satu baris yang ditandai terpakai, dan membuang baris yang tidak ditandai
        saat produksi ditutup. Karena itu penyesuaiannya dikerjakan di sini, lalu semua baris ditandai.
        """
        for move in self.filtered(lambda m: m.state not in ('done', 'cancel')):
            recorded = move._sf_recorded_lines()
            gap = move._sf_need() - move._sf_sum(move.move_line_ids)
            if move.uom_id.compare(gap, 0) < 0:
                # yang tanpa nomor dilepas lebih dulu, lalu yang terakhir dipesankan
                for line in (move.move_line_ids - recorded).sorted(lambda l: (bool(l.lot_id), -l.id)):
                    if move.uom_id.compare(gap, 0) >= 0:
                        break
                    have = move._sf_sum(line)
                    if move.uom_id.compare(have + gap, 0) <= 0:
                        line.unlink()
                        gap += have
                    else:
                        line.quantity = move.uom_id._compute_quantity(have + gap, line.uom_id, round=False)
                        gap = 0
            elif move.uom_id.compare(gap, 0) > 0:
                need = move.uom_id._compute_quantity(gap, move.product_id.uom_id, rounding_method='HALF-UP')
                quants = self.env['stock.quant']._get_reserve_quantity(move.product_id, move.location_id, need, uom_id=move.uom_id)
                self.env['stock.move.line'].create([move._prepare_move_line_vals(quantity=qty, reserved_quant=quant) for quant, qty in quants])
            move.picked = bool(recorded or move.raw_material_production_id.qty_producing)

    def _sf_quants(self, lot=None):
        """Stok bernomor ini di bawah lokasi bahan, dari rak yang isinya paling banyak. Tanpa nomor: semua stok komponen ini."""
        self.ensure_one()
        domain = [('product_id', '=', self.product_id.id), ('location_id', 'child_of', self.location_id.id), ('quantity', '>', 0)]
        if lot is not None:
            domain.append(('lot_id', '=', lot.id))
        return self.env['stock.quant'].search(domain, order='quantity desc, id')

    def _sf_similar(self, name, limit=5):
        """Nomor yang tersedia dan paling mirip dengan yang ditulis. O dan 0, juga I, L, dan 1, dianggap sama karena sering tertukar."""
        self.ensure_one()
        def plain(value):
            return re.sub(r'[^A-Z0-9]', '', (value or '').upper()).translate(str.maketrans('OIL', '011'))
        taken = self._sf_taken_elsewhere().lot_id
        names = [n for n in (self._sf_quants().lot_id - taken - self._sf_recorded_lines().lot_id).mapped('name') if n]
        by_plain = {}
        for n in names:
            by_plain.setdefault(plain(n), []).append(n)
        close = difflib.get_close_matches(plain(name), list(by_plain), n=limit, cutoff=0.7)
        return [n for key in close for n in by_plain[key]][:limit]

    def _sf_taken_elsewhere(self):
        """Nomor seri yang sudah dicatat terpasang di order lain yang belum ditutup."""
        self.ensure_one()
        if self.has_tracking != 'serial':
            return self.env['stock.move.line']
        return self.env['stock.move.line'].search([('product_id', '=', self.product_id.id), ('sf_recorded', '=', True), ('move_id', '!=', self.id),
                                                   ('state', 'not in', ('done', 'cancel'))])

    def _sf_objection(self, name, lot, qty):
        """Alasan nomor ini tidak bisa dipasang: (pesan, boleh dibuat dengan alasan). Kosong bila boleh."""
        self.ensure_one()
        if not self.product_id.is_storable:
            return '', False
        here = self.location_id.display_name
        if lot:
            other = self._sf_taken_elsewhere().filtered(lambda l: l.lot_id == lot)[:1]
            if other:
                return self.env._('Nomor %(n)s sudah dicatat terpasang di %(mo)s.', n=name, mo=other.move_id.raw_material_production_id.name), False
            unit = self.product_id.uom_id
            left = sum(self._sf_quants(lot).mapped('quantity'))
            if left:
                if unit.compare(self.uom_id._compute_quantity(qty, unit, round=False), left) <= 0:
                    return '', False
                return self.env._('Lot %(n)s tinggal %(left)g %(uom)s di stok.', n=name, left=left, uom=unit.name), True
            place = self.env['stock.quant'].search([('lot_id', '=', lot.id), ('quantity', '>', 0)], order='id desc', limit=1).location_id
            if place.usage in ('internal', 'transit'):
                return self.env._('Nomor %(n)s ada di %(place)s, bukan di %(here)s. Pindahkan dulu lewat gudang, atau pasang nomor lain.', n=name, place=place.display_name, here=here), False
            if place:
                return self.env._('Nomor %(n)s sudah keluar dari stok, terakhir tercatat di %(place)s.', n=name, place=place.display_name), False
        # Barang yang diterima sebelum pelacakan menyala belum punya nomor; nomornya boleh lahir saat dipasang.
        if self._sf_unnumbered(qty):
            return '', False
        return self.env._('Nomor %(n)s tidak ada di stok %(here)s.', n=name, here=here), True

    def _sf_unnumbered(self, qty):
        unit = self.product_id.uom_id
        return unit.compare(sum(self._sf_quants(self.env['stock.lot']).mapped('quantity')), self.uom_id._compute_quantity(qty, unit, round=False)) >= 0

    def _sf_record(self, lot, qty):
        """Tulis pemakaian nomor ini, diambil dari rak tempatnya tersimpan."""
        self.ensure_one()
        unit = self.product_id.uom_id
        todo, vals = self.uom_id._compute_quantity(qty, unit, round=False), []
        for quant in self._sf_quants(lot):
            if unit.compare(todo, 0) <= 0:
                break
            take = min(todo, quant.quantity)
            todo -= take
            vals.append((take, quant))
        if unit.compare(todo, 0) > 0:    # nomor baru: belum ada di rak mana pun
            vals.append((todo, self.env['stock.quant']))
        self.move_line_ids.filtered(lambda l: l.lot_id == lot).unlink()
        self.env['stock.move.line'].create([{
            'move_id': self.id, 'product_id': self.product_id.id, 'lot_id': lot.id, 'quantity': unit._compute_quantity(take, self.uom_id, round=False),
            'uom_id': self.uom_id.id, 'picked': True, 'sf_recorded': True, 'location_id': (quant.location_id or self.location_id).id,
            'location_dest_id': self.location_dest_id.id, 'package_id': quant.package_id.id, 'owner_id': quant.owner_id.id, 'company_id': self.company_id.id,
        } for take, quant in vals])
