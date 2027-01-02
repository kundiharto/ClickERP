"""Kiriman, penerimaan, dan retur yang sudah selesai. Lewat lokasi riwayat, jadi stok dan nilainya tidak berubah."""
from odoo import models

from .item import CHUNK
from .partner import ref

OUTSIDE = {'customer': 'stock.stock_location_customers', 'supplier': 'stock.stock_location_suppliers'}


class PickingWorker(models.AbstractModel):
    _name = 'clickerp.migration.picking'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Kiriman'
    _title, _model, _waits = 'Kiriman dan penerimaan', 'stock.picking', 'orders'
    _heads = ('name', 'state', 'picking_type_id', 'partner_id', 'date_done', 'scheduled_date', 'origin', 'note', 'carrier_id', 'create_date')

    def _reasons(self):
        return {'inside': self.env._('Perpindahan di dalam gudang'), 'cancelled': self.env._('Dibatalkan di sana'), 'undone': self.env._('Belum selesai di sana; sisanya ditanyakan per pesanan'), 'empty': self.env._('Tidak ada barangnya')}

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=400, order='id')
        if not rows:
            return rows
        kinds = {row['id']: (row['code'], ref(row['warehouse_id'])) for row in source.rows('stock.picking.type', [('active', 'in', [True, False])], ['code', 'warehouse_id'])}
        usage = {row['id']: row['usage'] for row in source.rows('stock.location', [], ['usage'])}
        for row in rows:
            row['code'], row['house'] = kinds.get(ref(row.pop('picking_type_id')), ('internal', 0))
        wanted = [row for row in rows if row['state'] == 'done' and row['code'] in ('incoming', 'outgoing')]
        for row in rows:
            row['lines'] = []
        self._with_lines(source, wanted, 'stock.move', 'picking_id', ('state', 'product_id', 'product_uom', 'product_uom_qty', 'location_id', 'location_dest_id', 'sale_line_id', 'purchase_line_id', 'origin_returned_move_id', 'to_refund', 'date'))
        moves = {line['id']: line for row in wanted for line in row['lines']}
        for line in moves.values():
            line['from'], line['to'], line['units'] = usage.get(ref(line.pop('location_id')), 'internal'), usage.get(ref(line.pop('location_dest_id')), 'internal'), []
        for unit in source.rows('stock.move.line', [('move_id', 'in', list(moves)), ('state', '=', 'done')], ['move_id', 'lot_id', 'qty_done'], order='id') if moves else []:
            if unit['qty_done']:
                moves[ref(unit['move_id'])]['units'].append([ref(unit['lot_id']), unit['qty_done']])
        for row in wanted:
            row['lines'] = [line for line in row['lines'] if line['state'] == 'done' and {line['from'], line['to']} & set(OUTSIDE) and (sum(unit[1] for unit in line['units']) or line['product_uom_qty']) > 0]
        return rows

    def _shape(self, part, rows):
        return [(number, payload, {'keys': self._keys(payload)}) for number, payload, _extra in super()._shape(part, rows)]

    def _judge(self, part):
        reasons = {}
        for item in self.env['clickerp.migration.item']._find(part.migration_id, 'picking', ('status', '=', 'new')):
            old = item.payload
            why = 'cancelled' if old['state'] == 'cancel' else 'inside' if old['code'] not in ('incoming', 'outgoing') else 'undone' if old['state'] != 'done' else 'empty' if not old['lines'] else ''
            reasons.setdefault(why, self.env['clickerp.migration.item'])
            reasons[why] |= item
        for why, items in reasons.items():
            items.write({'status': 'skipped', 'reason': why} if why else {'status': 'ready', 'reason': False})

    def _history(self, company):
        """Tempat barang lama berasal dan berakhir. Jenisnya produksi, supaya penerimaan berikutnya menghitung sisanya dengan benar."""
        Place = self.env['stock.location']
        return Place.search([('old_system', '=', True), ('company_id', '=', company.id)], limit=1) or Place.create({'name': self.env._('Riwayat sistem lama'), 'usage': 'production', 'company_id': company.id, 'old_system': True})

    def _lines_here(self, company, model, numbers):
        return {line.old_ref: line for line in self.env[model].search([('old_ref', 'in', list(numbers - {0})), ('company_id', '=', company.id)])}

    def _load(self, part, items):
        migration, company = part.migration_id, part.migration_id.company_id
        Item, Picking, Move, Unit, House = self.env['clickerp.migration.item'], self.env['stock.picking'], self.env['stock.move'], self.env['stock.move.line'], self.env['stock.warehouse']
        done = items.filtered('res_id')
        done.status = 'loaded'      # yang selesai tidak berubah lagi
        items -= done
        houses = {int(old): new for old, new in (migration.part_ids.filtered(lambda row: row.kind == 'place').facts or {}).get('house', {}).items()}
        default = House.browse(next(iter(houses.values()), 0)).exists() or House.search([('company_id', '=', company.id)], limit=1)
        maps = self._maps(migration, items, partner=(('partner_id',), ()), product=((), ('product_id',)))
        lots = Item._map(migration, 'lot', {unit[0] for item in items for line in item.payload['lines'] for unit in line['units']})
        sold = self._lines_here(company, 'sale.order.line', {ref(line.get('sale_line_id')) for item in items for line in item.payload['lines']})
        bought = self._lines_here(company, 'purchase.order.line', {ref(line.get('purchase_line_id')) for item in items for line in item.payload['lines']})
        units = self._unit_map(migration, [line for item in items for line in item.payload['lines']], 'product_uom')
        place = {**{usage: self.env.ref(name).id for usage, name in OUTSIDE.items()}}
        history = self._history(company).id
        rows = []
        for item in items:
            old, house = item.payload, House.browse(houses.get(item.payload['house'], default.id))
            kind = house.out_type_id if old['code'] == 'outgoing' else house.in_type_id
            first = old['lines'][0]
            note = ' '.join(filter(None, [old.get('note') or '', self.env._('Kurir: %s', old['carrier_id'][1]) if old.get('carrier_id') else '']))
            rows.append({'name': old['name'], 'partner_id': maps['partner'].get(ref(old.get('partner_id'))) or False, 'picking_type_id': kind.id, 'location_id': place.get(first['from'], history), 'location_dest_id': place.get(first['to'], history),
                         'origin': old.get('origin') or False, 'note': note or False, 'company_id': company.id, 'old_system': True, 'user_id': False})
        pickings = Picking.create(rows)
        moves, lines = [], []
        back = {move.old_ref: move.id for move in Move.search([('company_id', '=', company.id), ('old_ref', 'in', [ref(line.get('origin_returned_move_id')) for item in items for line in item.payload['lines'] if line.get('origin_returned_move_id')])])}
        for item, picking in zip(items, pickings):
            for line in item.payload['lines']:
                product = self.env['product.product'].browse(maps['product'].get(ref(line['product_id']), 0))
                if product.type != 'consu':
                    continue
                sale, buy = sold.get(ref(line.get('sale_line_id'))), bought.get(ref(line.get('purchase_line_id')))
                house = picking.picking_type_id.warehouse_id
                rule = house.delivery_route_id.rule_ids.filtered(lambda row: row.location_dest_id.usage == 'customer')[:1] if sale else False
                moves.append({'old_ref': line['id'], 'picking_id': picking.id, 'product_id': product.id, 'product_uom_qty': sum(unit[1] for unit in line['units']) or line['product_uom_qty'], 'uom_id': units.get(ref(line.get('product_uom'))) or product.uom_id.id,
                              'location_id': place.get(line['from'], history), 'location_dest_id': place.get(line['to'], history), 'sale_line_id': sale.id if sale else False, 'purchase_line_id': buy.id if buy else False,
                              'origin_returned_move_id': back.get(ref(line.get('origin_returned_move_id')), False), 'to_refund': bool(line.get('to_refund')), 'date': line.get('date') or item.payload['date_done'], 'state': 'done', 'picked': True,
                              'company_id': company.id, 'picking_type_id': picking.picking_type_id.id, 'warehouse_id': house.id if sale else False, 'rule_id': rule.id if rule else False})
                lines.append(line['units'] or [[0, line['product_uom_qty']]])
        made = Move.create(moves)
        Unit.create([{'move_id': move.id, 'picking_id': move.picking_id.id, 'product_id': move.product_id.id, 'uom_id': move.uom_id.id, 'quantity': quantity, 'lot_id': lots.get(number, False), 'picked': True, 'location_id': move.location_id.id,
                      'location_dest_id': move.location_dest_id.id, 'date': move.date} for move, parts in zip(made, lines) for number, quantity in parts])
        self.env.flush_all()
        ends = [(item.payload['date_done'] or item.payload['scheduled_date'], picking.id) for item, picking in zip(items, pickings)]
        self._dated('stock_picking', ends, 'date_done')
        self._dated('stock_picking', ends, 'scheduled_date')
        self._dated('stock_picking', [(item.payload.get('create_date'), picking.id) for item, picking in zip(items, pickings)])
        dates = {row['old_ref']: str(row['date']) for row in moves}
        self._dated('stock_move', [(dates[move.old_ref], move.id) for move in made], 'date')
        self._dated('stock_move_line', [(dates[move.old_ref], unit.id) for move in made for unit in move.move_line_ids], 'date')
        self.env.invalidate_all()
        for item, picking in zip(items, pickings):
            item.write({'status': 'loaded', 'res_id': picking.id} if picking.move_ids else {'status': 'skipped', 'reason': 'empty'})
        pickings.filtered(lambda picking: not picking.move_ids).unlink()

    def _extra(self, part, source):
        """Nomor kiriman berikutnya menyambung yang lama: dua kiriman tidak boleh bernomor sama."""
        names = [item.payload['name'] for item in self.env['clickerp.migration.item']._find(part.migration_id, 'picking')]
        for kind in self.env['stock.picking.type'].with_context(active_test=False).search([('company_id', '=', part.migration_id.company_id.id)]):
            self._bump(kind.sequence_id, names)
        return 0


class WarrantyWorker(models.AbstractModel):
    """Kartu alat pelanggan terbentuk dari kirimannya. Di sini tanggal garansinya disamakan dengan catatan lama."""
    _name = 'clickerp.migration.warranty'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Garansi'
    _title, _model, _waits = 'Garansi', 'product.warranty', True
    _wanted = ('partner_id', 'product_id', 'product_serial_id', 'serial_no', 'warranty_create_date', 'warranty_end_date', 'renew_no', 'state')

    def _reasons(self):
        return {'nothing': self.env._('Produk atau pelanggannya tidak ada'), 'undated': self.env._('Tanpa tanggal')}

    def _shape(self, part, rows):
        return [(number, payload, {'keys': self._keys({**payload, 'lines': [{'product_id': payload.get('product_id')}]})}) for number, payload, _extra in super()._shape(part, rows)]

    def _load(self, part, items):
        Item, Card, migration, company = self.env['clickerp.migration.item'], self.env['clickerp.customer.unit'].with_company(part.migration_id.company_id).with_context(serial_whole=True), part.migration_id, part.migration_id.company_id
        maps = self._maps(migration, items, partner=(('partner_id',), ()), product=(('product_id',), ()), lot=(('product_serial_id',), ()))
        for item in items:
            old, partner, product, lot = item.payload, maps['partner'].get(ref(item.payload.get('partner_id'))), maps['product'].get(ref(item.payload.get('product_id'))), maps['lot'].get(ref(item.payload.get('product_serial_id')))
            start, end = old.get('warranty_create_date'), old.get('warranty_end_date')
            if not partner or not product:
                item.write({'status': 'skipped', 'reason': 'nothing'})
                continue
            if not start or not end:
                item.write({'status': 'skipped', 'reason': 'undated'})
                continue
            first, last = (tuple(map(int, value.split('-'))) for value in (start, end))
            months = max((last[0] - first[0]) * 12 + last[1] - first[1] + (1 if last[2] - first[2] > 15 else -1 if last[2] - first[2] < -15 else 0), 0)
            values = {'warranty_start': start, 'warranty_months': months, 'warranty_source': self.env._('Kartu garansi sistem lama, sampai %s', end)}
            card = Card.browse(item.res_id).exists() or (Card.search([('lot_id', '=', lot), ('company_id', '=', company.id)], limit=1) if lot else Card)
            serial = (old.get('product_serial_id') or [0, ''])[1] or old.get('serial_no') or False
            if not card and serial:
                card = Card.search([('product_id', '=', product), ('serial', '=ilike', serial), ('company_id', '=', company.id)], limit=1)
            if card:
                card.write(values)
            else:
                card = Card.create({**values, 'partner_id': self.env['res.partner'].browse(partner).commercial_partner_id.id, 'product_id': product, 'serial': serial, 'lot_id': lot or False, 'delivered_on': start, 'company_id': company.id})
            item.write({'status': 'loaded', 'res_id': card.id})

    def _judge(self, part):
        super()._judge(part)
        self.env['clickerp.customer.unit']._sync_deliveries(part.migration_id.company_id)


class InvoiceWorker(models.AbstractModel):
    """Faktur lama menjadi riwayat: terbaca, terhubung, dan terhitung di pesanannya, tetapi tidak membuat jurnal, piutang, atau utang."""
    _name = 'clickerp.migration.invoice'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Faktur'
    _title, _model, _waits = 'Faktur, tagihan, dan retur', 'account.move', 'orders'
    _heads = ('name', 'move_type', 'state', 'payment_state', 'partner_id', 'currency_id', 'invoice_date', 'date', 'invoice_date_due', 'ref', 'payment_reference', 'invoice_origin', 'invoice_user_id', 'narration', 'amount_total', 'amount_untaxed', 'amount_residual',
              'reversed_entry_id', 'create_date')

    def _reasons(self):
        return {'cancelled': self.env._('Dibatalkan di sana'), 'draft': self.env._('Masih draf di sana'), 'nobody': self.env._('Tanpa pelanggan atau pemasok')}

    def _scope(self, source):
        return [('move_type', 'in', ['out_invoice', 'out_refund', 'in_invoice', 'in_refund'])]

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=300, order='id')
        lines = {}
        if rows:
            for line in source.rows('account.move.line', [('move_id', 'in', [row['id'] for row in rows]), ('exclude_from_invoice_tab', '=', False)],
                                    ['move_id', 'sequence', 'display_type', 'product_id', 'name', 'quantity', 'product_uom_id', 'price_unit', 'discount', 'tax_ids', 'sale_line_ids', 'purchase_line_id'], order='id'):
                lines.setdefault(ref(line.pop('move_id')), []).append(line)
        for row in rows:
            row['lines'] = lines.get(row['id'], [])
        return rows

    def _shape(self, part, rows):
        return [(number, payload, {'keys': self._keys(payload)}) for number, payload, _extra in super()._shape(part, rows)]

    def _facts(self, part, source):
        return {'tax': self._taxes(source)}

    def _judge(self, part):
        for item in self.env['clickerp.migration.item']._find(part.migration_id, 'invoice', ('status', '=', 'new')):
            why = {'cancel': 'cancelled', 'draft': 'draft'}.get(item.payload['state']) or ('' if item.payload.get('partner_id') else 'nobody')
            if why and item.res_id:      # dibatalkan di sana setelah terlanjur masuk
                self.env['account.move'].browse(item.res_id).exists().unlink()
                item.res_id = 0
            item.write({'status': 'skipped', 'reason': why} if why else {'status': 'ready', 'reason': False})

    def _next(self, part, limit=CHUNK):
        """Faktur aslinya lebih dulu, supaya nota kreditnya bisa menunjuk ke sana."""
        return super()._next(part, limit=limit).sorted(lambda item: bool(item.payload.get('reversed_entry_id')))

    def _load(self, part, items):
        migration, company = part.migration_id, part.migration_id.company_id
        Move, Journal = self.env['account.move'].with_company(company), self.env['account.journal']
        maps = self._maps(migration, items, partner=(('partner_id',), ()), user=(('invoice_user_id',), ()), product=((), ('product_id',)))
        before = self.env['clickerp.migration.item']._map(migration, 'invoice', {ref(item.payload.get('reversed_entry_id')) for item in items})
        sold = self.env['clickerp.migration.picking']._lines_here(company, 'sale.order.line', {number for item in items for line in item.payload['lines'] for number in line.get('sale_line_ids') or []})
        bought = self.env['clickerp.migration.picking']._lines_here(company, 'purchase.order.line', {ref(line.get('purchase_line_id')) for item in items for line in item.payload['lines']})
        units = self._unit_map(migration, [line for item in items for line in item.payload['lines']], 'product_uom_id')
        journals = {kind: Journal.search([('type', '=', kind), ('company_id', '=', company.id)], limit=1).id for kind in ('sale', 'purchase')}
        currencies = {row.name: row.id for row in self.env['res.currency'].with_context(active_test=False).search([])}
        rows, kept = [], self.env['clickerp.migration.item']
        for item in items:
            old = item.payload
            paid = {'old_paid': {'paid': 'paid', 'in_payment': 'paid', 'reversed': 'paid', 'partial': 'partial'}.get(old['payment_state'], 'open'), 'old_residual': old.get('amount_residual') or 0.0}
            if move := Move.browse(item.res_id).exists():
                move.write(paid)        # yang sudah terbit hanya berubah keadaan bayarnya
                item.status = 'loaded'
                continue
            side = 'sale' if old['move_type'].startswith('out') else 'purchase'
            lines = []
            for line in old['lines']:
                values = {'name': line.get('name') or '-', 'sequence': line.get('sequence') or 10}
                if line.get('display_type'):
                    lines.append((0, 0, {**values, 'display_type': line['display_type']}))
                    continue
                product = self.env['product.product'].browse(maps['product'].get(ref(line.get('product_id')), 0))
                values.update(quantity=line['quantity'], price_unit=line['price_unit'], discount=line.get('discount') or 0.0, tax_ids=[(6, 0, self._tax(part, line.get('tax_ids'), side))])
                if product:
                    values.update(product_id=product.id, product_uom_id=units.get(ref(line.get('product_uom_id'))) or product.uom_id.id)
                if links := [sold[number].id for number in line.get('sale_line_ids') or [] if number in sold]:
                    values['sale_line_ids'] = [(6, 0, links)]
                if buy := bought.get(ref(line.get('purchase_line_id'))):
                    values['purchase_line_id'] = buy.id
                lines.append((0, 0, values))
            day = str(old.get('invoice_date') or old.get('date') or old['create_date'])[:10]
            rows.append({**paid, 'move_type': old['move_type'], 'name': old['name'], 'partner_id': maps['partner'].get(ref(old['partner_id'])), 'currency_id': currencies.get((old.get('currency_id') or [0, ''])[1]) or company.currency_id.id, 'journal_id': journals[side],
                         'invoice_date': day, 'date': str(old.get('date') or day)[:10], 'invoice_date_due': old.get('invoice_date_due') or day, 'ref': old.get('ref') or False, 'payment_reference': old.get('payment_reference') or False, 'invoice_origin': old.get('invoice_origin') or False,
                         'invoice_user_id': maps['user'].get(ref(old.get('invoice_user_id'))) or False, 'narration': old.get('narration') or False, 'reversed_entry_id': before.get(ref(old.get('reversed_entry_id')), False), 'company_id': company.id, 'old_system': True,
                         'invoice_line_ids': lines})
            kept |= item
        moves = Move.create(rows)
        moves.write({'state': 'cancel', 'payment_state': 'invoicing_legacy'})
        for item, move in zip(kept, moves):
            item.write({'status': 'loaded', 'res_id': move.id})
        later = [item for item in kept if (number := ref(item.payload.get('reversed_entry_id'))) and number not in before]
        now = self.env['clickerp.migration.item']._map(migration, 'invoice', [ref(item.payload['reversed_entry_id']) for item in later])
        for item in later:      # faktur dan nota kreditnya masuk bersamaan
            Move.browse(item.res_id).reversed_entry_id = now.get(ref(item.payload['reversed_entry_id']), False)
        self._dated('account_move', [(item.payload.get('create_date'), item.res_id) for item in kept])
