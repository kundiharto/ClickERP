"""Peluang, Inquiry, pergantian sales di dokumen, dan percakapan yang masih berjalan."""
from datetime import timedelta

from odoo import fields, models
from odoo.tools import html2plaintext

from ..lib import rules
from .item import CHUNK
from .partner import ref
from .trade import RECENT

SHIFT = {'crm.lead': ('lead', 'user_id'), 'sale.order': ('sale', 'user_id'), 'account.move': ('invoice', 'invoice_user_id')}


class LeadWorker(models.AbstractModel):
    _name = 'clickerp.migration.lead'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Peluang'
    _title, _model, _waits = 'Lead dan peluang', 'crm.lead', True
    _wanted = ('name', 'type', 'active', 'stage_id', 'user_id', 'partner_id', 'partner_name', 'contact_name', 'email_from', 'phone', 'mobile', 'function', 'street', 'street2', 'city', 'zip', 'website', 'description', 'tag_ids', 'lost_reason',
               'source_id', 'medium_id', 'campaign_id', 'expected_revenue', 'date_deadline', 'date_closed', 'priority', 'create_date', 'referred')

    def _shape(self, part, rows):
        return [(number, {**payload, 'description': rules.html_or_empty(payload.get('description'))}, {'keys': self._keys(payload)}) for number, payload, _extra in super()._shape(part, rows)]

    def _facts(self, part, source):
        return {'tag': {row['id']: row['name'] for row in source.rows('crm.tag', [], ['name'])}, 'stage': {row['id']: [row['name'], bool(row.get('is_won')), row.get('sequence') or 0] for row in source.rows('crm.stage', [], ['name', 'is_won', 'sequence'])}}

    def _named(self, model, name, **values):
        """Yang bernama sama dipakai; selebihnya dibuat."""
        name = (name or '').strip()
        if not name:
            return False
        Model = self.env[model].with_context(active_test=False, lang='en_US')
        found = Model.search([('name', '=ilike', name)], limit=1) or Model.with_context(lang=self.env.lang).search([('name', '=ilike', name)], limit=1)
        return (found or Model.create({'name': name, **values})).id

    def _stage(self, part, number):
        name, won, sequence = part.facts['stage'].get(str(number)) or ('', False, 0)
        Stage = self.env['crm.stage']
        if won:
            return Stage.search([('is_won', '=', True)], limit=1).id
        if not name or name.lower() in ('new', 'lost'):
            return Stage.search([('is_won', '=', False)], order='sequence', limit=1).id
        return self._named('crm.stage', name, sequence=min(sequence, 60))

    def _closing(self, part, old):
        """(aktif, alasan kalah). Yang lama tidak disentuh diarsipkan tanpa dianggap kalah, supaya daftarnya berisi yang masih mungkin."""
        name, won, _sequence = part.facts['stage'].get(str(ref(old.get('stage_id')))) or ('', False, 0)
        if won:
            return True, False      # yang menang tidak bisa diarsipkan di sini, dan memang pantas terlihat
        if name.lower() == 'lost' or old.get('lost_reason'):
            return False, (old.get('lost_reason') or [0, self.env._('Kalah di sistem lama')])[1]
        fresh = (old.get('create_date') or '') >= fields.Datetime.to_string(fields.Datetime.now() - timedelta(days=RECENT))
        return bool(old.get('active')) and fresh, False

    def _load(self, part, items):
        migration, company = part.migration_id, part.migration_id.company_id
        Lead, maps = self.env['crm.lead'].with_company(company), self._maps(migration, items, partner=(('partner_id',), ()), user=(('user_id',), ()))
        cache, rows, kept = {}, [], self.env['clickerp.migration.item']

        def named(model, pair):
            key = model, (pair or [0, ''])[1]
            if key not in cache:
                cache[key] = self._named(*key)
            return cache[key]
        for item in items:
            old = item.payload
            active, lost = self._closing(part, old)
            tags = {number: cache.setdefault(('tag', number), self._named('crm.tag', part.facts['tag'].get(str(number)))) for number in old.get('tag_ids') or []}
            values = {'name': old.get('name') or '-', 'type': old.get('type') or 'opportunity', 'active': active, 'stage_id': self._stage(part, ref(old.get('stage_id'))), 'user_id': maps['user'].get(ref(old.get('user_id'))) or False,
                      'partner_id': maps['partner'].get(ref(old.get('partner_id'))) or False, 'lost_reason_id': named('crm.lost.reason', [0, lost]) if lost else False, 'source_id': named('utm.source', old.get('source_id')), 'medium_id': named('utm.medium', old.get('medium_id')),
                      'campaign_id': named('utm.campaign', old.get('campaign_id')), 'expected_revenue': old.get('expected_revenue') or 0.0, 'date_deadline': old.get('date_deadline') or False, 'priority': old.get('priority') or '0',
                      **{name: old.get(name) or False for name in ('partner_name', 'contact_name', 'email_from', 'function', 'street', 'street2', 'city', 'zip', 'website', 'description', 'referred')}, 'phone': old.get('phone') or old.get('mobile') or False}
            if lost:
                values['probability'] = 0
            lead = Lead.browse(item.res_id).exists()
            if lead:
                item._settle(lead, values)
            else:
                rows.append({**values, 'tag_ids': [(6, 0, [number for number in tags.values() if number])], 'old_system': True, 'company_id': company.id})
                kept |= item
        for item, lead, values in zip(kept, Lead.create(rows), rows):
            item._remember(lead, [name for name in values if name not in ('tag_ids', 'old_system', 'company_id')])
        self._dated('crm_lead', [(item.payload.get('create_date'), item.res_id) for item in kept])
        self._dated('crm_lead', [(item.payload.get('date_closed'), item.res_id) for item in kept], 'date_closed')
        Lead.browse(kept.mapped('res_id')).invalidate_recordset(['create_date', 'date_closed'])


class InquiryWorker(models.AbstractModel):
    _name = 'clickerp.migration.inquiry'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Inquiry'
    _title, _model, _waits, _after = 'Inquiry produk', 'product.inquiry', True, {'group_ref': 'lead'}
    _heads = ('name', 'state', 'customer_id', 'opportunity_id', 'create_date', 'create_uid', 'responded_by_id', 'done_at', 'product_description_text', 'note')

    def _pull(self, part, source):
        rows = source.rows(self._model, self._domain(part, source), ['write_date', *self._heads], limit=300, order='id')
        return self._with_lines(source, rows, 'product.inquiry.products_requested', 'inquiry_id', ('name', 'product_id', 'spesification', 'price_range', 'state'))

    def _shape(self, part, rows):
        first = self._variants(part.migration_id, [ref(line.get('product_id')) for row in rows for line in row['lines']])
        shaped = []
        for number, payload, _extra in super()._shape(part, rows):
            for line in payload['lines']:
                line['product_id'] = first.get(ref(line.get('product_id')), 0)
                line['spesification'] = html2plaintext(line.get('spesification') or '').strip()
            payload['note'] = html2plaintext(payload.get('note') or '').strip()
            shaped.append((number, payload, {'keys': self._keys(payload, ('customer_id',)), 'group_ref': ref(payload.get('opportunity_id'))}))
        return shaped

    def _facts(self, part, source):
        return {'won': source.tally('sale.order', [('state', 'in', ['sale', 'done'])], 'inquiry_id')}

    def _state(self, part, item):
        """(status, alasan). Yang lama dan tidak berlanjut ditutup, supaya antreannya berisi yang benar-benar menunggu."""
        old = item.payload
        fresh = (old.get('create_date') or '') >= fields.Datetime.to_string(fields.Datetime.now() - timedelta(days=RECENT))
        if str(item.source_id) in part.facts['won']:
            return 'won', False
        if old['state'] == 'cancel':
            return 'cancelled', self.env._('Dibatalkan di sistem lama')
        if old['state'] == 'rejected':
            return 'cancelled', self.env._('Tidak bisa dipenuhi, menurut sistem lama')
        if old['state'] == 'done':
            return ('quoted', False) if fresh else ('lost', self.env._('Tidak berlanjut menjadi pesanan di sistem lama'))
        return ({'draft': 'new'}.get(old['state'], 'sourcing'), False) if fresh else ('cancelled', self.env._('Tidak diselesaikan di sistem lama'))

    def _load(self, part, items):
        migration, company = part.migration_id, part.migration_id.company_id
        Inquiry, maps = self.env['pi.inquiry'].with_company(company), self._maps(migration, items, partner=(('customer_id',), ()), lead=(('opportunity_id',), ()), user=(('create_uid', 'responded_by_id'), ()), product=((), ('product_id',)))
        rows, kept = [], self.env['clickerp.migration.item']
        for item in items:
            old = item.payload
            state, why = self._state(part, item)
            if inquiry := Inquiry.browse(item.res_id).exists():
                if (item.written or {}).get('state') == inquiry.state:      # belum digarap di sini
                    inquiry.write({'state': state, 'lost_reason': why})
                item._remember(inquiry, ['state'] if (item.written or {}).get('state') == inquiry.state else [])
                continue
            lines = [(0, 0, {'name': (line.get('name') or self.env._('Permintaan')).strip()[:500], 'product_tmpl_id': self.env['product.product'].browse(maps['product'].get(line['product_id'], 0)).product_tmpl_id.id or False, 'qty': 1,
                             'notes': '\n'.join(filter(None, [line['spesification'], self.env._('Kisaran harga: %s', line['price_range']) if line.get('price_range') else ''])) or False}) for line in old['lines']]
            rows.append({'name': old['name'] or '-', 'origin': 'customer', 'partner_id': maps['partner'].get(ref(old.get('customer_id'))) or False, 'lead_id': maps['lead'].get(ref(old.get('opportunity_id'))) or False,
                         'owner_id': maps['user'].get(ref(old.get('create_uid'))) or False, 'note': '\n\n'.join(filter(None, [(old.get('product_description_text') or '').strip(), old['note']])) or False, 'company_id': company.id, 'old_system': True, 'line_ids': lines})
            kept |= item
        for item, inquiry in zip(kept, Inquiry.create(rows)):
            state, why = self._state(part, item)
            inquiry.write({'state': state, 'lost_reason': why, 'owner_id': maps['user'].get(ref(item.payload.get('create_uid'))) or False})
            item._remember(inquiry, ['state'])
        self._dated('pi_inquiry', [(item.payload.get('create_date'), item.res_id) for item in kept])
        Inquiry.browse(kept.mapped('res_id')).invalidate_recordset(['create_date'])

    def _extra(self, part, source):
        sequence = self.env['ir.sequence'].search([('code', '=', 'pi.inquiry')], limit=1)
        self._bump(sequence, [item.payload['name'] for item in self.env['clickerp.migration.item']._find(part.migration_id, 'inquiry')])
        return 0


class ShiftWorker(models.AbstractModel):
    """Pergantian sales di peluang, pesanan, dan faktur, dengan tanggal dan pelaku aslinya."""
    _name = 'clickerp.migration.shift'
    _inherit = 'clickerp.migration.owner'
    _description = 'Migrasi Pergantian Sales di Dokumen'
    _title, _after = 'Pergantian sales di dokumen', {}

    def _reasons(self):
        return {'gone': self.env._('Dokumennya tidak dibawa atau sudah dihapus'), 'same': self.env._('Orangnya tidak berganti')}

    def _watched(self, source):
        fields_there = source.rows('ir.model.fields', [('model', 'in', list(SHIFT)), ('name', 'in', ['user_id', 'invoice_user_id'])], ['model', 'name'])
        return [row['id'] for row in fields_there if SHIFT[row['model']][1] == row['name']]

    def _pull(self, part, source):
        rows = source.rows(self._model, [('id', '>', part.cursor), *self._scope(source)], ['create_date', 'create_uid', 'old_value_integer', 'new_value_integer', 'old_value_char', 'new_value_char', 'mail_message_id'], limit=500, order='id')
        notes = {row['id']: row for row in source.rows('mail.message', [('id', 'in', [ref(row['mail_message_id']) for row in rows])], ['res_id', 'model'])} if rows else {}
        for row in rows:
            note = notes.get(ref(row.pop('mail_message_id')), {})
            row['model'], row['partner'] = note.get('model') or '', note.get('res_id') or 0
        return rows

    def _next(self, part, limit=CHUNK * 5):
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT i.id FROM clickerp_migration_item i LEFT JOIN clickerp_migration_item d ON d.migration_id = i.migration_id AND d.source_id = i.parent_ref
                   AND d.kind = CASE i.payload->>'model' WHEN 'crm.lead' THEN 'lead' WHEN 'sale.order' THEN 'sale' WHEN 'account.move' THEN 'invoice' END
             WHERE i.migration_id = %s AND i.kind = 'shift' AND i.status = 'ready' AND (d.id IS NULL OR d.res_id > 0 OR d.status IN ('skipped', 'failed')) ORDER BY i.id LIMIT %s""", [part.migration_id.id, limit])
        return self.env['clickerp.migration.item'].browse([row[0] for row in self.env.cr.fetchall()])

    def _load(self, part, items):
        Item, History, empty = self.env['clickerp.migration.item'], self.env['clickerp.ownership.history'], self.env._('kosong')
        users = Item._map(part.migration_id, 'user', {ref(item.payload.get(name)) for item in items for name in ('old_value_integer', 'new_value_integer', 'create_uid')})
        here = {model: Item._map(part.migration_id, kind, [item.parent_ref for item in items if item.payload['model'] == model]) for model, (kind, _field) in SHIFT.items()}
        rows, kept = [], Item
        for item in items:
            old = item.payload
            record = self.env[old['model']].browse(here[old['model']].get(item.parent_ref, 0)).exists() if old['model'] in SHIFT else None
            if not record:
                item.write({'status': 'skipped', 'reason': 'gone'})
            elif old['old_value_integer'] == old['new_value_integer']:
                item.write({'status': 'skipped', 'reason': 'same'})
            elif item.res_id:
                item.status = 'loaded'
            else:
                rows.append({'res_model': old['model'], 'res_id': record.id, 'res_name': record.display_name, 'kind': 'owner', 'previous_owner_id': users.get(old['old_value_integer']), 'new_owner_id': users.get(old['new_value_integer']),
                             'summary': f"{old['old_value_char'] or empty} → {old['new_value_char'] or empty}", 'changed_by_user_id': users.get(ref(old.get('create_uid'))), 'changed_at': old['create_date'],
                             'change_reason': self.env._('Dari sistem lama'), 'company_id': part.migration_id.company_id.id})
                kept |= item
        for item, line in zip(kept, History.create(rows)):
            item.write({'status': 'loaded', 'res_id': line.id})


class TalkWorker(models.AbstractModel):
    """Percakapan di dokumen yang masih dikerjakan saja: peluang yang aktif, penawaran yang berlaku, dan pesanan yang belum selesai."""
    _name = 'clickerp.migration.talk'
    _inherit = 'clickerp.migration.trade'
    _description = 'Migrasi Percakapan'
    _title, _model = 'Percakapan di dokumen yang berjalan', 'mail.message'
    _wanted = ('model', 'res_id', 'date', 'body', 'subject', 'author_id', 'email_from', 'message_type', 'create_uid')

    def _reasons(self):
        return {'gone': self.env._('Dokumennya tidak ada'), 'blank': self.env._('Tanpa isi')}

    def _running(self, migration):
        """{model lama: [nomor lama]}"""
        Item = self.env['clickerp.migration.item']
        leads = Item._find(migration, 'lead', ('res_id', '!=', 0))
        active = set(self.env['crm.lead'].search([('id', 'in', leads.mapped('res_id')), ('active', '=', True), ('stage_id.is_won', '=', False)]).ids)
        orders = Item._find(migration, 'sale', ('res_id', '!=', 0))
        open_ones = set(self.env['clickerp.migration.rest']._unfinished(migration, 'sale.order')) | set(self.env['sale.order'].search([('id', 'in', orders.mapped('res_id')), ('state', 'in', ('draft', 'sent')), ('validity_date', '>=', fields.Date.context_today(self))]).ids)
        return {'crm.lead': leads.filtered(lambda item: item.res_id in active).mapped('source_id'), 'sale.order': orders.filtered(lambda item: item.res_id in open_ones).mapped('source_id')}

    def _scope(self, source):
        running = self._running(self.env['clickerp.migration'].browse(self.env.context['migration_id']))
        return [('message_type', 'in', ['comment', 'email']), '|', '&', ('model', '=', 'crm.lead'), ('res_id', 'in', running['crm.lead']), '&', ('model', '=', 'sale.order'), ('res_id', 'in', running['sale.order'])]

    def _domain(self, part, source):
        """Selalu dari awal: dokumen yang baru berjalan membawa percakapan lamanya."""
        return [('id', '>', part.cursor), *self._scope(source)]

    def _shape(self, part, rows):
        return [(number, {**payload, 'body': rules.html_or_empty(payload.get('body'))}, {'parent_ref': payload.get('res_id') or 0}) for number, payload, _extra in super()._shape(part, rows)]

    def _load(self, part, items):
        Item, Message, migration = self.env['clickerp.migration.item'], self.env['mail.message'], part.migration_id
        here = {model: Item._map(migration, kind, [item.parent_ref for item in items if item.payload['model'] == model]) for model, kind in (('crm.lead', 'lead'), ('sale.order', 'sale'))}
        authors = Item._map(migration, 'partner', {ref(item.payload.get('author_id')) for item in items})
        note = self.env.ref('mail.mt_note').id
        for item in items:
            old, record = item.payload, here[item.payload['model']].get(item.parent_ref)
            if item.res_id:
                item.status = 'loaded'
            elif not record:
                item.write({'status': 'skipped', 'reason': 'gone'})
            elif not old.get('body'):
                item.write({'status': 'skipped', 'reason': 'blank'})
            else:
                message = Message.create({'model': old['model'], 'res_id': record, 'body': old['body'], 'subject': old.get('subject') or False, 'date': old['date'], 'author_id': authors.get(ref(old.get('author_id'))) or False,
                                          'email_from': old.get('email_from') or (old.get('author_id') or [0, ''])[1] or False, 'message_type': 'comment' if old['message_type'] == 'comment' else 'email', 'subtype_id': note})
                item.write({'status': 'loaded', 'res_id': message.id})
