"""Gudang, nomor seri, dan stok. Stok lama tidak dipasang begitu saja: jadi lembar hitung, lalu dipasang Manajer Gudang."""
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import rules
from .item import CHUNK
from .partner import ref
from .quiet import QUIET

KEEPER, STAFF, ADMIN = 'stock.group_stock_manager', 'stock.group_stock_user', 'base.group_system'
INSIDE = [('location_id.usage', 'in', ['internal', 'transit']), ('quantity', '!=', 0)]


class MigrationItem(models.Model):
    _inherit = 'clickerp.migration.item'

    counted = fields.Boolean('Sudah dihitung')
    count_qty = fields.Float('Jumlah Dihitung', digits='Product Unit')
    counted_by = fields.Many2one('res.users', 'Dihitung oleh', ondelete='set null')
    counted_at = fields.Datetime('Dihitung pada')


class PlaceWorker(models.AbstractModel):
    _name = 'clickerp.migration.place'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Gudang dan Lokasi'
    _title, _model, _wanted = 'Gudang dan lokasi', 'stock.location', ('name', 'usage', 'active', 'location_id')

    def _reasons(self):
        return {'unused': self.env._('Kosong, atau bukan tempat barang')}

    def _facts(self, part, source):
        houses = source.rows('stock.warehouse', [('active', '=', True)], ['name', 'code', 'lot_stock_id', 'view_location_id'])
        return {'houses': [[row['id'], row['name'], row['code'], ref(row['lot_stock_id']), ref(row['view_location_id'])] for row in houses],
                'filled': sorted({int(number) for number in source.tally('stock.quant', INSIDE, 'location_id')}), 'house': (part.facts or {}).get('house') or {}}

    def _judge(self, part):
        Item, facts = self.env['clickerp.migration.item'], part.facts
        needed = set(facts['filled']) | {house[3] for house in facts['houses']}
        fresh = Item._find(part.migration_id, 'place', ('status', 'in', ('new', 'skipped')))
        wanted = fresh.filtered(lambda item: item.source_id in needed)
        wanted.write({'status': 'ready', 'reason': False})
        (fresh - wanted).write({'status': 'skipped', 'reason': 'unused'})
        self._houses(part)

    def _houses(self, part):
        """Gudang pertama memakai gudang bawaan yang belum berisi; sisanya dibuat."""
        House, company, made = self.env['stock.warehouse'], part.migration_id.company_id, dict(part.facts['house'])
        for number, name, code, _stock, _view in part.facts['houses']:
            if House.browse(made.get(str(number), 0)).exists():
                continue
            mine = House.search([('company_id', '=', company.id)], order='id')
            found = mine.filtered(lambda house: house.code == code[:5] or house.name.lower() == name.lower())[:1] or (mine - House.browse(made.values()))[:1].filtered(lambda house: not made and not self._busy(house))
            if found and found.code != code[:5] and found.name.lower() != name.lower():      # gudang bawaan yang belum diberi nama
                found.write({'name': name, 'code': code[:5]})
            made[str(number)] = (found or House.create({'name': name, 'code': code[:5], 'company_id': company.id})).id
        part.facts = {**part.facts, 'house': made}

    def _busy(self, house):
        return bool(self.env['stock.move'].search_count([('company_id', '=', house.company_id.id), '|', ('location_id', 'child_of', house.view_location_id.id), ('location_dest_id', 'child_of', house.view_location_id.id)], limit=1))

    def _load(self, part, items):
        Place, House, facts = self.env['stock.location'], self.env['stock.warehouse'], part.facts
        stock = {house[3]: House.browse(facts['house'][str(house[0])]).lot_stock_id for house in facts['houses']}
        above = {house[4]: House.browse(facts['house'][str(house[0])]).view_location_id for house in facts['houses']}
        for item in items.sorted(lambda item: item.source_id not in stock):
            old, parent = item.payload, ref(item.payload.get('location_id'))
            place = Place.browse(item.res_id).exists() or stock.get(item.source_id)
            if not place:
                inside = stock.get(parent) or above.get(parent) or Place.browse(self.env['clickerp.migration.item']._map(part.migration_id, 'place', [parent]).get(parent, 0)) or next(iter(above.values()), Place)
                place = Place.search([('name', '=ilike', old['name']), ('location_id', '=', inside.id)], limit=1) or Place.create({'name': old['name'], 'usage': old.get('usage') or 'internal', 'location_id': inside.id, 'company_id': part.migration_id.company_id.id})
            item.write({'status': 'loaded', 'reason': False, 'res_id': place.id})


class LotWorker(models.AbstractModel):
    _name = 'clickerp.migration.lot'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Nomor Seri'
    _title, _model, _wanted, _after = 'Nomor seri', 'stock.production.lot', ('name', 'product_id', 'ref', 'note', 'create_date'), {'parent_ref': 'product'}

    def _reasons(self):
        return {'nothing': self.env._('Produknya tidak ada')}

    def _shape(self, part, rows):
        return [(number, {**payload, 'note': rules.html_or_empty(payload.get('note'))}, {'parent_ref': ref(payload.get('product_id'))}) for number, payload, _extra in super()._shape(part, rows)]

    def _load(self, part, items):
        Item, Lot, migration = self.env['clickerp.migration.item'], self.env['stock.lot'], part.migration_id
        products, rows, kept = Item._map(migration, 'product', items.mapped('parent_ref')), [], Item
        have = {(lot.product_id.id, lot.name): lot for lot in Lot.search([('product_id', 'in', list(products.values())), ('name', 'in', [item.payload['name'] for item in items])])}
        for item in items:
            old, product = item.payload, products.get(item.parent_ref)
            values = {'name': old['name'], 'ref': old.get('ref') or False, 'note': old.get('note') or False}
            if not product:
                item.write({'status': 'skipped', 'reason': 'nothing'})
            elif lot := Lot.browse(item.res_id).exists():
                item._settle(lot, values)
            elif lot := have.get((product, old['name'])):        # produknya digabung, dan nomornya sama: satu alat
                other = Item._find(migration, 'lot', ('res_id', '=', lot.id))[:1]
                item.write({'status': 'merged' if other else 'loaded', 'merged_ref': other.source_id, 'res_id': lot.id})
            else:
                rows.append({**values, 'product_id': product, 'company_id': migration.company_id.id})
                kept |= item
        lots = Lot.create(rows)
        for item, lot in zip(kept, lots):
            item._remember(lot, ['name', 'ref', 'note'])
        self.env.flush_all()
        dates = [(item.payload['create_date'], item.res_id) for item in kept if item.payload.get('create_date')]
        if dates:
            self.env.cr.execute_values('UPDATE stock_lot l SET create_date = v.at::timestamp FROM (VALUES %s) AS v(at, id) WHERE l.id = v.id', dates)
            lots.invalidate_recordset(['create_date'])


class StockWorker(models.AbstractModel):
    """Stok dibaca utuh setiap kali, sampai dipasang. Yang berubah setelah dihitung harus dihitung lagi."""
    _name = 'clickerp.migration.stock'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Stok'
    _title, _model, _wanted = 'Stok di gudang', 'stock.quant', ('product_id', 'location_id', 'lot_id', 'quantity', 'in_date')

    def _reasons(self):
        return {'absent': self.env._('Tidak ada saat dihitung')}

    def _scope(self, source):
        return INSIDE

    def _pull(self, part, source):
        posted = (part.facts or {}).get('posted')
        return [] if posted else source.rows(self._model, [('id', '>', part.cursor), *INSIDE], list(self._wanted), limit=500, order='id')

    def _total(self, part, source):
        return part.total if (part.facts or {}).get('posted') else super()._total(part, source)

    def _missing(self, part, source):
        if (part.facts or {}).get('posted'):
            return
        super()._missing(part, source)
        self.env['clickerp.migration.item']._find(part.migration_id, 'stock', ('gone', '=', True)).unlink()

    def _shape(self, part, rows):
        again = {'counted': False, 'count_qty': 0, 'counted_by': False, 'counted_at': False}
        return [(number, payload, {'parent_ref': ref(payload.get('product_id')), **again}) for number, payload, _extra in super()._shape(part, rows)]

    def _next(self, part, limit=CHUNK):
        return self.env['clickerp.migration.item']      # dipasang lewat Lembar Hitung


class MigrationCount(models.AbstractModel):
    """Lembar Hitung: satu baris per barang di tempatnya. Diisi petugas gudang, dipasang Manajer Gudang."""
    _name = 'clickerp.migration.count'
    _description = 'Lembar Hitung Stok'

    @api.model
    def _part(self):
        user = self.env.user
        if not (user.has_group(STAFF) or user.has_group(ADMIN)):
            raise AccessError(self.env._('Lembar Hitung untuk petugas gudang.'))
        return self.env['clickerp.migration.part'].sudo().search([('kind', '=', 'stock'), ('migration_id.state', '=', 'running'), ('migration_id.company_id', '=', self.env.company.id)], limit=1)

    @api.model
    def _available(self):
        """Ada yang masih harus dihitung atau dipasang."""
        user = self.env.user
        if not (user.has_group(STAFF) or user.has_group(ADMIN)):
            return False
        part = self._part()
        return bool(part and not (part.facts or {}).get('posted') and self.env['clickerp.migration.item'].sudo().search_count([('migration_id', '=', part.migration_id.id), ('kind', '=', 'stock')], limit=1))

    def _items(self, part):
        return self.env['clickerp.migration.item'].sudo()._find(part.migration_id, 'stock') if part else self.env['clickerp.migration.item'].sudo()

    def _refs(self, part, items):
        Item, migration = self.env['clickerp.migration.item'].sudo(), part.migration_id
        return {kind: Item._map(migration, kind, {ref(item.payload.get(name)) for item in items}) for kind, name in (('product', 'product_id'), ('place', 'location_id'), ('lot', 'lot_id'))}

    def _rows(self, part, items):
        refs, Product, Place = self._refs(part, items), self.env['product.product'].sudo().with_context(active_test=False), self.env['stock.location'].sudo()
        rows = []
        for item in items:
            old, product, place = item.payload, Product.browse(refs['product'].get(item.parent_ref, 0)), Place.browse(refs['place'].get(ref(item.payload.get('location_id')), 0))
            rows.append({'id': item.id, 'product': product.name or (old.get('product_id') or [0, '?'])[1], 'brand': product.pi_brand or '', 'code': product.default_code or '', 'serial': (old.get('lot_id') or [0, ''])[1],
                         'numbered': product.tracking == 'serial', 'place': place.display_name or (old.get('location_id') or [0, '?'])[1], 'expected': old.get('quantity') or 0, 'counted': item.counted, 'qty': item.count_qty,
                         'who': item.counted_by.name or '', 'ready': bool(product and place and (not old.get('lot_id') or ref(old['lot_id']) in refs['lot']))})
        return sorted(rows, key=lambda row: (row['place'], row['product'].lower(), row['serial']))

    @api.model
    def sheet(self):
        part = self._part()
        rows = self._rows(part, self._items(part)) if part else []
        posted = (part.facts or {}).get('posted') or {} if part else {}
        keeper, free = self.env.user.has_group(KEEPER), []
        if part and keeper and self.env['product.product'].has_field_access(self.env['product.product']._fields['standard_price'], 'read'):      # nilainya nol bila harga pokoknya kosong
            products = self.env['product.product'].browse(set(self._refs(part, self._items(part))['product'].values())).sudo().with_company(part.migration_id.company_id)
            free = products.filtered(lambda product: not product.standard_price).ids
        return {'rows': rows, 'free': free, 'busy': bool(part and part.phase in ('fetch', 'judge')), 'posted': posted, 'can_post': keeper}

    @api.model
    def count(self, item_id, qty):
        """`qty` kosong: hitungannya dibatalkan."""
        part = self._part()
        item = self._items(part).filtered(lambda row: row.id == item_id)
        if not item or (part.facts or {}).get('posted'):
            raise UserError(self.env._('Baris ini tidak ada lagi di Lembar Hitung. Muat ulang halamannya.'))
        if qty is None:
            item.write({'counted': False, 'count_qty': 0, 'counted_by': False, 'counted_at': False})
        else:
            if not isinstance(qty, (int, float)) or isinstance(qty, bool) or qty < 0:
                raise UserError(self.env._('Jumlahnya tidak boleh minus.'))
            if qty > 1 and item.payload.get('lot_id') and self._rows(part, item)[0]['numbered']:
                raise UserError(self.env._('Satu nomor seri hanya untuk satu barang.'))
            item.write({'counted': True, 'count_qty': qty, 'counted_by': self.env.uid, 'counted_at': fields.Datetime.now()})
        return self._rows(part, item)[0]

    @api.model
    def post(self):
        """Memasang semua hitungan sebagai stok awal, lewat hitungan stok bawaan."""
        part = self._part()
        if not self.env.user.has_group(KEEPER):
            raise AccessError(self.env._('Stok awal dipasang Manajer Gudang.'))
        items = self._items(part)
        if not items or (part.facts or {}).get('posted'):
            raise UserError(self.env._('Tidak ada hitungan yang bisa dipasang.'))
        if left := len(items.filtered(lambda item: not item.counted)):
            raise UserError(self.env._('Masih ada %s baris yang belum dihitung.', left))
        if held := [row['product'] for row in self._rows(part, items) if not row['ready'] and next(item for item in items if item.id == row['id']).count_qty]:
            raise UserError(self.env._('Belum bisa dipasang, karena produk atau nomor serinya belum masuk: %s. Lihat Meja Konfirmasi.', ', '.join(held[:5])))
        refs, rows, dates = self._refs(part, items), defaultdict(float), {}
        for item in items.filtered('count_qty'):
            key = refs['product'][item.parent_ref], refs['place'][ref(item.payload['location_id'])], refs['lot'].get(ref(item.payload.get('lot_id')), False)
            rows[key] += item.count_qty
            dates[key] = min(filter(None, [dates.get(key), item.payload.get('in_date')]), default=False)
        Quant = self.env['stock.quant'].sudo().with_context(**QUIET, inventory_mode=True, inventory_name=self.env._('Stok awal dari sistem lama'))
        quants = Quant.create([{'product_id': product, 'location_id': place, 'lot_id': lot, 'inventory_quantity': qty} for (product, place, lot), qty in rows.items()])
        quants._apply_inventory()
        self.env.flush_all()
        self.env.cr.execute_values('UPDATE stock_quant q SET in_date = v.at::timestamp FROM (VALUES %s) AS v(at, product, place, lot) WHERE q.product_id = v.product AND q.location_id = v.place AND COALESCE(q.lot_id, 0) = v.lot',
                                   [(at, product, place, lot or 0) for (product, place, lot), at in dates.items() if at] or [('2000-01-01', 0, 0, 0)])
        self.env['stock.quant'].invalidate_model(['in_date'])
        items.filtered('count_qty').write({'status': 'loaded'})
        items.filtered(lambda item: not item.count_qty).write({'status': 'skipped', 'reason': 'absent'})
        part.facts = {**(part.facts or {}), 'posted': {'by': self.env.user.name, 'at': fields.Datetime.to_string(fields.Datetime.now()), 'rows': len(rows), 'units': sum(rows.values())}}
        return self.sheet()


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        blocked = super()._load_menus_blacklist()
        menu = self.env.ref('clickerp_migration.menu_count', raise_if_not_found=False)
        return [*blocked, menu.id] if menu and not self.env['clickerp.migration.count']._available() else blocked
