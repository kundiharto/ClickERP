"""Pelanggan dan vendor beserta riwayat siapa yang melayaninya."""
import json
import re
from collections import defaultdict

from odoo import api, fields, models

from ..lib import rules
from .item import CHUNK
from .quiet import loading

ADDRESS = ('street', 'street2', 'zip', 'city', 'state_id', 'country_id')
BASE = ('name', 'is_company', 'type', 'parent_id', 'commercial_partner_id', 'active', 'street', 'street2', 'zip', 'city', 'state_id', 'country_id', 'website', 'function', 'comment', 'vat', 'lang',
        'user_id', 'customer_rank', 'supplier_rank', 'create_date', 'create_uid')
EXTRA = re.compile(r'(?:phone|mobile|email)\d?')
NOTHING = [0, 0, 0, 0]
TYPES = {'contact', 'invoice', 'delivery', 'other'}


def ref(value):
    return value[0] if isinstance(value, (list, tuple)) and value else value or 0


class ResPartner(models.Model):
    _inherit = 'res.partner'

    never_used = fields.Boolean('Belum pernah ditawari atau memesan', copy=False, index='btree_not_null', help='Dari sistem lama. Tandanya hilang sendiri begitu ada penawaran atau order pertama.')

    def _fields_sync(self, values):
        """Setiap kontak membawa alamatnya sendiri. Tanpa ini, alamat orang pindah ke perusahaannya, dan alamat perusahaan
        menimpa orangnya. NPWP dan sejenisnya tetap turun dari perusahaan."""
        if not loading(self.env):
            return super()._fields_sync(values)
        if values.get('parent_id'):
            self.sudo()._commercial_sync_from_company()
        return self._children_sync(values)

    def _children_sync(self, values):
        if not loading(self.env):
            return super()._children_sync(values)
        names = values.keys() & set(self._commercial_fields())
        if names and self.child_ids and self.commercial_partner_id == self:
            self.sudo()._commercial_sync_to_descendants(names)
        return None

    def _handle_first_contact_creation(self):
        return None if loading(self.env) else super()._handle_first_contact_creation()

    @api.model
    def _clear_never_used(self, partners):
        known = (partners | partners.commercial_partner_id).sudo().filtered('never_used')
        if known:
            known.never_used = False


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.partner_id._clear_never_used(orders.partner_id)
        return orders


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.partner_id._clear_never_used(orders.partner_id)
        return orders


QUIETER = {'res.partner': ('never_used', 'hide_never_used'), 'sale.order': ('old_system', 'old_hidden')}       # {model: (tanda di datanya, saringan bawaannya)}


class ActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    def _get_action_dict(self):
        """Daftar kontak menyaring yang belum pernah dipakai, dan daftar penawaran menyaring yang lama dan sudah lewat. Saringannya terlihat dan bisa dilepas.
        Dari halaman pelanggan, semua penawarannya tetap tampil."""
        result = super()._get_action_dict()
        flag, name = QUIETER.get(self.res_model, ('', ''))
        if flag and 'active_id' not in str(result.get('domain') or '') and isinstance(result.get('context'), str) and result['context'].strip().startswith('{') and self.env[self.res_model].sudo().search_count([(flag, '=', True)], limit=1):
            inside = result['context'].strip()[1:].strip()
            result['context'] = "{'search_default_%s': 1" % name + (', ' + inside if inside != '}' else '}')
        return result


class PartnerWorker(models.AbstractModel):
    _name = 'clickerp.migration.partner'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Kontak'
    _title, _model, _picture = 'Pelanggan dan vendor', 'res.partner', 'image_1920'

    def _reasons(self):
        return {'private': self.env._('Alamat pribadi karyawan, ikut data SDM'), 'system': self.env._('Kontak bawaan sistem lama')}

    def _pull(self, part, source):
        names = [*BASE, *sorted(name for name in source.names(self._model) if EXTRA.fullmatch(name))]
        return source.rows(self._model, self._domain(part, source), ['write_date', *names], limit=500, order='id')

    def _shape(self, part, rows):
        shaped = []
        for row in rows:
            texts = [row.get(name) for name in sorted(row) if EXTRA.fullmatch(name)]
            keys = {f'e:{value.lower()}' for value in rules.emails(*(text for text in texts if text and '@' in text))[0]}
            keys |= {f't:{key}' for text in rules.split_values(*(text for text in texts if text and '@' not in text)) if (key := rules.phone_key(text))}
            payload = {name: value for name, value in row.items() if name not in ('id', 'write_date')}
            payload['comment'] = rules.html_or_empty(payload.get('comment'))
            shaped.append((row['id'], payload, {'parent_ref': ref(row.get('parent_id')), 'group_ref': ref(row.get('commercial_partner_id')) or row['id'], 'keys': sorted(keys)}))
        return shaped

    def _facts(self, part, source):
        """Yang hanya diketahui sistem lama: siapa yang bertransaksi, kode wilayah, dan kontak milik akun atau perusahaannya."""
        sold = source.tally('sale.order', [('state', 'in', ('sale', 'done'))], 'partner_id')
        users = source.rows('res.users', [], ['partner_id', 'login', 'share'])
        bare = {'__system__', 'public', 'portaltemplate', 'default', 'template'}
        return {
            **self._pictured(source), 'sold': sold, 'bought': source.tally('purchase.order', [('state', 'in', ('purchase', 'done'))], 'partner_id'), 'offered': source.tally('sale.order', [], 'partner_id'),
            'asked': source.tally('crm.lead', [('partner_id', '!=', False)], 'partner_id'), 'billed': source.tally('account.move', [('move_type', 'in', ['out_invoice', 'out_refund', 'in_invoice', 'in_refund'])], 'partner_id'),
            'system': [ref(user['partner_id']) for user in users if (user.get('login') or '').lower() in bare],
            'staff': {ref(user['partner_id']): user['id'] for user in users if not user.get('share') and (user.get('login') or '').lower() not in bare},
            'pays_in': {row['id']: row['property_purchase_currency_id'][1] for row in source.rows(self._model, [('property_purchase_currency_id', '!=', False)], ['property_purchase_currency_id'])
                        if row['property_purchase_currency_id'] and row['property_purchase_currency_id'][1] != part.migration_id.company_id.currency_id.name} if 'property_purchase_currency_id' in source.names(self._model) else {},
            'own': [ref(company['partner_id']) for company in source.rows('res.company', [], ['partner_id'])],
            'country': {row['id']: row['code'] for row in source.rows('res.country', [], ['code'])},
            'state': {row['id']: [row['code'], row['name'], ref(row['country_id'])] for row in source.rows('res.country.state', [], ['code', 'name', 'country_id'])},
        }

    # ------------------------------------------------------------------ memilah
    def _judge(self, part):
        Item, migration, facts = self.env['clickerp.migration.item'], part.migration_id, part.facts
        users = Item._map(migration, 'user', facts['staff'].values())
        staff = {int(partner): users.get(user) for partner, user in facts['staff'].items()}
        system, own = set(facts['system']), set(facts['own'])
        fresh = ('status', '=', 'new')
        here = {number: migration.company_id.partner_id.id for number in own} | {number: self.env['res.users'].browse(user).partner_id.id for number, user in staff.items() if user}
        for item in Item._find(migration, 'partner', fresh, ('source_id', 'in', list(here))):
            item.write({'status': 'loaded', 'res_id': here[item.source_id]})
        Item._find(migration, 'partner', fresh, ('source_id', 'in', list(system))).write({'status': 'skipped', 'reason': 'system'})
        # Alamat pribadi hanya ikut bila ada transaksi atas namanya: dokumennya tetap harus punya pelanggan.
        used = sorted({int(number) for name in ('sold', 'bought', 'offered', 'asked', 'billed') for number in facts.get(name) or {}} | {0})
        Item._find(migration, 'partner', ('status', '=', 'skipped'), ('reason', '=', 'private'), ('source_id', 'in', used)).write({'status': 'new', 'reason': False})
        self.env.flush_all()
        self.env.cr.execute("""
            UPDATE clickerp_migration_item SET status = CASE WHEN payload->>'type' = 'private' AND NOT source_id = ANY(%s) THEN 'skipped' WHEN merged_ref > 0 THEN 'merged' ELSE 'ready' END,
                   reason = CASE WHEN payload->>'type' = 'private' AND NOT source_id = ANY(%s) THEN 'private' END
             WHERE migration_id = %s AND kind = 'partner' AND status = 'new'""", [used, used, migration.id])
        Item.invalidate_model(['status', 'reason'])
        self._ask_same(part)
        self._release(migration)

    def _weigh(self, part):
        """{perusahaan di sistem lama: [jual, beli, ditawari, ditanya]}, disimpan di tiap kontaknya supaya pemuatan tidak menghitungnya lagi."""
        self.env.flush_all()
        self.env.cr.execute("SELECT source_id, group_ref FROM clickerp_migration_item WHERE migration_id = %s AND kind = 'partner'", [part.migration_id.id])
        group = dict(self.env.cr.fetchall())
        total = defaultdict(lambda: [0, 0, 0, 0])
        for index, name in enumerate(('sold', 'bought', 'offered', 'asked')):
            for partner, count in part.facts[name].items():
                total[group.get(int(partner), int(partner))][index] += count
        if total:
            self.env.cr.execute_values("UPDATE clickerp_migration_item i SET weight = v.w::jsonb FROM (VALUES %s) AS v(g, w) WHERE i.kind = 'partner' AND i.group_ref = v.g AND i.migration_id = " + str(int(part.migration_id.id)),
                                       [(company, json.dumps(counts)) for company, counts in total.items()])
        self.env['clickerp.migration.item'].invalidate_model(['weight'])
        return total

    def _ask_same(self, part):
        """Email atau nomor yang sama di perusahaan berbeda hanya ditanyakan bila ada transaksinya. Sisanya masuk apa adanya."""
        Item, Question, migration = self.env['clickerp.migration.item'], self.env['clickerp.migration.question'], part.migration_id
        gone = {item.source_id: self._final(migration, item.source_id) for item in Item._find(migration, 'partner', ('merged_ref', '!=', 0))}      # orang di bawah perusahaan yang digabung ikut penggantinya
        people = [(item.source_id, gone.get(item.group_ref, item.group_ref), item.keys or []) for item in Item._find(migration, 'partner', ('status', 'in', ('ready', 'asking', 'loaded')))]
        weights = self._weigh(part)
        important = {company for company, (sold, bought, _offered, _asked) in weights.items() if sold or bought}
        told = Question._told(migration, 'partner')
        for companies, keys in rules.same_groups(people, important):
            code = 'same:' + ','.join(map(str, companies))
            if any(set(companies) <= asked for asked in told):
                continue
            members = Item._find(migration, 'partner', ('source_id', 'in', companies))
            if Question.search_count([('migration_id', '=', migration.id), ('code', '=', code)], limit=1) or len(members) < len(companies) or all(item.status in ('loaded', 'merged') for item in members):
                continue
            order = members.sorted(lambda item: (-weights[item.source_id][0] - weights[item.source_id][1], -weights[item.source_id][2], item.source_id))
            first = rules.name_key(order[0].payload.get('name'))
            rows = [{'id': item.source_id, 'name': item.payload.get('name') or '', 'city': item.payload.get('city') or '', 'sold': weights[item.source_id][0], 'bought': weights[item.source_id][1],
                     'offered': weights[item.source_id][2], 'owner': (item.payload.get('user_id') or [0, ''])[1], 'same': rules.name_key(item.payload.get('name')) == first} for item in order]
            buys = weights[order[0].source_id][1] > weights[order[0].source_id][0]
            Question._raise(migration, code, area='purchase' if buys else 'sales', rows=rows, same=sorted(('+' if key[0] == 't' else '') + key[2:] for key in keys), weight=sum(sum(weights[item.source_id][:2]) for item in order),
                            owner=next((ref(item.payload.get('user_id')) for item in order if item.payload.get('user_id')), 0))
            Item._find(migration, 'partner', ('group_ref', 'in', companies), ('status', '=', 'ready'), ('res_id', '=', 0)).status = 'asking'

    def _release(self, migration):
        """Yang tidak lagi ditanyakan di mana pun tidak boleh tertahan."""
        held = {row['id'] for question in self.env['clickerp.migration.question'].search([('migration_id', '=', migration.id), ('kind', '=', 'partner'), ('state', '=', 'open')]) for row in question.rows}
        self.env['clickerp.migration.item']._find(migration, 'partner', ('status', '=', 'asking'), ('group_ref', 'not in', list(held))).status = 'ready'

    def _answer_same(self, question):
        """Yang dinyatakan sama digabung ke perusahaan pertama; kontak di bawahnya ikut pindah induk."""
        Item, migration = self.env['clickerp.migration.item'].sudo(), question.migration_id
        main = self._final(migration, question.rows[0]['id'])
        for number in question.answer['same']:
            item = Item._find(migration, 'partner', ('source_id', '=', number))
            if item and item.source_id != main and self._final(migration, number) != main:
                item.write({'merged_ref': main, 'status': 'merged'})
        companies = [row['id'] for row in question.rows]
        busy = {row['id'] for other in self.env['clickerp.migration.question'].sudo().search([('migration_id', '=', migration.id), ('kind', '=', 'partner'), ('state', '=', 'open')]) for row in other.rows}
        free = [number for number in companies if number not in busy]
        Item._find(migration, 'partner', ('group_ref', 'in', free), ('status', '=', 'asking')).status = 'ready'

    def _asked(self, question):
        return self.env['clickerp.migration.item'].sudo()._find(question.migration_id, 'partner', ('group_ref', 'in', [row['id'] for row in question.rows]))

    # ------------------------------------------------------------------ memasukkan
    def _next(self, part, limit=CHUNK):
        """Induk dulu. Yang induknya masih ditanyakan menunggu; yang induknya tidak dibawa berdiri sendiri."""
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT i.id FROM clickerp_migration_item i LEFT JOIN clickerp_migration_item p ON p.migration_id = i.migration_id AND p.kind = i.kind AND p.source_id = i.parent_ref AND p.id != i.id
             WHERE i.migration_id = %s AND i.kind = 'partner' AND (i.status = 'ready' OR (i.status = 'merged' AND COALESCE(i.res_id, 0) = 0))
               AND (i.status != 'merged' OR EXISTS (SELECT 1 FROM clickerp_migration_item m WHERE m.migration_id = i.migration_id AND m.kind = i.kind AND m.source_id = i.merged_ref AND m.res_id > 0))
               AND (p.id IS NULL OR p.res_id > 0 OR p.status IN ('skipped', 'failed'))
             ORDER BY i.status = 'merged', i.id LIMIT %s""", [part.migration_id.id, CHUNK])
        ids = [row[0] for row in self.env.cr.fetchall()]
        if not ids:     # lingkaran induk: lepaskan induknya satu per satu, supaya tidak ada yang tertinggal
            stuck = self.env['clickerp.migration.item']._find(part.migration_id, 'partner', ('status', '=', 'ready'))
            parents = {item.source_id: item.status for item in self.env['clickerp.migration.item']._find(part.migration_id, 'partner', ('source_id', 'in', stuck.mapped('parent_ref')))}
            ids = stuck.filtered(lambda item: parents.get(item.parent_ref) == 'ready' and self._circular(part.migration_id, item))[:1].ids
            self.env['clickerp.migration.item'].browse(ids).parent_ref = 0
        return self.env['clickerp.migration.item'].browse(ids)

    def _circular(self, migration, item):
        seen, number = {item.source_id}, item.parent_ref
        while number:
            if number in seen:
                return True
            seen.add(number)
            number = self.env['clickerp.migration.item']._find(migration, 'partner', ('source_id', '=', number)).parent_ref
        return False

    def _lookup(self, part, items):
        """Semua rujukan satu potongan dicari sekali."""
        Item, migration, facts = self.env['clickerp.migration.item'], part.migration_id, part.facts
        people = {ref(item.payload.get(name)) for item in items for name in ('user_id', 'create_uid')}
        countries = {country.code: country.id for country in self.env['res.country'].search([('code', 'in', [code for code in facts['country'].values() if code])])}
        country = {int(key): countries.get(code) for key, code in facts['country'].items()}
        state = self._states(items, facts, country)
        return {'user': Item._map(migration, 'user', people), 'country': country, 'state': state, 'partner': Item._map(migration, 'partner', items.mapped('parent_ref') + items.mapped('merged_ref')),
                'langs': {code for code, _name in self.env['res.lang'].get_installed()}}

    def _states(self, items, facts, country):
        """Provinsi dicari menurut namanya, lalu kodenya. Wilayah luar negeri yang belum dikenal dibuat, supaya alamatnya tidak hilang sebagian."""
        State, found = self.env['res.country.state'], {}
        for number in {ref(item.payload.get('state_id')) for item in items} - {0}:
            code, name, home = facts['state'].get(str(number)) or ('', '', 0)
            land = self.env['res.country'].browse(country.get(home) or 0)
            known = State.search([('country_id', '=', land.id)]) if land else State
            state = known.filtered(lambda row: rules.place_key(row.name) == rules.place_key(name))[:1] or known.filtered(lambda row: row.code == code)[:1]
            if not state and land and land.code != 'ID' and name:
                state = State.create({'country_id': land.id, 'name': name, 'code': code or name[:3].upper()})
            found[number] = state.id
        return found

    def _values(self, item, look):
        old = item.payload
        emails, strange = rules.emails(*(old.get(name) for name in sorted(old) if name.startswith('email')))
        numbers = rules.phones(*(old.get(name) for name in ('phone', 'mobile')), *(old.get(name) for name in sorted(old) if EXTRA.fullmatch(name) and not name.startswith('email')))
        weight = item.weight or NOTHING
        name = rules.person_name(old.get('name'))
        name = name if re.search(r'\w', name) else ''       # “-” atau titik saja bukan nama
        values = {
            'name': name or (False if old.get('parent_id') and old.get('type') != 'contact' else (emails or numbers or [self.env._('Tanpa nama %s', item.source_id)])[0]),
            'is_company': bool(old.get('is_company')), 'type': old.get('type') if old.get('type') in TYPES else 'contact', 'parent_id': look['partner'].get(item.parent_ref) or False, 'active': old.get('active', True),
            'email': emails[0] if emails else False, 'phone': numbers[0] if numbers else False, 'street': old.get('street') or False, 'street2': old.get('street2') or False, 'zip': old.get('zip') or False,
            'city': old.get('city') or False, 'country_id': look['country'].get(ref(old.get('country_id'))) or False, 'state_id': look['state'].get(ref(old.get('state_id'))) or False,
            'website': old.get('website') or False, 'function': old.get('function') or False, 'comment': old.get('comment') or False, 'user_id': look['user'].get(ref(old.get('user_id'))) or False,
            'never_used': not any(weight) and not old.get('supplier_rank'),
        }
        if old.get('lang') in look['langs']:
            values['lang'] = old['lang']
        home = self.env['res.partner'].browse(values['parent_id'] or ())
        if values['type'] == 'contact' and (values['street'] or values['city']) and (home.street or home.city) and any((home._fields[name].convert_to_write(home[name], home) or False) != values[name] for name in ADDRESS):
            values['type'] = 'other'        # aturan inti: “contact” berarti alamatnya sama, dan menyuntingnya mengubah alamat perusahaan
        return values, emails[1:], numbers[1:], strange

    def _load(self, part, items):
        look, Partner = self._lookup(part, items), self.env['res.partner']
        for item in items.filtered(lambda row: row.status == 'merged'):
            self._load_merged(item, look)
        rows = [(item, *self._values(item, look)) for item in items if item.status == 'ready']
        fresh = [row for row in rows if not row[0].res_id]
        ranks = [{'customer_rank': 1 if (item.weight or NOTHING)[0] or (item.weight or NOTHING)[2] or item.payload.get('customer_rank') else 0,
                  'supplier_rank': 1 if (item.weight or NOTHING)[1] or item.payload.get('supplier_rank') else 0} for item, *_rest in fresh]
        firsts = [{'first_touch_user_id': look['user'].get(ref(item.payload.get('create_uid'))) or False} if 'first_touch_user_id' in Partner._fields else {} for item, *_rest in fresh]
        partners = Partner.create([{**values, **rank, **first} for (_item, values, *_rest), rank, first in zip(fresh, ranks, firsts)])
        for partner, (item, values, emails, numbers, strange) in zip(partners, fresh):
            item._remember(partner, list(values))
            self._other_ways(partner, emails, numbers, strange)
            self._tax_number(item, partner)
        created = {row[0].id for row in fresh}
        for item, values, *_rest in rows:
            if item.res_id and item.id not in created:
                partner = Partner.browse(item.res_id)
                item._settle(partner, values)
                number, before = (item.payload.get('vat') or '').strip(), item.written.get('vat') or ['', False]
                if number != before[0] and (partner.vat or False) == before[1]:      # yang sudah diganti orang dibiarkan
                    self._tax_number(item, partner)
        self.env.flush_all()
        dates = [(item.payload['create_date'], item.res_id) for item, *_rest in fresh if item.payload.get('create_date')]
        if dates:       # "pelanggan sejak" mengikuti sistem lamanya
            self.env.cr.execute_values('UPDATE res_partner p SET create_date = v.at::timestamp FROM (VALUES %s) AS v(at, id) WHERE p.id = v.id', dates)
            partners.invalidate_recordset(['create_date'])

    def _other_ways(self, partner, emails, numbers, strange, names=()):
        """Email dan nomor kedua dan seterusnya tetap tersimpan dan ikut dicari."""
        Alias = self.env['partner.alias']
        rows = [('email', value, '') for value in emails] + [('phone', value, '') for value in numbers] + [('name', value, self.env._('Isi email yang tidak berbentuk email')) for value in strange] \
            + [('name', value, self.env._('Nama di sistem lama sebelum digabung')) for value in names]
        have = {(alias.kind, alias.value_normalized or '') for alias in partner.partner_alias_ids}
        new = []
        for kind, value, note in rows:
            plain = Alias._normalize_value(kind, value, partner.is_company) or ''
            if kind != 'name' and (not plain or kind == 'phone' and not rules.phone_key(value)):        # nomor yang tidak lengkap tetap terbaca, tetapi tidak dipakai untuk mengenali
                kind, note = 'name', self.env._('Nomor atau email yang tidak lengkap')
                plain = Alias._normalize_value(kind, value, partner.is_company) or ''
            if plain and (kind, plain) not in have:
                have.add((kind, plain))
                new.append({'partner_id': partner.id, 'kind': kind, 'value': value, 'source': 'import', 'note': note})
        Alias.create(new)

    def _tax_number(self, item, partner):
        """NPWP dan penanda perusahaan. Sistem ini menurunkan “perusahaan” dari NPWP, jadi penanda aslinya ditulis sesudahnya."""
        number, notes = (item.payload.get('vat') or '').strip(), {}
        if number and not partner.parent_id:
            try:
                with self.env.cr.savepoint():
                    partner.vat = number
                    self.env.flush_all()
            except Exception:  # noqa: BLE001 - bentuknya ditolak: jangan hilang, jangan pula dipakai
                partner.invalidate_recordset()
                partner.comment = (partner.comment or '') + self.env._('NPWP di sistem lama (bentuknya tidak valid): %s', number)
                notes['comment'] = item._plain(partner, 'comment')
        company = bool(item.payload.get('is_company'))
        if partner.is_company != company:
            partner.is_company = company
        item.written = {**item.written, **notes, 'vat': [number, partner.vat or False], 'is_company': company}

    def _load_merged(self, item, look):
        """Yang digabung meninggalkan nama, email, dan nomornya di kontak yang dipertahankan."""
        keep = self.env['res.partner'].browse(look['partner'][item.merged_ref])
        old = item.payload
        emails, strange = rules.emails(*(old.get(name) for name in sorted(old) if name.startswith('email')))
        numbers = rules.phones(*(old.get(name) for name in sorted(old) if EXTRA.fullmatch(name) and not name.startswith('email')))
        known = {rules.phone_key(value) for value in rules.split_values(keep.phone)}
        self._other_ways(keep, [value for value in emails if value.lower() != (keep.email or '').lower()], [value for value in numbers if rules.phone_key(value) not in known], strange)
        if old.get('name') and rules.name_key(old['name']) != rules.name_key(keep.name):
            self._other_ways(keep, [], [], [], names=[old['name']])
        item.res_id = keep.id

    def _extra(self, part, source):
        """Pemasok luar negeri dibeli dengan mata uangnya sendiri. Yang sudah dipilih di sini tidak diganti."""
        paid = part.facts.get('pays_in') or {}
        here = self.env['clickerp.migration.item']._map(part.migration_id, 'partner', [int(number) for number in paid])
        for name in set(paid.values()):
            vendors = self.env['res.partner'].with_company(part.migration_id.company_id).browse([here[int(number)] for number, other in paid.items() if other == name and here.get(int(number))]).exists()
            currency = self.env['res.currency'].with_context(active_test=False).search([('name', '=', name)], limit=1)
            if currency and (bare := vendors.filtered(lambda vendor: not vendor.property_purchase_currency_id)):
                currency.active = True
                # inti ikut mengganti mata uang semua harga pemasok itu; harga yang sudah ada dikembalikan ke mata uangnya sendiri
                before = self.env['product.supplierinfo'].with_context(active_test=False).search([('partner_id', 'in', bare.ids)]).grouped('currency_id')
                bare.property_purchase_currency_id = currency
                for own, prices in before.items():
                    prices.currency_id = own
        return super()._extra(part, source)

    def _may_picture(self, part, record):
        return record != part.migration_id.company_id.partner_id


class OwnerWorker(models.AbstractModel):
    """Setiap pergantian sales di sistem lama, dengan tanggal dan pelaku aslinya."""
    _name = 'clickerp.migration.owner'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Riwayat PJ'
    _title, _model, _after = 'Riwayat pergantian sales', 'mail.tracking.value', {'parent_ref': 'partner'}

    def _reasons(self):
        return {'gone': self.env._('Kontaknya tidak dibawa atau sudah dihapus'), 'same': self.env._('Orangnya tidak berganti')}

    def _watched(self, source):
        return [row['id'] for row in source.rows('ir.model.fields', [('model', '=', 'res.partner'), ('name', '=', 'user_id')], ['name'])]

    def _pull(self, part, source):
        rows = source.rows(self._model, [('id', '>', part.cursor), *self._scope(source)],
                           ['create_date', 'create_uid', 'old_value_integer', 'new_value_integer', 'old_value_char', 'new_value_char', 'mail_message_id'], limit=500, order='id')
        notes = {row['id']: row for row in source.rows('mail.message', [('id', 'in', [ref(row['mail_message_id']) for row in rows])], ['res_id', 'model'])} if rows else {}
        for row in rows:
            note = notes.get(ref(row.pop('mail_message_id')), {})
            row['partner'] = note.get('res_id') if note.get('model') == 'res.partner' else 0
        return rows

    def _scope(self, source):
        return [('field', 'in', self._watched(source))]

    def _shape(self, part, rows):
        return [(number, payload, {'parent_ref': payload.get('partner') or 0}) for number, payload, _extra in super()._shape(part, rows)]

    def _next(self, part, limit=CHUNK * 5):
        return super()._next(part, limit=limit)

    def _load(self, part, items):
        Item, History = self.env['clickerp.migration.item'], self.env['clickerp.ownership.history']
        partners = Item._map(part.migration_id, 'partner', items.mapped('parent_ref'))
        users = Item._map(part.migration_id, 'user', {ref(item.payload.get(name)) for item in items for name in ('old_value_integer', 'new_value_integer', 'create_uid')})
        rows, kept = [], Item
        for item in items:
            old, partner = item.payload, self.env['res.partner'].browse(partners.get(item.parent_ref, 0))
            if not partner:
                item.write({'status': 'skipped', 'reason': 'gone'})
            elif old['old_value_integer'] == old['new_value_integer']:
                item.write({'status': 'skipped', 'reason': 'same'})
            elif item.res_id:
                item.status = 'loaded'      # buku catatannya hanya bertambah
            else:
                empty = self.env._('kosong')
                rows.append({'res_model': 'res.partner', 'res_id': partner.id, 'res_name': partner.display_name, 'kind': 'owner', 'previous_owner_id': users.get(old['old_value_integer']), 'new_owner_id': users.get(old['new_value_integer']),
                             'summary': f"{old['old_value_char'] or empty} → {old['new_value_char'] or empty}", 'changed_by_user_id': users.get(ref(old.get('create_uid'))), 'changed_at': old['create_date'],
                             'change_reason': self.env._('Dari sistem lama'), 'company_id': part.migration_id.company_id.id})
                kept |= item
        for item, line in zip(kept, History.create(rows)):
            item.write({'status': 'loaded', 'res_id': line.id})
