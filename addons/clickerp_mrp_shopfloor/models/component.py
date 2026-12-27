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

    def _sf_source(self, lot):
        """Tempat nomor ini tersimpan di bawah lokasi bahan, supaya stoknya berkurang dari rak yang benar."""
        self.ensure_one()
        return self.env['stock.quant'].search([('product_id', '=', self.product_id.id), ('lot_id', '=', lot.id), ('location_id', 'child_of', self.location_id.id),
                                               ('quantity', '>', 0)], order='quantity desc, id', limit=1)
