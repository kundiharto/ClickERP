"""Jendela isian: satu baris per barang, nomornya dipindai atau ditempel sekaligus. Nomor yang dipilihkan mesin ikut tampil supaya dicocokkan."""
import re

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.move_line import NO_SKIP, SKIPS

SEPARATOR = re.compile(r'[\n\r\t,;]+')


class SerialEntry(models.TransientModel):
    _name = 'clickerp.serial.entry'
    _description = 'Isi Nomor Seri'

    picking_ids = fields.Many2many('stock.picking', readonly=True, help='Dokumen yang divalidasi setelah nomornya terisi.')
    batch_id = fields.Many2one('stock.picking.batch', readonly=True, ondelete='cascade')
    line_ids = fields.One2many('clickerp.serial.entry.line', 'entry_id')
    then_validate = fields.Boolean(readonly=True)
    may_skip = fields.Boolean(compute='_compute_flags')
    offered = fields.Boolean(compute='_compute_flags')
    many = fields.Boolean(compute='_compute_flags', help='Beberapa dokumen divalidasi sekaligus.')
    suggested = fields.Boolean(readonly=True, help='Ada nomor yang dipilihkan mesin stok.')

    @api.depends('line_ids.mode')
    def _compute_flags(self):
        for entry in self:
            modes = set(entry.line_ids.mapped('mode'))
            entry.may_skip = 'reason' in modes
            entry.offered = modes == {'optional'}
            entry.many = len(entry.line_ids.move_id.picking_id) > 1

    @api.model
    def _for_lines(self, lines, pickings=None, batch=None):
        if not lines:
            raise UserError(self.env._('Tidak ada barang yang diminta nomornya di dokumen ini.'))
        rows = []
        for move, own in lines.sorted(lambda l: (l.move_id.picking_id.id, l.move_id.sequence, l.move_id.id, l.id)).grouped('move_id').items():
            skipped = own.filtered('serial_skip')[:1]
            rows.append((0, 0, {'move_id': move.id, 'move_line_ids': [(6, 0, own.ids)], 'needed': round(sum(own.mapped('quantity_product_uom'))),
                                'serials': '\n'.join(l.lot_id.name or l.lot_name for l in own if l.lot_id or l.lot_name) or False,
                                'skip': skipped.serial_skip if skipped.serial_skip in dict(SKIPS) else False, 'note': skipped.serial_note}))
        return self.create({'picking_ids': [(6, 0, (pickings or self.env['stock.picking']).ids)], 'batch_id': batch and batch.id, 'then_validate': bool(pickings or batch), 'line_ids': rows,
                            'suggested': bool(lines.filtered(lambda l: l.lot_id and not l.serial_checked))})

    def action_save(self):
        """Simpan yang sudah ada; sisanya diisi nanti."""
        self.ensure_one()
        self._write_numbers(partial=True)
        return {'type': 'ir.actions.act_window_close'}

    def action_confirm(self):
        self.ensure_one()
        self._write_numbers()
        documents = (self.batch_id or self.picking_ids).with_context(serial_answered=True)
        if not documents:
            return {'type': 'ir.actions.act_window_close'}
        try:
            with self.env.cr.savepoint():
                result = documents.action_done() if self.batch_id else documents.button_validate()
        except UserError as error:      # tertahan hal lain, mis. pemeriksaan mutu: nomor yang sudah diketik jangan sampai hilang
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'type': 'warning', 'sticky': True, 'title': self.env._('Nomornya tersimpan, tetapi belum divalidasi'), 'message': str(error), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
        return result if isinstance(result, dict) else {'type': 'ir.actions.client', 'tag': 'soft_reload'}

    # ------------------------------------------------------------------ memeriksa
    def _check_twice(self):
        """Satu nomor hanya untuk satu unit, juga bila barangnya terbagi di beberapa baris."""
        rows = self.line_ids
        others = (rows.move_id.picking_id.move_line_ids - rows.move_line_ids).filtered(lambda l: (l.lot_id or l.lot_name) and (l.picked or l.serial_checked))
        seen = {(l.product_id.id, (l.lot_id.name or l.lot_name).lower()) for l in others}
        for row in rows:
            for number in row._numbers():
                key = row.product_id.id, number.lower()
                if key in seen:
                    raise UserError(self.env._('Nomor %(n)s dipakai dua kali untuk %(p)s.', n=number, p=row.product_id.display_name))
                seen.add(key)

    # ------------------------------------------------------------------ menulis
    def _write_numbers(self, partial=False):
        self._check_twice()
        plans, mine = [row._plan(partial) for row in self.line_ids], self.line_ids.move_line_ids
        for row, pool, numbers in plans:
            mine |= row._assign(pool, numbers, mine, partial)
        mine.exists()._serial_check_old_stock()


class SerialEntryLine(models.TransientModel):
    _name = 'clickerp.serial.entry.line'
    _description = 'Nomor Seri per Barang'

    entry_id = fields.Many2one('clickerp.serial.entry', required=True, ondelete='cascade')
    move_id = fields.Many2one('stock.move', readonly=True, required=True, ondelete='cascade')
    move_line_ids = fields.Many2many('stock.move.line', readonly=True)
    product_id = fields.Many2one(related='move_id.product_id')
    picking_name = fields.Char(related='move_id.picking_id.name', string='Dokumen')
    mode = fields.Selection(related='move_id.picking_type_id.serial_mode')
    needed = fields.Integer('Jumlah', readonly=True)
    serials = fields.Text('Nomor Seri', help='Pindai satu per satu, atau tempel sekaligus. Satu nomor per baris.')
    left = fields.Integer('Kurang', compute='_compute_left')
    skip = fields.Selection(SKIPS, 'Sisanya Tanpa Nomor')
    note = fields.Char('Keterangan')

    @api.depends('serials', 'needed')
    def _compute_left(self):
        for row in self:
            row.left = max(row.needed - len(row._numbers()), 0)

    def _numbers(self):
        return [part.strip() for part in SEPARATOR.split(self.serials or '') if part.strip()]

    def _plan(self, partial):
        """(baris isian, baris stok yang berubah, nomor yang belum terpasang). Nomor yang tidak diganti dibiarkan di tempatnya."""
        self.ensure_one()
        lines, name = self.move_line_ids.exists()._serial_all(), self.product_id.display_name
        if round(sum(lines.mapped('quantity_product_uom'))) != self.needed:
            raise UserError(self.env._('Jumlah %s di dokumennya sudah berubah. Tutup jendela ini, lalu buka lagi.', name))
        numbers = self._numbers()
        if len(numbers) > self.needed:
            raise UserError(self.env._('%(p)s hanya %(q)s unit, tetapi nomornya %(n)s.', p=name, q=self.needed, n=len(numbers)))
        missing = self.needed - len(numbers)
        if missing and not partial and self.mode != 'optional':
            if self.mode == 'required':
                raise UserError(self.env._('%(p)s: %(n)s unit belum bernomor. Untuk operasi ini nomornya wajib diisi.', p=name, n=missing))
            if not self.skip:
                raise UserError(self.env._('%(p)s: %(n)s unit belum bernomor. Isi nomornya, atau pilih alasannya.', p=name, n=missing))
        if missing and self.skip == 'other' and not (self.note or '').strip():
            raise UserError(self.env._('Tulis keterangannya untuk %s.', name))
        wanted, kept = {number.lower(): number for number in numbers}, lines.browse()
        for line in lines:
            if wanted.pop((line.lot_id.name or line.lot_name or '').lower(), None):
                kept |= line
        kept.filtered(lambda l: not l.serial_checked).write({'serial_checked': True})
        return self, lines - kept, list(wanted.values())

    def _assign(self, pool, numbers, mine, partial):
        """Pasang nomornya satu per unit, lalu catat alasan untuk sisanya. Mengembalikan baris hasil pecahannya."""
        self.ensure_one()
        pool.filtered('serial_skip').sudo().write(NO_SKIP)
        singles = pool.browse()
        for number in numbers:
            line = pool.sorted(lambda l: (l.quantity_product_uom, not l.lot_id, l.id))[:1]
            single = line._serial_single()
            if single == line:
                pool -= line
            single._serial_put(number, mine | singles)
            singles |= single
        pool._serial_clear()
        if pool and self.mode in ('optional', 'reason') and (self.skip or self.mode == 'optional' and not partial):
            pool._serial_mark(self.skip or 'skipped', self.note)
        return singles
