"""Kait di dasar semua model. Yang tidak ada di daftar hanya melewati satu pencarian di memori.

Beberapa penyimpanan dalam satu transaksi digabung: yang dicatat nilai sebelum yang pertama dan nilai sesudah yang terakhir, tepat sebelum commit."""
import re
from collections import Counter

from odoo import api, models
from odoo.http import request
from odoo.tools import format_date, format_datetime, formatLang, html2plaintext

HIDDEN = '•••'
SECRET = re.compile(r'secret|password|passwd|token|api_?key|private|credential|sandi|signing|[._]key$', re.I)
KEY = 'clickerp_change_log'
# Tombol di dokumen ini ikut menulis harga atau pemasok sebagai akibat, bukan karena orang mengubahnya
FEATURES = ('stock.', 'mrp.', 'purchase.', 'sale.', 'account.', 'repair.', 'clickerp.landed', 'clickerp.barcode', 'clickerp.quality', 'clickerp.packing')
DIRECT = {'create', 'write', 'unlink', 'web_save', 'web_save_multi', 'web_save_offline', 'copy', 'load', 'name_create'}
SKIP_PARAMS = ('clickerp_insights.last_refresh.', 'clickerp_change_log.')
LAST_WORDS = ('partner_id', 'state', 'date', 'date_order', 'invoice_date', 'scheduled_date', 'amount_total', 'amount', 'user_id', 'origin', 'ref')
RELATED = ('many2one', 'one2many', 'many2many')


class Base(models.AbstractModel):
    _inherit = 'base'

    def _change_rule(self, kind):
        if self._abstract or self._transient or not self.env.registry.ready:
            return None
        rule = self.env['clickerp.change.rule']._watched()['rules'].get(self._name)
        return rule if rule and rule[kind] and (not rule['people'] or self._change_by_person()) else None

    def _change_by_person(self):
        """Ada orang yang meminta, dan bukan sekadar akibat dari tombol di dokumen lain."""
        if not request:
            return not self.env.su
        params = request.params or {}
        root, method = str(params.get('model') or ''), params.get('method')
        return method in DIRECT or not root.startswith(FEATURES) or root.split('.')[0] == self._name.split('.')[0]

    # ------------------------------------------------------------------ nilai yang terbaca orang
    def _change_read(self, name):
        """(pembanding, tampilan). Relasi dibandingkan menurut ID, karena dua orang bisa bernama sama."""
        field = self._fields[name]
        if field.type in ('one2many', 'many2many'):
            records = self[name]
            names = dict(zip(records.ids, records.mapped('display_name'))) if len(records) == len(set(records.mapped('display_name'))) else {r.id: f'{r.display_name} #{r.id}' for r in records}
            return frozenset(names), names
        shown = self._change_value(name)
        return (self[name].id, shown) if field.type == 'many2one' else (shown, shown)

    def _change_value(self, name):
        field, value = self._fields[name], self[name]
        if field.type == 'boolean':
            return self.env._('ya') if value else self.env._('tidak')
        if not value and field.type not in ('integer', 'float', 'monetary'):
            return ''
        if field.type in RELATED:
            return value.display_name if field.type == 'many2one' else ', '.join(sorted(value.mapped('display_name')))
        if field.type == 'selection':
            return dict(field._description_selection(self.env)).get(value, str(value))
        if field.type == 'monetary':
            return formatLang(self.env, value, currency_obj=self[field.get_currency_field(self)])
        if field.type == 'float':
            return f'{value:,.6f}'.rstrip('0').rstrip('.').translate(str.maketrans(',.', '.,'))
        if field.type == 'date':
            return format_date(self.env, value)
        if field.type == 'datetime':
            return format_datetime(self.env, value)
        return html2plaintext(value) if field.type == 'html' else '…' if field.type in ('binary', 'image') else str(value)

    def _change_masked(self, rule, name):
        if name in rule['masked'] or SECRET.search(name):
            return True
        if self._name == 'ir.config_parameter':
            return name == 'value' and bool(SECRET.search(self.key or ''))
        return self._name == 'res.partner.bank' and name in ('account_number', 'holder_name') and self._change_of_staff()

    def _change_of_staff(self):
        """Dokumen atau rekening milik karyawan: isinya data pribadi."""
        if self._name == 'res.partner.bank' and 'bank_account_ids' in (self.env['hr.employee']._fields if 'hr.employee' in self.env else ()) \
                and self.env['hr.employee'].sudo().with_context(active_test=False).search_count([('bank_account_ids', 'in', self.ids)], limit=1):
            return True
        if 'is_staff_entry' in self._fields and self.is_staff_entry:
            return True
        return 'partner_id' in self._fields and 'is_staff_contact' in self.env['res.partner']._fields and self._fields['partner_id'].comodel_name == 'res.partner' and bool(self.partner_id.is_staff_contact)

    def _change_document(self):
        if self._name == 'res.partner.bank' and self._change_of_staff():
            return ' · '.join(filter(None, [self.partner_id.name, self.bank_name]))
        return self.display_name

    def _change_ignored(self):
        return self._name == 'ir.config_parameter' and (self.key or '').startswith(SKIP_PARAMS)

    def _change_company(self):
        company = self.company_id if 'company_id' in self._fields and self._fields['company_id'].comodel_name == 'res.company' else None
        return company[:1].id if company else self.id if self._name == 'res.company' else self.env.company.id

    def _change_label(self, name):
        return self._fields[name]._description_string(self.env) or name

    # ------------------------------------------------------------------ kait
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if records and self._change_rule('create'):
            pending = self._change_pending()
            for record in records:
                pending.setdefault((self._name, record.id, self.env.uid), {'action': 'create', 'old': {}})
        return records

    def write(self, vals):
        rule = self and self._change_rule('write')
        names = [name for name in rule['fields'] if name in vals] if rule else ()
        if names:
            pending, company = self._change_pending(), self.env.company.id
            for record in self.sudo().with_context(active_test=False):
                if not record.id or (record._change_ignored() and 'key' not in names):
                    continue
                entry = pending.setdefault((self._name, record.id, self.env.uid), {'action': 'write', 'old': {}})
                if entry['action'] != 'write':
                    continue
                for name in names:
                    slot = (name, company if record._fields[name].company_dependent else 0)
                    if slot not in entry['old']:
                        # Rahasia tidak pernah dibaca; cukup diketahui bahwa isinya ditulis
                        entry['old'][slot] = None if SECRET.search(name) else record._change_read(name)
        return super().write(vals)

    def unlink(self):
        rule = self and self._change_rule('delete')
        children = self and not self._abstract and not self._transient and self.env.registry.ready and self.env['clickerp.change.rule']._watched()['children'].get(self._name)
        if rule:
            self._change_record_deleted(rule)
        for model, name in children or ():      # dilenyapkan database bersama induknya, tanpa melewati kait ini
            found = self.env[model].sudo().with_context(active_test=False).search([(name, 'in', self.ids)]) if model != self._name else None
            if found:
                found.with_user(self.env.uid)._change_record_deleted(self.env['clickerp.change.rule']._watched()['rules'][model])
        return super().unlink()

    def _change_record_deleted(self, rule):
        rows, pending = [], self.env.cr.precommit.data.get(KEY, {})
        for record in self.sudo().with_context(active_test=False).exists():
            if record._change_ignored():
                continue
            fresh = pending.pop((self._name, record.id, self.env.uid), None)
            if not (fresh and fresh['action'] == 'create'):       # dibuat dan dihapus dalam satu langkah tidak pernah tersimpan
                rows.append(record._change_deleted(rule))
        if rows:
            self.env['clickerp.change.log']._record('delete', self._name, rows)

    def _change_deleted(self, rule):
        """Isi terakhirnya, supaya masih terbaca setelah datanya tidak ada."""
        staff = self._change_of_staff()
        details = []
        for name in rule['fields'] or [name for name in LAST_WORDS if name in self._fields]:
            private = staff and name in ('partner_id', 'amount', 'amount_total', 'ref')
            value = HIDDEN if private or self._change_masked(rule, name) else self._change_value(name)
            if value:
                details.append({'field': self._change_label(name), 'old': value, 'new': ''})
        return {'res_id': self.id, 'document': self._change_document(), 'summary': self._change_text(details, deleted=True), 'details': details, 'company': self._change_company()}

    @api.model
    def _change_text(self, details, deleted=False):
        parts = []
        for row in details:
            if row.get('added') or row.get('removed'):
                parts.append(f"{row['field']}: " + ' '.join(filter(None, [row.get('added') and '+' + ', +'.join(row['added']), row.get('removed') and '−' + ', −'.join(row['removed'])])))
            else:
                parts.append(f"{row['field']}: {row['old']}" if deleted else f"{row['field']}: {row['old'] or '-'} → {row['new'] or '-'}")
        return '; '.join(parts)

    def _change_pending(self):
        data = self.env.cr.precommit.data
        if KEY not in data:
            data[KEY] = {}
            self.env.cr.precommit.add(self.env['clickerp.change.log'].with_context({'lang': self.env.lang, 'allowed_company_ids': self.env.companies.ids})._flush_pending)
        return data[KEY]

    def export_data(self, fields_to_export):
        result = super().export_data(fields_to_export)
        if self and not self._transient and self.env.registry.ready:
            names = ', '.join(str(name) for name in fields_to_export)
            self.env['clickerp.change.log']._record('export', self._name, [{
                'document': self.env._('%(n)s baris %(what)s', n=len(self), what=self.env['ir.model'].sudo()._get(self._name).name), 'summary': self.env._('Kolom: %s', names),
                'details': [{'field': self.env._('ID data'), 'old': '', 'new': ', '.join(map(str, self.ids[:500]))}]}])
        return result


class ChangeLog(models.Model):
    _inherit = 'clickerp.change.log'

    def _flush_pending(self):
        """Tepat sebelum commit: bandingkan dengan keadaan sekarang, lalu catat yang benar-benar berbeda."""
        pending = self.env.cr.precommit.data.pop(KEY, {})
        groups, rules = {}, self.env['clickerp.change.rule'].sudo()._watched()['rules']
        for (model, res_id, uid), entry in pending.items():
            groups.setdefault((model, uid, entry['action']), {})[res_id] = entry
        for (model, uid, action), entries in groups.items():
            rule = rules.get(model)
            if not rule or model not in self.env:
                continue
            uid = uid or api.SUPERUSER_ID
            Model, rows = self.env[model].with_user(uid).sudo().with_context(active_test=False), []
            for record in Model.browse(list(entries)).exists():
                old = entries[record.id]['old']
                if record._change_ignored() and ('key', 0) not in old:
                    continue
                slots = old if action == 'write' else [(name, 0) for name in rule['fields'] if name in record._fields]
                details = list(filter(None, (record._change_detail(rule, action, slot, old.get(slot)) for slot in slots)))
                if details or action == 'create':
                    rows.append({'res_id': record.id, 'document': record._change_document(), 'summary': record._change_text(details), 'details': details, 'company': record._change_company()})
            if rows:
                self.with_user(uid)._record(action, model, rows)


class BaseDetail(models.AbstractModel):
    _inherit = 'base'

    def _change_detail(self, rule, action, slot, before):
        """Satu baris rincian, atau None bila isinya tidak berubah."""
        name, company = slot
        record = self.with_company(company) if company else self
        label = record._change_label(name) + (f" ({record.env['res.company'].sudo().browse(company).name})" if company and len(self.env.companies) > 1 else '')
        if SECRET.search(name):
            return {'field': label, 'old': HIDDEN, 'new': HIDDEN} if action == 'write' else None
        now, shown = record._change_read(name)
        many = isinstance(now, frozenset)
        if action == 'create':
            if not now or (record._fields[name].type == 'boolean' and not record[name]):
                return None
            before = (frozenset(), {}) if many else ('', '')
        elif before[0] == now:
            return None
        if record._change_masked(rule, name):
            return {'field': label, 'old': HIDDEN if before[1] else '', 'new': HIDDEN if shown else ''}
        if not many:
            return {'field': label, 'old': before[1], 'new': shown}
        return {'field': label, 'old': ', '.join(sorted(before[1].values())), 'new': ', '.join(sorted(shown.values())),
                'added': sorted(shown[i] for i in now - before[0]), 'removed': sorted(before[1][i] for i in before[0] - now)}
