"""Merek, produk, harga pemasok, dan berkas produk dari sistem lama."""
import base64
import re
from collections import Counter, defaultdict

from odoo import models

from odoo.addons.clickerp_pi_core.models.util import brand_key, internal

from ..lib import rules
from .item import CHUNK
from .partner import ref

PRODUCT = ('name', 'default_code', 'barcode', 'detailed_type', 'type', 'categ_id', 'uom_id', 'list_price', 'minimum_price', 'standard_price', 'brand_id', 'description', 'description_sale', 'description_purchase',
           'sale_line_warn_msg', 'purchase_line_warn_msg', 'tag_ids', 'moq', 'weight', 'volume', 'sale_delay', 'sale_ok', 'purchase_ok', 'active', 'validity_date', 'tracking', 'under_warranty',
           'warranty_period', 'warranty_period_type', 'taxes_id', 'supplier_taxes_id', 'product_tmpl_id', 'product_template_attribute_value_ids', 'create_date', 'create_uid')
UNITS = {'units': 'uom.product_uom_unit', 'hours': 'uom.product_uom_hour', 'days': 'uom.product_uom_day', 'dozens': 'uom.product_uom_dozen'}
MONTHS = {'days': 1 / 30, 'weeks': 7 / 30, 'months': 1, 'years': 12}
LARGE = 20 * 1024 * 1024


class BrandWorker(models.AbstractModel):
    _name = 'clickerp.migration.brand'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Merek'
    _title, _model, _wanted = 'Merek', 'product.brand', ('name',)

    def _reasons(self):
        return {'blank': self.env._('Tanpa nama')}

    def _load(self, part, items):
        """Ejaan yang berbeda untuk merek yang sama disatukan, memakai pengenal di master Merek."""
        Brand, Item = self.env['pi.brand'], self.env['clickerp.migration.item']
        for item in items:
            name = (item.payload.get('name') or '').strip()
            if not brand_key(name):
                item.write({'status': 'skipped', 'reason': 'blank'})
            elif item.res_id:
                brand = Brand.browse(item.res_id).exists()
                twin = Brand._same_terms([name], exclude=brand)
                if brand and not twin and item.status != 'merged' and name != brand.name and (item.written or {}).get('name') == brand.name:
                    internal(brand).name = name
                item._remember(brand, ['name'])
            else:
                brand = Brand._find(name) or internal(Brand).create({'name': name, 'state': 'active'})
                known = Item._find(part.migration_id, 'brand', ('res_id', '=', brand.id))[:1]
                item._remember(brand, ['name'])
                if known:
                    item.write({'status': 'merged', 'merged_ref': known.source_id})


class ProductWorker(models.AbstractModel):
    """Satu baris per varian. Varian di sistem lama menjadi produk sendiri, supaya stok dan riwayatnya tidak tercampur."""
    _name = 'clickerp.migration.product'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Produk'
    _title, _model, _picture, _picture_at = 'Produk', 'product.product', 'image_1920', 'product_tmpl_id.image_1920'

    def _domain(self, part, source):
        since = ['|', ('write_date', '>=', part.synced_at), ('product_tmpl_id.write_date', '>=', part.synced_at)] if part.synced_at else []
        return [('id', '>', part.cursor), *since]

    def _pull(self, part, source):
        return source.rows(self._model, self._domain(part, source), ['write_date', *PRODUCT], limit=500, order='id')

    def _shape(self, part, rows):
        shaped = []
        for row in rows:
            payload = {name: value for name, value in row.items() if name not in ('id', 'write_date')}
            payload['description'] = rules.html_or_empty(payload.get('description'))
            payload.update({name: rules.repaired(payload.get(name)) for name in ('name', 'description', 'description_sale', 'description_purchase') if payload.get(name)})
            shaped.append((row['id'], payload, {'group_ref': ref(row.get('product_tmpl_id')) or row['id']}))
        return shaped

    def _facts(self, part, source):
        done = ('state', 'in', ('sale', 'done'))
        return {
            **self._pictured(source), 'sold': source.tally('sale.order.line', [done], 'product_id'), 'offered': source.tally('sale.order.line', [], 'product_id'),
            'bought': source.tally('purchase.order.line', [('state', 'in', ('purchase', 'done'))], 'product_id'),
            'category': {row['id']: [row['name'], ref(row.get('parent_id'))] for row in source.rows('product.category', [], ['name', 'parent_id'])},
            'unit': {row['id']: row['name'] for row in source.rows('uom.uom', [], ['name'])}, 'tag': {row['id']: row['name'] for row in source.rows('product.tag', [], ['name'])},
            'value': {row['id']: row['name'] for row in source.rows('product.template.attribute.value', [], ['name'])},
        }

    # ------------------------------------------------------------------ memilah
    def _judge(self, part):
        Item, migration = self.env['clickerp.migration.item'], part.migration_id
        fresh = Item._find(migration, 'product', ('status', '=', 'new'))
        fresh.filtered('merged_ref').status = 'merged'
        (fresh - fresh.filtered('merged_ref')).status = 'ready'
        self._categories(part)
        self._ask_same(part)

    def _categories(self, part):
        """Kategori bernama sama dipakai; selebihnya dibuat, dan pelacakan nomor serinya mengikuti kebanyakan isinya."""
        self.env.flush_all()
        self.env.cr.execute("""SELECT (payload->'categ_id'->>0)::int, count(*) FILTER (WHERE payload->>'tracking' IN ('serial', 'lot')), count(*) FROM clickerp_migration_item
                                WHERE migration_id = %s AND kind = 'product' AND jsonb_typeof(payload->'categ_id') = 'array' GROUP BY 1""", [part.migration_id.id])
        tracked = {number: followed * 2 > total for number, followed, total in self.env.cr.fetchall()}
        Category, rows, made = self.env['product.category'], {int(key): value for key, value in part.facts['category'].items()}, {}

        def here(number):
            if number not in rows:
                return Category.browse()
            if number not in made:
                name, parent = rows[number]
                above = here(parent)
                found = Category.search([('name', '=ilike', name), ('parent_id', '=', above.id)], limit=1)
                made[number] = found or Category.create({'name': name, 'parent_id': above.id, 'serial_rule': 'serial' if tracked.get(number) else 'inherit'})
            return made[number]
        part.facts = {**part.facts, 'categ': {number: here(number).id for number in rows if number in tracked}}

    def _ask_same(self, part):
        """Nama dan merek yang sama hanya ditanyakan bila sedikitnya dua di antaranya pernah terjual atau dibeli. Sisanya ada di daftar Duplikat Produk."""
        Item, Question, migration, facts = self.env['clickerp.migration.item'], self.env['clickerp.migration.question'], part.migration_id, part.facts
        count = lambda name, item: facts[name].get(str(item.source_id), 0)
        groups = defaultdict(lambda: Item)
        for item in Item._find(migration, 'product', ('status', 'in', ('ready', 'asking', 'loaded'))):
            if key := re.sub(r'[\W_]+', '', (item.payload.get('name') or '').lower()):
                groups[key, self._final(migration, ref(item.payload.get('brand_id')), 'brand')] |= item
        told = Question._told(migration, 'product')
        for members in groups.values():
            used = members.filtered(lambda item: count('sold', item) or count('bought', item))
            if len(used) < 2:
                continue
            order = members.sorted(lambda item: (-count('sold', item) - count('bought', item), -count('offered', item), item.source_id))
            code = 'product:' + ','.join(map(str, sorted(members.mapped('source_id'))))
            if any(set(members.mapped('source_id')) <= asked for asked in told):
                continue
            if Question.search_count([('migration_id', '=', migration.id), ('code', '=', code)], limit=1) or all(item.status == 'loaded' for item in members):
                continue
            rows = [{'id': item.source_id, 'name': item.payload.get('name') or '', 'code': item.payload.get('default_code') or '', 'price': item.payload.get('list_price') or 0, 'sold': count('sold', item),
                     'bought': count('bought', item), 'offered': count('offered', item), 'off': not item.payload.get('active'), 'same': True} for item in order]
            brand = order[0].payload.get('brand_id')
            Question._raise(migration, code, area='sales', kind='product', rows=rows, same=[brand[1]] if brand else [], weight=sum(row['sold'] + row['bought'] for row in rows), owner=ref(order[0].payload.get('create_uid')))
            members.filtered(lambda item: item.status == 'ready' and not item.res_id).status = 'asking'

    def _asked(self, question):
        return self.env['clickerp.migration.item'].sudo()._find(question.migration_id, 'product', ('source_id', 'in', [row['id'] for row in question.rows]))

    def _answer_same(self, question):
        items, main = self._asked(question), question.rows[0]['id']
        items.filtered(lambda item: item.source_id in question.answer['same'] and not item.res_id).write({'merged_ref': main, 'status': 'merged'})
        items.filtered(lambda item: item.status == 'asking').status = 'ready'

    # ------------------------------------------------------------------ memasukkan
    def _next(self, part, limit=CHUNK):
        """Yang digabung menyusul setelah produk yang dipertahankan masuk."""
        items = super()._next(part, limit=limit)
        return items or self.env['clickerp.migration.item']._find(part.migration_id, 'product', ('status', '=', 'merged'), ('res_id', '=', 0)).filtered(
            lambda item: self._kept(part, item))[:limit]

    def _kept(self, part, item):
        return self.env['clickerp.migration.item']._map(part.migration_id, 'product', [self._final(part.migration_id, item.merged_ref, 'product')]).get(self._final(part.migration_id, item.merged_ref, 'product'))

    def _units(self, part, items):
        found = {}
        for number in {ref(item.payload.get('uom_id')) for item in items} - {0}:
            name = part.facts['unit'].get(str(number)) or ''
            known = self.env.ref(UNITS.get(name.lower(), ''), raise_if_not_found=False) if name.lower() in UNITS else None
            unit = known or self.env['uom.uom'].with_context(lang='en_US').search([('name', '=ilike', name)], limit=1)
            found[number] = unit.id
        return found

    def _tags(self, part, items):
        names = {part.facts['tag'].get(str(number)) for item in items for number in item.payload.get('tag_ids') or []} - {None, ''}
        Tag, found = self.env['product.tag'], {}
        for name in names:
            found[name] = (Tag.search([('name', '=ilike', name)], limit=1) or Tag.create({'name': name})).id
        return found

    def _values(self, part, item, look):
        old, facts = item.payload, part.facts
        kind = old.get('detailed_type') or old.get('type')
        goods = kind in ('product', 'consu')
        variant = [facts['value'].get(str(number)) for number in old.get('product_template_attribute_value_ids') or []]
        category = self.env['product.category'].browse(facts['categ'].get(str(ref(old.get('categ_id')))) or ())
        followed = kind == 'product' and old.get('tracking') in ('serial', 'lot')
        values = {
            'name': ' '.join(filter(None, [(old.get('name') or '').strip() or self.env._('Tanpa nama %s', item.source_id), *(f'({name})' for name in variant if name)])),
            'default_code': old.get('default_code') or False, 'barcode': old.get('barcode') or False, 'type': 'consu' if goods else 'service', 'is_storable': kind == 'product',
            'serial_rule': 'category' if (category.serial_effective == 'serial') == (old.get('tracking') == 'serial' and followed) or not goods else 'serial' if old.get('tracking') == 'serial' else 'none',
            'tracking': old['tracking'] if followed else False, 'list_price': old.get('list_price') or 0.0, 'sale_price_floor': max(old.get('minimum_price') or 0.0, 0.0), 'standard_price': old.get('standard_price') or 0.0,
            'pi_brand_id': look['brand'].get(ref(old.get('brand_id'))) or False, 'description': old.get('description') or False, 'description_sale': old.get('description_sale') or False,
            'description_purchase': old.get('description_purchase') or False, 'sale_line_warn_msg': old.get('sale_line_warn_msg') or False, 'purchase_line_warn_msg': old.get('purchase_line_warn_msg') or False,
            'sale_moq': old['moq'] if (old.get('moq') or 0) > 1 else 0.0, 'weight': old.get('weight') or 0.0, 'volume': old.get('volume') or 0.0, 'sale_delay': int(old.get('sale_delay') or 0),
            # Tanda jual disalin apa adanya: yang harganya lewat masa berlaku diperpanjang orang, tidak dihidupkan diam-diam.
            'sale_ok': bool(old.get('sale_ok')), 'purchase_ok': bool(old.get('purchase_ok')), 'price_valid_until': old.get('validity_date') or False,
            'quote_warranty_months': round((old.get('warranty_period') or 0) * MONTHS.get(old.get('warranty_period_type'), 1)) if old.get('under_warranty') else 0,
        }
        if category:
            values['categ_id'] = category.id
        if unit := look['unit'].get(ref(old.get('uom_id'))):
            values['uom_id'] = unit
        return values

    def _load(self, part, items):
        Item, Product, migration = self.env['clickerp.migration.item'], self.env['product.product'], part.migration_id
        for item in items.filtered(lambda row: row.status == 'merged'):
            item.res_id = self._kept(part, item)
        items = items.filtered(lambda row: row.status == 'ready')
        look = {'brand': Item._map(migration, 'brand', {ref(item.payload.get('brand_id')) for item in items}), 'unit': self._units(part, items)}
        tags = self._tags(part, items)
        fresh = items.filtered(lambda item: not item.res_id)
        for item in items - fresh:
            product = Product.browse(item.res_id)
            item._settle(product, {**self._values(part, item, look), 'active': bool(item.payload.get('active'))})
        if not fresh:
            return
        rows = []
        for item in fresh:
            row = self._values(part, item, look)
            row['product_tag_ids'] = [(6, 0, [tags[name] for number in item.payload.get('tag_ids') or [] if (name := part.facts['tag'].get(str(number))) in tags])]
            row.update({name: [(5,)] for name in ('taxes_id', 'supplier_taxes_id') if item.payload.get(name) == []})      # yang dulu bebas pajak tetap bebas; selebihnya mengikuti pajak bawaan
            rows.append(row)
        products = Product.create(rows)
        for item, product in zip(fresh, products):
            if not item.payload.get('active'):
                product.product_tmpl_id.active = False
            item._remember(product, [*(name for name in self._values(part, item, look)), 'active'])
        self.env.flush_all()
        dates = [(item.payload['create_date'], product.id, product.product_tmpl_id.id) for item, product in zip(fresh, products) if item.payload.get('create_date')]
        if dates:
            self.env.cr.execute_values('UPDATE product_product p SET create_date = v.at::timestamp FROM (VALUES %s) AS v(at, id, tmpl) WHERE p.id = v.id', dates)
            self.env.cr.execute_values('UPDATE product_template p SET create_date = v.at::timestamp FROM (VALUES %s) AS v(at, id, tmpl) WHERE p.id = v.tmpl', dates)
            products.invalidate_recordset(['create_date'])
            products.product_tmpl_id.invalidate_recordset(['create_date'])


def courier_name(old):
    return ' '.join(((old.get('delivery_courier_id') or [0, ''])[1] or '').split())


class SupplierWorker(models.AbstractModel):
    _name = 'clickerp.migration.supplier'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Harga Pemasok'
    _title, _model, _after = 'Harga pemasok', 'product.supplierinfo', {'parent_ref': 'product', 'group_ref': 'partner'}
    _wanted = ('name', 'partner_id', 'product_tmpl_id', 'product_id', 'price', 'currency_id', 'discount', 'discount_type', 'min_qty', 'delay', 'product_code', 'product_name', 'date_start', 'date_end', 'sequence',
               'shipping_cost', 'delivery_courier_id', 'street', 'street2', 'city', 'state_id', 'zip', 'country_id', 'under_warranty', 'warranty_period', 'warranty_period_type',
               'allow_replace', 'warranty_replace_period', 'warranty_replace_period_type', 'warranty_replace_cost', 'warranty_renewal_cost', 'tax_ids')

    def _reasons(self):
        return {'nobody': self.env._('Pemasoknya tidak dibawa'), 'nothing': self.env._('Produknya tidak ada')}

    def _shape(self, part, rows):
        first = self._variants(part.migration_id, [ref(row.get('product_tmpl_id')) for row in rows])
        return [(number, payload, {'parent_ref': ref(payload.get('product_id')) or first.get(ref(payload.get('product_tmpl_id')), 0), 'group_ref': ref(payload.get('name')) or ref(payload.get('partner_id'))})
                for number, payload, _extra in super()._shape(part, rows)]

    def _facts(self, part, source):
        """Kurs terakhir dari sana, hanya untuk mata uang yang belum punya kurs di sini."""
        rates = {}
        for row in source.rows('res.currency.rate', [], ['name', 'rate', 'currency_id']):
            name = row['currency_id'][1]
            if str(row['name']) > rates.get(name, ['', 0])[0]:
                rates[name] = [str(row['name'])[:10], row['rate']]
        return {'rate': rates, 'country': {row['id']: row['code'] for row in source.rows('res.country', [], ['code'])}, 'tax': {row['id']: row['name'] for row in source.rows('account.tax', [('active', 'in', [True, False])], ['name'])}}

    def _basis(self, part, old, currency, couriers, countries):
        """Dasar pembelian di luar harganya: ongkir, asal barang, garansi, dan pajaknya."""
        own, cost = part.migration_id.company_id.currency_id, old.get('shipping_cost') or 0.0
        notes = [self.env._('Pajak di sistem lama: %s', ', '.join(filter(None, (part.facts['tax'].get(str(number)) for number in old['tax_ids']))))] if old.get('tax_ids') else []
        notes += [f'{label}: {old[name]:,.0f}'.replace(',', '.') for name, label in (('warranty_replace_cost', self.env._('Biaya garansi ganti')), ('warranty_renewal_cost', self.env._('Biaya perpanjangan garansi'))) if old.get(name)]
        return {
            # ekspedisi lokal dicatat dalam rupiah walau barangnya dibeli dalam mata uang lain
            'ship_cost': max(cost, 0.0), 'ship_currency_id': own.id if cost >= rules.LOCAL_FREIGHT else currency, 'ship_by_id': couriers.get(courier_name(old)) or False,
            'origin_country_id': countries.get(part.facts['country'].get(str(ref(old.get('country_id'))))) or False, **self._origin(old),
            'service_period': (old.get('warranty_period') or 0) if old.get('under_warranty') else 0, 'service_unit': old.get('warranty_period_type') or 'months',
            'replace_period': (old.get('warranty_replace_period') or 0) if old.get('allow_replace') else 0, 'replace_unit': old.get('warranty_replace_period_type') or 'months', 'buy_note': '\n'.join(notes) or False}

    def _origin(self, old):
        """Alamat asal barang per bagian. Provinsi yang tidak dikenali tetap tertulis sesudah kotanya."""
        tidy = lambda value: ' '.join((value or '').split())
        state, city = re.sub(r'\s*\([A-Z]{2}\)$', '', tidy((old.get('state_id') or [0, ''])[1])), tidy(old.get('city'))
        found = self.env['res.country.state'].search([('name', '=ilike', state)], limit=2) if state else []
        if state and len(found) != 1 and state.casefold() not in city.casefold():
            city = ', '.join(filter(None, (city, state)))
        return {'origin_street': tidy(old.get('street')) or False, 'origin_street2': tidy(old.get('street2')) or False, 'origin_zip': tidy(old.get('zip')) or False,
                'origin_city': city or False, 'origin_state_id': found.id if len(found) == 1 else False}

    def _couriers(self, items):
        """{nama: nomor di sini}. Ejaan besar kecil dianggap sama, karena namanya tidak boleh kembar; yang dipakai ejaan yang paling sering."""
        Expedition = self.env['clickerp.expedition'].with_context(active_test=False)
        have, found = {row.name.lower(): row.id for row in Expedition.search([])}, {}
        spelled = Counter(filter(None, (courier_name(item.payload) for item in items)))
        for name in sorted(spelled, key=lambda name: (-spelled[name], name.islower(), name)):
            found[name] = have.get(name.lower()) or have.setdefault(name.lower(), Expedition.create({'name': name}).id)
        return found

    def _currency(self, part, name):
        currency = self.env['res.currency'].with_context(active_test=False).search([('name', '=', name)], limit=1)
        if currency and not currency.active:
            currency.active = True
        day, rate = part.facts['rate'].get(name) or ('', 0)
        company = part.migration_id.company_id
        if currency and currency != company.currency_id and rate and not currency.rate_ids.filtered(lambda row: row.company_id in (company, company.browse())):
            self.env['res.currency.rate'].create({'currency_id': currency.id, 'name': day, 'rate': rate, 'company_id': company.id})
        return currency.id

    def _load(self, part, items):
        Item, Info, migration = self.env['clickerp.migration.item'], self.env['product.supplierinfo'], part.migration_id
        partners, products = Item._map(migration, 'partner', items.mapped('group_ref')), Item._map(migration, 'product', items.mapped('parent_ref'))
        currencies = {name: self._currency(part, name) for name in {(item.payload.get('currency_id') or [0, ''])[1] for item in items} - {''}}
        couriers, countries = self._couriers(items), {land.code: land.id for land in self.env['res.country'].search([])}
        rows, kept = [], Item
        for item in items:
            old, partner, product = item.payload, partners.get(item.group_ref), self.env['product.product'].browse(products.get(item.parent_ref, 0))
            if not partner or not product:
                item.write({'status': 'skipped', 'reason': 'nothing' if partner else 'nobody'})
                continue
            price, discount = old.get('price') or 0.0, old.get('discount') or 0.0
            if old.get('discount_type') not in (None, False, 'percent'):       # potongan nominal
                price, discount = max(price - discount, 0.0), 0.0
            values = {'partner_id': partner, 'product_tmpl_id': product.product_tmpl_id.id, 'price': price, 'discount': discount, 'currency_id': currencies.get((old.get('currency_id') or [0, ''])[1]) or migration.company_id.currency_id.id,
                      'min_qty': old.get('min_qty') or 0.0, 'delay': old.get('delay') or 0, 'product_code': old.get('product_code') or False, 'product_name': old.get('product_name') or False,
                      'date_start': old.get('date_start') or False, 'date_end': old.get('date_end') or False, 'sequence': old.get('sequence') or 1, 'company_id': migration.company_id.id}
            if values['date_start'] and values['date_end'] and values['date_start'] > values['date_end']:      # terbalik di sana; yang menentukan berlakunya tanggal akhirnya
                values['date_start'] = False
            values.update(self._basis(part, old, values['currency_id'], couriers, countries))
            if line := Info.browse(item.res_id).exists():
                item._settle(line, values)
            else:
                rows.append(values)
                kept |= item
        for item, line, values in zip(kept, Info.create(rows), rows):
            item._remember(line, list(values))


class FileWorker(models.AbstractModel):
    """Foto galeri dan dokumen yang ditempel di produk. Brosur buatan sistem lama tidak termasuk, karena dibuat ulang di sini."""
    _name = 'clickerp.migration.file'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Berkas Produk'
    _title, _model, _after = 'Foto galeri dan berkas produk', 'ir.attachment', {'parent_ref': 'product'}
    _wanted = ('name', 'mimetype', 'file_size', 'type', 'url', 'res_model', 'res_id')

    def _reasons(self):
        return {'large': self.env._('Lebih dari 20 MB'), 'nothing': self.env._('Produknya tidak ada'), 'empty': self.env._('Berkasnya kosong')}

    def _scope(self, source):
        return [('res_model', 'in', ['product.template', 'product.product']), ('res_field', '=', False)]

    def _shape(self, part, rows):
        first = self._variants(part.migration_id, [row['res_id'] for row in rows if row['res_model'] == 'product.template'])
        return [(number, payload, {'parent_ref': first.get(payload['res_id'], 0) if payload['res_model'] == 'product.template' else payload['res_id']}) for number, payload, _extra in super()._shape(part, rows)]

    def _next(self, part, limit=5):
        return super()._next(part, limit=limit)

    def _owner(self, part, items):
        """{baris: (model, nomor di sini)}"""
        products = self.env['clickerp.migration.item']._map(part.migration_id, 'product', items.mapped('parent_ref'))
        return {item: ('product.template', self.env['product.product'].browse(products.get(item.parent_ref, 0)).product_tmpl_id.id) for item in items}

    def _load(self, part, items):
        File, source = self.env['ir.attachment'], self.env.context['migration_source']
        owners = self._owner(part, items)
        for item in items:
            old, (model, number) = item.payload, owners[item]
            if item.res_id:
                item.status = 'loaded'
            elif not number:
                item.write({'status': 'skipped', 'reason': 'nothing'})
            elif (old.get('file_size') or 0) > LARGE:
                item.write({'status': 'skipped', 'reason': 'large'})
            else:
                values = {'name': old.get('name') or self.env._('Berkas'), 'res_model': model, 'res_id': number}
                if old.get('type') == 'url':
                    values.update(type='url', url=old.get('url'))
                else:
                    found = source.rows(self._model, [('id', '=', item.source_id)], ['datas'])
                    values.update(mimetype=old.get('mimetype'), raw=base64.b64decode(found[0]['datas'] or b'') if found else b'')
                if not values.get('url') and not values.get('raw'):
                    item.write({'status': 'skipped', 'reason': 'empty'})
                else:
                    item.write({'status': 'loaded', 'res_id': File.create(values).id})
