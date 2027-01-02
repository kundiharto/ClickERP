"""Termin, kurs, penawaran, pesanan, dan order pembelian dari sistem lama, dengan nomor, tanggal, harga, dan sales aslinya."""
from contextlib import contextmanager

from odoo import Command, fields, models

from ..lib import rules
from .partner import ref

RECENT = 365
LIVE_RATES = (11.0, 12.0)       # tarif PPN yang masih berlaku; yang lain hanya ada di dokumen lama


class Trade(models.AbstractModel):
    """Yang dipakai bersama semua dokumen lama."""
    _name = 'clickerp.migration.trade'
    _inherit = 'clickerp.migration.worker'
    _description = 'Alat Dokumen Lama'

    def _maps(self, migration, items, **names):
        """{jenis: {nomor lama: nomor di sini}} untuk rujukan di isi dan barisnya. names: jenis=(isian kepala, isian baris)."""
        found = {}
        for kind, (heads, lines) in names.items():
            numbers = {ref(item.payload.get(name)) for item in items for name in heads} | {ref(line.get(name)) for item in items for line in item.payload.get('lines') or [] for name in lines}
            found[kind] = self.env['clickerp.migration.item']._map(migration, kind, numbers)
        return found

    def _keys(self, payload, heads=('partner_id',), line='product_id'):
        keys = {f"partner:{ref(payload.get(name))}" for name in heads if payload.get(name)}
        for row in payload.get('lines') or []:
            keys |= {f"product:{ref(row[line])}"} if row.get(line) else set()
            keys |= {f'sale_line:{number}' for number in row.get('sale_line_ids') or [ref(row.get('sale_line_id'))] if number} | ({f"purchase_line:{ref(row['purchase_line_id'])}"} if row.get('purchase_line_id') else set())
        return sorted(keys)

    def _with_lines(self, source, rows, model, field, names):
        """Baris ikut menjadi isi dokumennya, jadi perubahan di baris ikut terbaca."""
        lines = {}
        if rows:
            for line in source.rows(model, [(field, 'in', [row['id'] for row in rows])], [field, *names], order='id'):
                lines.setdefault(ref(line.pop(field)), []).append(line)
        for row in rows:
            row['lines'] = lines.get(row['id'], [])
        return rows

    def _dated(self, table, pairs, column='create_date'):
        """Tanggal asli, yang tidak bisa ditulis lewat jalur biasa."""
        pairs = [(at, number) for at, number in pairs if at and number]
        if pairs:
            self.env.flush_all()
            self.env.cr.execute_values(f'UPDATE {table} t SET {column} = v.at::timestamp FROM (VALUES %s) AS v(at, id) WHERE t.id = v.id', pairs)

    def _taxes(self, source):
        return {row['id']: [row['name'], row['amount'], row['type_tax_use'], bool(row.get('price_include'))] for row in source.rows('account.tax', [('active', 'in', [True, False])], ['name', 'amount', 'type_tax_use', 'price_include'])}

    def _tax(self, part, numbers, use, live=False):
        """Dokumen lama memakai tarifnya sendiri yang tidak bisa dipilih lagi; yang masih berjalan memakai pajak sekarang."""
        company, Tax, found = part.migration_id.company_id, self.env['account.tax'], self.env['account.tax']
        for number in numbers or []:
            name, amount, _use, included = part.facts['tax'].get(str(number)) or ('?', 0, use, False)
            now = company.account_sale_tax_id if use == 'sale' else company.account_purchase_tax_id
            if live and amount in LIVE_RATES and now:
                found |= now
                continue
            label = self.env._('%s (sistem lama)', name)
            tax = Tax.search([('name', '=', label), ('amount', '=', amount), ('type_tax_use', '=', use), ('company_id', '=', company.id)], limit=1)
            group = self.env['account.tax.group'].search([('company_id', '=', company.id)], limit=1) or self.env['account.tax.group'].create({'name': 'PPN', 'company_id': company.id, 'country_id': company.country_id.id})
            found |= tax or Tax.create({'name': label, 'tax_group_id': group.id, 'amount': amount, 'amount_type': 'percent', 'type_tax_use': use, 'company_id': company.id, 'active': False, 'price_include_override': 'tax_included' if included else 'tax_excluded'})
        return found.ids

    def _counted(self, part, old, field, quantity):
        """Pajak yang benar-benar masuk ke totalnya. Di sana ada baris yang masih menyebut tarif lama yang sudah tidak dihitung; yang benar yang tercetak dulu."""
        rates = {int(number): row[1] for number, row in part.facts['tax'].items()}
        used = {number for line in old['lines'] for number in line.get(field) or []}
        choices = [used, *({number for number in used if rates.get(number) != rate} for rate in sorted({rates.get(number, 0) for number in used})), set()]

        def gap(allowed):
            total = sum((line.get(quantity) or 0) * (line.get('price_unit') or 0) * (1 - (line.get('discount') or 0) / 100) * sum(rates.get(number, 0) for number in line.get(field) or [] if number in allowed) / 100 for line in old['lines'])
            return abs(total - (old.get('amount_tax') or 0))
        return min(choices, key=gap)

    def _unit_map(self, migration, lines, name):
        product = migration.part_ids.filtered(lambda part: part.kind == 'product')
        fake = [type('Row', (), {'payload': {'uom_id': line.get(name)}}) for line in lines]
        return self.env['clickerp.migration.product']._units(product, fake)

    def _bump(self, sequence, names):
        """Nomor berikutnya menyambung nomor terakhir di sistem lama, supaya tidak ada yang bertabrakan."""
        last = rules.last_number(sequence.prefix, sequence.suffix, names) if sequence else 0
        if last and last >= sequence.number_next_actual:
            sequence.number_next_actual = last + 1

    def _names(self, part, kind):
        self.env.cr.execute("SELECT payload->>'name' FROM clickerp_migration_item WHERE migration_id = %s AND kind = %s AND payload IS NOT NULL", [part.migration_id.id, kind])
        return [name for name, in self.env.cr.fetchall()]

    @contextmanager
    def _unlocked(self, document):
        """Pesanan terkunci tidak bisa diubah barisnya, juga oleh sistem. Kuncinya dikembalikan sesudahnya."""
        locked = document.locked
        if locked:
            document.locked = False
        yield
        if locked:
            document.locked = True

    def _sync_lines(self, document, field, rows):
        """Samakan baris dokumen yang sudah ada dengan isi terbarunya. rows: nilai yang memuat old_ref."""
        have = {line.old_ref: line for line in document[field] if line.old_ref}
        commands = [Command.update(have[row['old_ref']].id, {name: value for name, value in row.items() if name != 'old_ref'}) if row['old_ref'] in have else Command.create(row) for row in rows]
        gone = [line for number, line in have.items() if number not in {row['old_ref'] for row in rows}]
        return [*commands, *(Command.delete(line.id) for line in gone if not line.move_ids and not line.invoice_lines)]


class TermWorker(models.AbstractModel):
    _name = 'clickerp.migration.term'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Termin'
    _title, _model, _wanted = 'Termin pembayaran', 'account.payment.term', ('name', 'active', 'line_ids')

    def _reasons(self):
        return {'unused': self.env._('Tidak dipakai di pesanan atau pembelian mana pun')}

    def _pull(self, part, source):
        rows = super()._pull(part, source)
        lines = {line['id']: line for line in source.rows('account.payment.term.line', [('id', 'in', [number for row in rows for number in row['line_ids']])], ['value', 'value_amount', 'days', 'option'])} if rows else {}
        for row in rows:
            row['line_ids'] = [lines[number] for number in row['line_ids'] if number in lines]
        return rows

    def _facts(self, part, source):
        used = source.tally('sale.order', [], 'payment_term_id')
        for model, field in (('purchase.order', 'payment_term_id'), ('account.move', 'invoice_payment_term_id')):
            for number, count in source.tally(model, [], field).items():
                used[number] = used.get(number, 0) + count
        return {'used': used}

    def _load(self, part, items):
        Term = self.env['account.payment.term']
        for item in items:
            name, used = (item.payload.get('name') or '').strip(), part.facts['used'].get(str(item.source_id), 0)
            if item.res_id:
                item.status = 'loaded'
                continue
            if not used or not name:
                item.write({'status': 'skipped', 'reason': 'unused'})
                continue
            term = Term.with_context(active_test=False).search([('name', '=', name), ('company_id', 'in', (False, part.migration_id.company_id.id))], limit=1)
            if not term:
                rows, left = [], 100.0
                for line in item.payload['line_ids']:
                    days = {'delay_type': 'days_after_end_of_next_month' if line.get('option') == 'day_following_month' else 'days_after', 'nb_days': line.get('days') or 0}
                    if line['value'] == 'percent':
                        left -= line['value_amount']
                        rows.append({'value': 'percent', 'value_amount': line['value_amount'], **days})
                    elif line['value'] == 'balance' and left > 0:
                        rows.append({'value': 'percent', 'value_amount': left, **days})       # potongan nominal tetap terbaca di namanya
                        left = 0
                if left > 0:
                    rows.append({'value': 'percent', 'value_amount': left, 'delay_type': 'days_after', 'nb_days': 0})
                # Termin sekali pakai tidak memenuhi pilihan; yang sering dipakai tetap bisa dipilih.
                term = Term.create({'name': name, 'company_id': part.migration_id.company_id.id, 'active': used >= 10, 'line_ids': [Command.clear(), *map(Command.create, rows)]})
            item.write({'status': 'loaded', 'res_id': term.id})


class RateWorker(models.AbstractModel):
    _name = 'clickerp.migration.rate'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Kurs'
    _title, _model, _wanted = 'Riwayat kurs', 'res.currency.rate', ('name', 'rate', 'currency_id')

    def _load(self, part, items):
        Rate, company = self.env['res.currency.rate'], part.migration_id.company_id
        for item in items:
            old = item.payload
            currency = self.env['res.currency'].with_context(active_test=False).search([('name', '=', old['currency_id'][1])], limit=1)
            currency.active = True
            rate = Rate.browse(item.res_id).exists() or Rate.search([('currency_id', '=', currency.id), ('name', '=', str(old['name'])[:10]), ('company_id', '=', company.id)], limit=1)
            if rate:
                rate.rate = old['rate']
            else:
                rate = Rate.create({'currency_id': currency.id, 'name': str(old['name'])[:10], 'rate': old['rate'], 'company_id': company.id})
            item.write({'status': 'loaded', 'res_id': rate.id})


class SaleWorker(models.AbstractModel):
    _name = 'clickerp.migration.sale'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Penawaran dan Pesanan'
    _title, _model, _waits, _after = 'Penawaran dan pesanan', 'sale.order', True, {'group_ref': 'lead'}
    _heads = ('name', 'state', 'active', 'date_order', 'validity_date', 'commitment_date', 'create_date', 'partner_id', 'partner_invoice_id', 'partner_shipping_id', 'user_id', 'client_order_ref', 'origin', 'note',
              'payment_term_id', 'opportunity_id', 'inquiry_id', 'amount_total', 'amount_untaxed', 'amount_tax', 'currency_id')
    _rows = ('sequence', 'display_type', 'product_id', 'name', 'product_uom', 'product_uom_qty', 'qty_delivered', 'qty_invoiced', 'price_unit', 'discount', 'tax_id', 'customer_lead', 'is_delivery', 'is_downpayment')

    def _domain(self, part, source):
        since = ['|', ('write_date', '>=', part.synced_at), ('order_line.write_date', '>=', part.synced_at)] if part.synced_at else []
        return [('id', '>', part.cursor), *since]

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=400, order='id')
        return self._with_lines(source, rows, 'sale.order.line', 'order_id', self._rows)

    def _shape(self, part, rows):
        shaped = []
        for number, payload, _extra in super()._shape(part, rows):
            payload['note'] = rules.html_or_empty(payload.get('note'))
            shaped.append((number, payload, {'keys': self._keys(payload, ('partner_id', 'partner_invoice_id', 'partner_shipping_id')), 'group_ref': ref(payload.get('opportunity_id'))}))
        return shaped

    def _facts(self, part, source):
        return {'tax': self._taxes(source)}

    def _living(self, old):
        return old['state'] in ('draft', 'sent') and bool(old.get('validity_date')) and old['validity_date'] >= fields.Date.to_string(fields.Date.context_today(self))

    def _line_values(self, part, old, look):
        live, rows, counted = self._living(old), [], self._counted(part, old, 'tax_id', 'product_uom_qty')
        for line in old['lines']:
            values = {'old_ref': line['id'], 'sequence': line.get('sequence') or 10, 'name': line.get('name') or '-'}
            if line.get('display_type'):
                rows.append({**values, 'display_type': line['display_type']})
                continue
            product = self.env['product.product'].browse(look['product'].get(ref(line['product_id']), 0))
            values.update(product_id=product.id, product_uom_qty=line['product_uom_qty'], product_uom_id=look['unit'].get(ref(line.get('product_uom'))) or product.uom_id.id, price_unit=line['price_unit'], discount=line.get('discount') or 0.0,
                          customer_lead=line.get('customer_lead') or 0.0, tax_ids=[Command.set(self._tax(part, [number for number in line.get('tax_id') or [] if number in counted], 'sale', live))], is_downpayment=bool(line.get('is_downpayment')), **({'is_delivery': True} if line.get('is_delivery') and 'is_delivery' in self.env['sale.order.line']._fields else {}))
            if product.type == 'service' and old['state'] in ('sale', 'done'):
                values['qty_delivered'] = line.get('qty_delivered') or 0.0
            rows.append(values)
        return rows

    def _values(self, part, item, look):
        old, partner = item.payload, look['partner'].get(ref(item.payload['partner_id']))
        state = {'done': 'sale'}.get(old['state'], old['state'])
        return {
            'name': old['name'], 'state': state, 'locked': state == 'sale', 'partner_id': partner, 'partner_invoice_id': look['partner'].get(ref(old.get('partner_invoice_id'))) or partner,
            'partner_shipping_id': look['partner'].get(ref(old.get('partner_shipping_id'))) or partner, 'date_order': old['date_order'], 'validity_date': old.get('validity_date') or False,
            'commitment_date': old.get('commitment_date') or False, 'user_id': look['user'].get(ref(old.get('user_id'))) or False, 'client_order_ref': old.get('client_order_ref') or False, 'origin': old.get('origin') or False,
            'note': old.get('note') or False, 'payment_term_id': look['term'].get(ref(old.get('payment_term_id'))) or False, 'opportunity_id': look['lead'].get(ref(old.get('opportunity_id'))) or False,
        }

    def _look(self, part, items):
        look = self._maps(part.migration_id, items, partner=(('partner_id', 'partner_invoice_id', 'partner_shipping_id'), ()), user=(('user_id',), ()), term=(('payment_term_id',), ()), lead=(('opportunity_id',), ()), product=((), ('product_id',)))
        return {**look, 'unit': self._unit_map(part.migration_id, [line for item in items for line in item.payload['lines']], 'product_uom')}

    def _model_here(self, part):
        return self.env['sale.order'].with_context(skip_procurement=True, bypass_move_update=True).with_company(part.migration_id.company_id)

    def _load(self, part, items):
        Order, look, rows, kept = self._model_here(part), self._look(part, items), [], self.env['clickerp.migration.item']
        for item in items:
            values, lines = self._values(part, item, look), self._line_values(part, item.payload, look)
            order = Order.browse(item.res_id).exists()
            if order:
                item._settle(order, values)
                with self._unlocked(order):
                    order.write({self._lines: self._sync_lines(order, self._lines, lines)})
            else:
                rows.append({**values, 'old_system': True, 'company_id': part.migration_id.company_id.id, self._lines: [Command.create(line) for line in lines], **self._fixed(part)})
                kept |= item
        orders = Order.create(rows)
        for item, order, values in zip(kept, orders, rows):
            item._remember(order, [name for name in self._values(part, item, look)])
        self._dated(self._table, [(item.payload.get('create_date') or item.payload.get('date_order'), item.res_id) for item in kept])
        orders.invalidate_recordset(['create_date'])
        self._after_load(part, kept)

    def _extra(self, part, source):
        """Penawaran baru menyambung nomor lama bila format nomornya dipertahankan di tata letak suratnya."""
        layout = self.env['clickerp.quotation.layout']._for(part.migration_id.company_id)
        if layout.number_format:
            self._bump(layout.sequence_id, self._names(part, 'sale'))
        return 0

    def _after_load(self, part, items):
        """Inquiry yang melahirkan penawaran ini dihubungkan lagi, lewat barang yang sama atau satu-satunya permintaan."""
        inquiries = self.env['clickerp.migration.item']._map(part.migration_id, 'inquiry', [ref(item.payload.get('inquiry_id')) for item in items])
        for item in items:
            asked = self.env['pi.inquiry'].browse(inquiries.get(ref(item.payload.get('inquiry_id')), 0)).line_ids.filtered(lambda line: not line.sale_line_id)
            sold = self.env['sale.order'].browse(item.res_id).order_line.filtered('product_id')
            for line in asked:
                match = sold.filtered(lambda row: row.product_id.product_tmpl_id == line.product_tmpl_id)[:1] or (sold[:1] if len(asked) == 1 else sold.browse())
                if match:
                    line.write({'sale_line_id': match.id, 'quoted': True})

    _lines, _table = 'order_line', 'sale_order'

    def _fixed(self, part):
        return {'pricelist_id': False}


class PurchaseWorker(models.AbstractModel):
    _name = 'clickerp.migration.purchase'
    _inherit = 'clickerp.migration.sale'
    _description = 'Migrasi Order Pembelian'
    _title, _model, _waits, _after = 'Order pembelian', 'purchase.order', True, {}
    _table = 'purchase_order'
    _heads = ('name', 'state', 'date_order', 'date_approve', 'date_planned', 'create_date', 'partner_id', 'user_id', 'partner_ref', 'origin', 'notes', 'payment_term_id', 'currency_id', 'amount_total', 'amount_untaxed', 'amount_tax')
    _rows = ('sequence', 'display_type', 'product_id', 'name', 'product_uom', 'product_qty', 'qty_received', 'qty_invoiced', 'price_unit', 'taxes_id', 'date_planned')

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=400, order='id')
        return self._with_lines(source, rows, 'purchase.order.line', 'order_id', self._rows)

    def _shape(self, part, rows):
        return [(number, {**payload, 'notes': rules.html_or_empty(payload.get('notes'))}, {'keys': self._keys(payload)}) for number, payload, _extra in self._plain_shape(part, rows)]

    def _plain_shape(self, part, rows):
        return [(row['id'], {name: value for name, value in row.items() if name not in ('id', 'write_date')}, {}) for row in rows]

    def _line_values(self, part, old, look):
        rows, counted = [], self._counted(part, old, 'taxes_id', 'product_qty')
        for line in old['lines']:
            values = {'old_ref': line['id'], 'sequence': line.get('sequence') or 10, 'name': line.get('name') or '-'}
            if line.get('display_type'):
                rows.append({**values, 'display_type': line['display_type'], 'product_qty': 0})
                continue
            product = self.env['product.product'].browse(look['product'].get(ref(line['product_id']), 0))
            values.update(product_id=product.id, product_qty=line['product_qty'], uom_id=look['unit'].get(ref(line.get('product_uom'))) or product.uom_id.id, price_unit=line['price_unit'], tax_ids=[Command.set(self._tax(part, [number for number in line.get('taxes_id') or [] if number in counted], 'purchase'))], discount=0.0,
                          date_planned=line.get('date_planned') or old.get('date_planned') or old['date_order'])
            if product.type == 'service':
                values['qty_received'] = line.get('qty_received') or 0.0
            rows.append(values)
        return rows

    def _values(self, part, item, look):
        old = item.payload
        state = {'done': 'purchase'}.get(old['state'], old['state'])
        currency = self.env['res.currency'].with_context(active_test=False).search([('name', '=', (old.get('currency_id') or [0, ''])[1])], limit=1) or part.migration_id.company_id.currency_id
        return {'name': old['name'], 'state': state, 'locked': state == 'purchase', 'partner_id': look['partner'].get(ref(old['partner_id'])), 'date_order': old['date_order'], 'date_approve': old.get('date_approve') or False,
                'user_id': look['user'].get(ref(old.get('user_id'))) or False, 'partner_ref': old.get('partner_ref') or False, 'origin': old.get('origin') or False, 'note': old.get('notes') or False,
                'payment_term_id': look['term'].get(ref(old.get('payment_term_id'))) or False, 'currency_id': currency.id}

    def _look(self, part, items):
        look = self._maps(part.migration_id, items, partner=(('partner_id',), ()), user=(('user_id',), ()), term=(('payment_term_id',), ()), product=((), ('product_id',)))
        return {**look, 'unit': self._unit_map(part.migration_id, [line for item in items for line in item.payload['lines']], 'product_uom')}

    def _after_load(self, part, items):
        return None

    def _model_here(self, part):
        return self.env['purchase.order'].with_context(skip_procurement=True, bypass_move_update=True).with_company(part.migration_id.company_id)

    def _fixed(self, part):
        return {}

    def _extra(self, part, source):
        sequence = self.env['ir.sequence'].search([('code', '=', 'purchase.order'), ('company_id', 'in', (part.migration_id.company_id.id, False))], order='company_id', limit=1)
        self._bump(sequence, self._names(part, 'purchase'))
        return 0
