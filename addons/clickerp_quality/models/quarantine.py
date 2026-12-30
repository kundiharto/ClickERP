"""Barang yang gagal pemeriksaan wajib: jumlah yang gagal disimpan di karantina, dan hanya Manajer Mutu yang dapat melepasnya.
Lokasi karantina berada di luar gudang supaya tidak terhitung siap jual, tetapi nilainya tetap tercatat sebagai persediaan."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command

from odoo.addons.clickerp_guide.navigation import guide_error

RELEASE = object()   # penanda di memori; konteks dari peramban atau RPC berupa JSON sehingga tidak bisa menirunya
MANAGER = 'clickerp_quality.group_quality_manager'
FAIL_FIELDS = {'fail_action', 'fail_qty', 'fail_reason', 'fail_user_id', 'released_qty'}


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    quality_quarantine_id = fields.Many2one(
        'stock.location', 'Lokasi Karantina Mutu', check_company=True, copy=False, domain="[('usage', '=', 'internal'), ('warehouse_id', '=', False)]",
        help='Tempat barang yang gagal pemeriksaan wajib. Dibuat otomatis saat pertama kali diperlukan, di luar stok siap jual.')

    @api.constrains('quality_quarantine_id')
    def _check_quality_quarantine(self):
        for location in self.quality_quarantine_id:
            if location.usage != 'internal' or location.warehouse_id:
                raise ValidationError(self.env._('Lokasi karantina “%s” masih di dalam gudang, sehingga isinya terhitung siap jual. '
                                                 'Pilih lokasi internal di luar gudang.', location.display_name))

    def _get_quality_quarantine(self):
        """sudo: petugas gudang tidak perlu hak menyunting gudang untuk menahan barang."""
        self.ensure_one()
        warehouse = self.sudo()
        if not warehouse.quality_quarantine_id:
            warehouse.quality_quarantine_id = self.env['stock.location'].sudo().create({
                'name': self.env._('Karantina Mutu (%s)', warehouse.code), 'usage': 'internal', 'location_id': False, 'company_id': warehouse.company_id.id})
        return warehouse.quality_quarantine_id

    @api.model
    def _quality_quarantines(self):
        parents = self.sudo().with_context(active_test=False).search([('quality_quarantine_id', '!=', False)]).quality_quarantine_id
        return parents and self.env['stock.location'].sudo().with_context(active_test=False).search([('id', 'child_of', parents.ids)])


class QualityCheck(models.Model):
    _inherit = 'clickerp.quality.check'

    fail_action = fields.Selection([('quarantine', 'Masuk Karantina'), ('release', 'Dilepas Manajer Mutu')], 'Tindakan Barang Gagal', readonly=True, copy=False)
    fail_qty = fields.Float('Jumlah Gagal', digits='Product Unit', readonly=True, copy=False)
    released_qty = fields.Float('Sudah Dilepas dari Karantina', digits='Product Unit', readonly=True, copy=False)
    fail_reason = fields.Text('Alasan Dilepas', readonly=True, copy=False)
    fail_user_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(FAIL_FIELDS & set(vals) for vals in vals_list):
            raise AccessError(self.env._('Keputusan atas barang gagal hanya dicatat saat transfer atau order divalidasi.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if FAIL_FIELDS & set(vals):
                raise AccessError(self.env._('Keputusan atas barang gagal hanya dicatat saat transfer atau order divalidasi.'))
            if 'required' in vals and any(c.required and not vals['required'] for c in self) and not self.env.user.has_group(MANAGER):
                raise AccessError(self.env._('Hanya Manajer Mutu yang dapat membuat pemeriksaan wajib menjadi tidak wajib.'))
        return super().write(vals)

    def do_reset(self):
        quarantines = self.env['stock.warehouse']._quality_quarantines()
        for check in self.filtered('fail_action'):
            lines = check._fail_lines()
            if lines:   # belum selesai, jadi keputusan lamanya dibatalkan
                for line in lines.filtered(lambda l: l.location_dest_id in quarantines):
                    line.location_dest_id = line.move_id.location_dest_id
                check.sudo().write(dict.fromkeys(FAIL_FIELDS, False))
        return super().do_reset()

    def _fail_lines(self, done=False):
        """Baris barang yang diperiksa pada transfer atau order produksinya."""
        self.ensure_one()
        moves = self.sudo().picking_id.move_ids | self.sudo().production_id.move_finished_ids
        return moves.filtered(lambda m: m.state == 'done' if done else m.state not in ('done', 'cancel')).move_line_ids.filtered(
            lambda l: l.product_id == self.product_id and l.quantity_product_uom > 0
            and (not self.serial or l._quality_serial() == self.serial))

    def _fail_unsettled(self):
        """Pemeriksaan wajib yang gagal, tetapi barangnya masih akan masuk stok atau dikirim ke pelanggan. Retur ke pemasok tidak termasuk."""
        failed = self.sudo().filtered(lambda c: c.required and c.quality_state == 'fail' and c.fail_action != 'release')
        if not failed:
            return self.browse()
        quarantines, result = self.env['stock.warehouse']._quality_quarantines(), self.browse()
        for check in failed:
            lines = check._fail_lines()
            kept = lines.filtered(lambda l: l.location_dest_id in quarantines)
            going = (lines - kept).filtered(lambda l: l.location_dest_id.usage in ('internal', 'transit', 'customer'))
            settled = check.fail_action == 'quarantine' and check.product_id.uom_id.compare(sum(kept.mapped('quantity_product_uom')), check.fail_qty) >= 0
            if going and not settled:
                result |= check
        return result.with_env(self.env)

    def _fail_window(self):
        """Jendela barang gagal: bawaannya seluruh jumlah masuk karantina."""
        groups = {}
        for line in self.env['stock.move.line'].union(*[check._fail_lines() for check in self]):
            key = (line.product_id, line.lot_id, line.lot_name)
            groups[key] = groups.get(key, self.env['stock.move.line']) | line
        wizard = self.env['clickerp.quality.fail.wizard'].create({
            'check_ids': [Command.set(self.ids)],
            'line_ids': [Command.create({'product_id': product.id, 'lot_label': lot.name or name, 'move_line_ids': [Command.set(lines.ids)],
                                         'qty': sum(lines.mapped('quantity_product_uom'))}) for (product, lot, name), lines in groups.items()]})
        return wizard._open()

    def _fail_documents(self):
        return [*self.sudo().picking_id, *self.sudo().production_id]


class QualityAlert(models.Model):
    _inherit = 'clickerp.quality.alert'

    quarantine_qty = fields.Float('Masih di Karantina', digits='Product Unit', compute='_compute_quarantine_qty')

    @api.depends('check_id.fail_qty', 'check_id.released_qty', 'check_id.fail_action')
    def _compute_quarantine_qty(self):
        for alert in self:
            alert.quarantine_qty = sum(qty for _location, _lot, qty in alert._quarantine_stock())

    def _quarantine_stock(self):
        """[(lokasi, lot, jumlah)] barang peringatan ini yang masih ada di karantina."""
        check = self.sudo().check_id
        if check.fail_action != 'quarantine':
            return []
        quarantines, stored = self.env['stock.warehouse']._quality_quarantines(), {}
        for line in check._fail_lines(done=True).filtered(lambda l: l.location_dest_id in quarantines):
            key = (line.location_dest_id, line.lot_id)
            stored[key] = stored.get(key, 0.0) + line.quantity_product_uom
        result, left, uom = [], check.fail_qty - check.released_qty, check.product_id.uom_id
        returned, scrapped, _released = check._fail_lines(done=True).move_id._quarantine_exits()
        for line in returned | scrapped:
            key = (line.location_id, line.lot_id)
            if key in stored:
                stored[key] -= line.quantity_product_uom
                left -= line.quantity_product_uom
        for (location, lot), qty in stored.items():
            qty = min(qty, left, self.env['stock.quant'].sudo()._get_available_quantity(check.product_id, location, lot_id=lot or None, strict=bool(lot)))
            if uom.compare(qty, 0) > 0:
                result.append((location, lot, qty))
                left -= qty
        return result

    def action_release_quarantine(self):
        self.ensure_one()
        self.env['clickerp.quality.fail.wizard']._check_manager()
        stock = self._quarantine_stock()
        if not stock:
            raise UserError(self.env._('Tidak ada lagi barang dari peringatan ini di karantina.'))
        return self.env['clickerp.quality.fail.wizard'].create({
            'alert_id': self.id, 'line_ids': [Command.create({
                'product_id': self.check_id.product_id.id, 'lot_id': lot.id, 'lot_label': lot.name, 'location_id': location.id,
                'qty': qty}) for location, lot, qty in stock]})._open()


class FailWizard(models.TransientModel):
    _name = 'clickerp.quality.fail.wizard'
    _description = 'Barang Gagal Pemeriksaan'

    check_ids = fields.Many2many('clickerp.quality.check', string='Pemeriksaan Gagal', readonly=True)
    alert_id = fields.Many2one('clickerp.quality.alert', 'Peringatan Mutu', readonly=True)
    line_ids = fields.One2many('clickerp.quality.fail.wizard.line', 'wizard_id', 'Barang')
    reason = fields.Text('Alasan')
    can_quarantine = fields.Boolean(compute='_compute_choices')
    can_release = fields.Boolean(compute='_compute_choices')

    @api.depends('check_ids', 'alert_id')
    @api.depends_context('uid')
    def _compute_choices(self):
        for wizard in self:
            usages = wizard.line_ids.sudo().move_line_ids.location_dest_id.mapped('usage')
            wizard.can_quarantine = not wizard.alert_id and 'customer' not in usages
            wizard.can_release = self.env.user.has_group(MANAGER)

    @api.model
    def _check_manager(self):
        if not self.env.user.has_group(MANAGER):
            raise UserError(self.env._('Barang yang gagal pemeriksaan hanya dapat dilepas oleh Manajer Mutu.'))

    def _open(self):
        # Pilihan sebelumnya (mis. backorder) dibawa di konteks supaya tidak ditanyakan ulang sesudah jendela ini.
        context = {key: value for key, value in self.env.context.items() if not key.startswith('default_') and value is not RELEASE}
        return {'type': 'ir.actions.act_window', 'name': self.env._('Lepas dari Karantina') if self.alert_id else self.env._('Barang Gagal Pemeriksaan'),
                'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': context}

    def _resume(self):
        """Lanjutkan validasi yang tadi berhenti."""
        pickings, productions = self.check_ids.picking_id, self.check_ids.production_id
        if productions:
            return productions.button_mark_done()
        return pickings.browse(self.env.context.get('button_validate_picking_ids') or pickings.ids).button_validate()

    def _note(self, body):
        for record in [*self.check_ids._fail_documents(), *self.check_ids.sudo().alert_ids, *self.alert_id.sudo()]:
            record.message_post(body=body, author_id=self.env.user.partner_id.id)

    def _labels(self, lines):
        return ', '.join(f'{line.qty:g} {line.uom_id.name} {line.product_id.display_name}' + (f' ({line.lot_label})' if line.lot_label else '') for line in lines)

    def action_quarantine(self):
        self.ensure_one()
        if not self.can_quarantine:
            raise UserError(self.env._('Barang ini sedang dikirim ke pelanggan, jadi tidak bisa dialihkan ke karantina. '
                                       'Ganti barangnya lalu klik “Periksa Ulang”, atau minta Manajer Mutu melepasnya.'))
        checks = self.check_ids._fail_unsettled()
        self.line_ids._check_amounts()
        for check in checks:
            qty = sum(self.line_ids.filtered(lambda l: l.move_line_ids.sudo() & check._fail_lines()).mapped('qty'))
            if check.product_id.uom_id.compare(qty, 0) <= 0:
                raise UserError(self.env._('Isi jumlah %(p)s yang gagal “%(c)s”. Bila ternyata semuanya baik, tutup jendela ini lalu klik '
                                           '“Periksa Ulang” pada pemeriksaannya.', p=check.product_id.display_name, c=check.title))
            check.sudo().write({'fail_action': 'quarantine', 'fail_qty': qty, 'released_qty': 0, 'fail_reason': False, 'fail_user_id': self.env.uid})
        failed = self.line_ids.filtered(lambda l: l.uom_id.compare(l.qty, 0) > 0)
        for line in failed:
            line._send_to_quarantine()
        self._note(self.env._('%(items)s masuk karantina karena gagal pemeriksaan: %(checks)s.', items=self._labels(failed), checks=checks._titles()))
        return self._resume()

    def action_release(self):
        self.ensure_one()
        self._check_manager()
        if not (self.reason or '').strip():
            raise UserError(self.env._('Tulis alasan barang ini boleh dilepas walau gagal pemeriksaan.'))
        if self.alert_id:
            return self._release_from_quarantine()
        self.check_ids.sudo().write({
            'fail_action': 'release', 'fail_qty': 0, 'released_qty': 0, 'fail_reason': self.reason, 'fail_user_id': self.env.uid})
        self._note(self.env._('Dilepas walau gagal pemeriksaan: %(checks)s. Alasan: %(reason)s', checks=self.check_ids._titles(), reason=self.reason))
        return self._resume()

    def _release_from_quarantine(self):
        self.line_ids._check_amounts()
        lines = self.line_ids.filtered(lambda l: l.uom_id.compare(l.qty, 0) > 0)
        if not lines:
            raise UserError(self.env._('Isi jumlah yang dilepas.'))
        check = self.alert_id.sudo().check_id
        for location, group in lines.grouped('location_id').items():
            warehouse = self.env['stock.warehouse'].sudo().search([('quality_quarantine_id', 'parent_of', location.id)], limit=1)
            place = {'product_id': check.product_id.id, 'uom_id': check.product_id.uom_id.id, 'company_id': warehouse.company_id.id,
                     'location_id': location.id, 'location_dest_id': warehouse.lot_stock_id.id}
            move = self.env['stock.move'].sudo().create({
                **place, 'origin': self.alert_id.name, 'product_uom_qty': sum(group.mapped('qty')),
                'move_line_ids': [Command.create({**place, 'lot_id': line.lot_id.id, 'quantity': line.qty, 'picked': True}) for line in group]})
            move._action_confirm(merge=False)
            move.picked = True
            move.with_context(quality_release=RELEASE)._action_done()
        check.released_qty += sum(lines.mapped('qty'))
        self._note(self.env._('%(items)s dilepas dari karantina ke stok. Alasan: %(reason)s', items=self._labels(lines), reason=self.reason))
        return {'type': 'ir.actions.act_window_close'}


class FailWizardLine(models.TransientModel):
    _name = 'clickerp.quality.fail.wizard.line'
    _description = 'Baris Barang Gagal'

    wizard_id = fields.Many2one('clickerp.quality.fail.wizard', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Produk', required=True, readonly=True)
    lot_id = fields.Many2one('stock.lot', readonly=True)
    lot_label = fields.Char('Lot/Serial', readonly=True)
    location_id = fields.Many2one('stock.location', readonly=True)
    move_line_ids = fields.Many2many('stock.move.line', readonly=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Satuan')
    qty_done = fields.Float('Jumlah', digits='Product Unit', compute='_compute_qty_done')
    qty = fields.Float('Jumlah Diproses', digits='Product Unit')

    @api.depends('move_line_ids', 'location_id')
    def _compute_qty_done(self):
        for line in self:
            if line.wizard_id.alert_id:
                line.qty_done = sum(qty for location, lot, qty in line.wizard_id.alert_id._quarantine_stock()
                                    if location == line.location_id.sudo() and lot == line.lot_id.sudo())
            else:
                line.qty_done = sum(line.sudo().move_line_ids.mapped('quantity_product_uom'))

    def _check_amounts(self):
        for line in self:
            if line.uom_id.compare(line.qty, 0) < 0 or line.uom_id.compare(line.qty, line.qty_done) > 0:
                raise UserError(self.env._('Jumlah %(p)s harus antara 0 dan %(m)g.', p=line.product_id.display_name, m=line.qty_done))

    def _send_to_quarantine(self):
        self.ensure_one()
        left, uom = self.qty, self.uom_id
        for line in self.sudo().move_line_ids:
            if uom.compare(left, 0) <= 0:
                break
            warehouse = line.move_id.picking_type_id.warehouse_id or line.location_dest_id.warehouse_id
            target = {'location_dest_id': warehouse._get_quality_quarantine().id, 'result_package_id': False}
            part, total = min(left, line.quantity_product_uom), line.quantity_product_uom
            if uom.compare(part, total) < 0:   # sebagian lulus: sisanya tetap ke tujuan semula
                picked = line.picked
                line.write({'uom_id': uom.id, 'quantity': total - part})
                line.copy({**target, 'uom_id': uom.id, 'quantity': part, 'picked': picked, 'lot_id': line.lot_id.id, 'lot_name': line.lot_name})
            else:
                line.write(target)
            left -= part


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, cancel_backorder=False):
        failed = (self.picking_id.sudo().quality_check_ids | self.production_id.sudo().workorder_ids.quality_check_ids)._fail_unsettled()
        if failed:   # jalur yang tidak lewat jendela, mis. kode lain atau agen
            raise UserError(self.env._(
                '%(doc)s berisi barang yang gagal pemeriksaan mutu (%(c)s). Validasi dari formulirnya untuk memasukkan yang gagal ke karantina.',
                doc=', '.join(d.display_name for d in failed._fail_documents()), c=failed._titles()))
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        moves._note_quarantine_exit()
        return moves

    def _quarantine_exits(self):
        """Baris selesai yang mengeluarkan barang penerimaan atau produksi ini dari karantina: (diretur, dibuang, dilepas ke stok)."""
        moves, none = self.sudo(), self.env['stock.move.line'].sudo()
        quarantines = self.env['stock.warehouse']._quality_quarantines()
        if not moves or not quarantines:
            return none, none, none
        pickings, productions = moves.picking_id, moves.production_id
        alerts = (pickings.quality_check_ids | productions.workorder_ids.quality_check_ids).alert_ids
        done = moves.search([('state', '=', 'done'), ('product_id', 'in', moves.product_id.ids),
                             '|', '|', ('origin_returned_move_id', 'in', moves.ids),
                             '&', ('is_scrap', '=', True), '|', ('picking_id', 'in', pickings.ids), ('production_id', 'in', productions.ids),
                             '&', ('origin', 'in', alerts.mapped('name')), ('picking_id', '=', False)])
        lines = done.move_line_ids.filtered(lambda l: l.location_id in quarantines and l.location_dest_id not in quarantines)
        scrapped = lines.filtered(lambda l: l.move_id.is_scrap)
        returned = (lines - scrapped).filtered(lambda l: l.move_id.origin_returned_move_id)
        return returned, scrapped, lines - scrapped - returned

    def _get_available_move_lines_in(self):
        """Retur ke pemasok mengambil yang dikarantina lebih dulu, sisanya baru dari stok. Pemakai lain, mis. pengiriman yang menunggu
        penerimaan ini, tidak boleh mengambil bagian yang dikarantina."""
        lines, quarantines = super()._get_available_move_lines_in(), self.env['stock.warehouse']._quality_quarantines()
        if not quarantines or self.location_id in quarantines:
            return lines
        apart = {key: qty for key, qty in lines.items() if key[0] in quarantines}
        others = {key: qty for key, qty in lines.items() if key not in apart}
        if not self.origin_returned_move_id or self.location_dest_id.usage != 'supplier':
            return others
        _returned, scrapped, released = self.origin_returned_move_id._quarantine_exits()
        for line in scrapped | released:
            key = next((k for k in apart if k[:2] == (line.location_id, line.lot_id)), None)
            if key:
                apart[key] -= line.quantity_product_uom
                if line in released:   # yang sudah dilepas Manajer Mutu kini ada di stok
                    place = (line.location_dest_id, *key[1:])
                    others[place] = others.get(place, 0.0) + line.quantity_product_uom
        return {**apart, **others}

    def _quarantined_for_scrap(self):
        """{(lokasi, lot): jumlah} barang yang masih dikarantina dari penerimaan atau produksi tempat pembuangan ini dibuat."""
        self.ensure_one()
        document = self.sudo().picking_id or self.sudo().production_id
        if not document or self.location_id != document.location_dest_id:   # lokasi asal yang dipilih sendiri tidak diubah
            return {}
        quarantines, moves = self.env['stock.warehouse']._quality_quarantines(), self.sudo().picking_id.move_ids | self.sudo().production_id.move_finished_ids
        moves, stored = moves.filtered(lambda m: m.state == 'done' and m.product_id == self.product_id), {}
        for line in moves.move_line_ids.filtered(lambda l: l.location_dest_id in quarantines):
            key = (line.location_dest_id, line.lot_id)
            stored[key] = stored.get(key, 0.0) + line.quantity_product_uom
        for line in self.env['stock.move.line'].union(*moves._quarantine_exits()):
            key = (line.location_id, line.lot_id)
            if key in stored:
                stored[key] -= line.quantity_product_uom
        for (location, lot), qty in stored.items():
            stored[location, lot] = max(0.0, min(qty, self.env['stock.quant'].sudo()._get_available_quantity(
                self.product_id, location, lot_id=lot or None, strict=bool(lot))))
        return {key: qty for key, qty in stored.items() if qty and (not self.lot_ids or key[1] in self.lot_ids)}

    def check_available_qty(self):
        apart = sum(self._quarantined_for_scrap().values()) if self.product_id.is_storable else 0
        if not apart:
            return super().check_available_qty()
        product, lots = self.product_id.with_context(location=self.location_id.id, strict=True), self.lot_ids
        stock = sum(product.with_context(lot_id=lot.id).qty_available for lot in lots) if lots else product.qty_available
        return self.product_id.uom_id.compare(max(stock, 0) + apart, self.uom_id._compute_quantity(self.quantity, self.product_id.uom_id)) >= 0

    def _action_scrap(self):
        """Pembuangan dari penerimaan atau produksi mengambil yang dikarantina lebih dulu."""
        for move in self:
            for (location, lot), left in move._quarantined_for_scrap().items():
                for line in move.move_line_ids.filtered(lambda l: l.location_id == move.location_id and l.lot_id == lot):
                    left -= line._take_from(location, left)
        return super()._action_scrap()

    def _note_quarantine_exit(self):
        quarantines = self.env['stock.warehouse']._quality_quarantines()
        for move in self.filtered(lambda m: m.state == 'done' and (m.is_scrap or m.origin_returned_move_id)):
            lines = move.sudo().move_line_ids.filtered(lambda l: l.location_id in quarantines and l.location_dest_id not in quarantines)
            if not lines:
                continue
            item = f'{sum(lines.mapped("quantity_product_uom")):g} {move.product_id.uom_id.name} {move.product_id.display_name}'
            source = (move if move.is_scrap else move.origin_returned_move_id).sudo()
            checks = (source.picking_id.quality_check_ids | source.production_id.workorder_ids.quality_check_ids).filtered(
                lambda c: c.product_id == move.product_id and c.fail_action == 'quarantine')
            if move.is_scrap:
                body = self.env._('%(item)s dibuang dari karantina (%(doc)s).', item=item, doc=move.reference)
            else:
                body = self.env._('%(item)s diretur dari karantina lewat %(doc)s.', item=item, doc=move.picking_id.name)
            for record in [*checks.alert_ids, *(move.picking_id or move.production_id).sudo()]:
                record.message_post(body=body, author_id=self.env.user.partner_id.id)


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _take_from(self, location, qty):
        """Ambil sampai `qty` (satuan produk) dari lokasi lain; sisanya tetap dari lokasi semula. Hasilnya jumlah yang dipindah."""
        self.ensure_one()
        uom, total = self.product_id.uom_id, self.quantity_product_uom
        part = min(qty, total)
        if uom.compare(part, 0) <= 0:
            return 0
        if uom.compare(part, total) < 0:
            self.write({'uom_id': uom.id, 'quantity': total - part})
            self.copy({'location_id': location.id, 'uom_id': uom.id, 'quantity': part, 'picked': self.picked, 'lot_id': self.lot_id.id})
        else:
            self.location_id = location
        return part

    def _action_done(self):
        if self.env.context.get('quality_release') is not RELEASE:
            quarantines = self.env['stock.warehouse']._quality_quarantines()
            leaving = quarantines and self.filtered(
                lambda l: l.location_id in quarantines and l.location_dest_id not in quarantines
                and l.location_dest_id.usage in ('internal', 'transit', 'customer', 'production') and l.quantity > 0)
            if leaving:
                raise guide_error(self.env, self.env._(
                    '%s masih di karantina karena gagal pemeriksaan mutu. Manajer Mutu dapat melepasnya dari Mutu ▸ Kontrol ▸ Peringatan Mutu lewat “Lepas dari Karantina”. '
                    'Retur ke pemasok dan barang rusak tidak ditahan.', ', '.join(leaving.product_id.mapped('display_name'))),
                                  'clickerp_quality.action_quality_alert', self.env._('Buka Peringatan Mutu'))
        return super()._action_done()
