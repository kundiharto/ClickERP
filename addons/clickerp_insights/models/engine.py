"""Mesin evaluasi. Dokumen dinilai sekali oleh sistem, lalu rekomendasinya hanya dikirim kepada orang yang boleh membaca dokumen itu dan semua data yang dipakai aturannya."""
import hashlib
import json
import logging
from datetime import date, datetime, timedelta

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.addons.clickerp_ai.models.ai_tools import can_see_cost
from odoo.exceptions import AccessError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
from odoo.tools import format_date
from odoo.tools.misc import format_amount

from ..lib import conditions as cond
from ..lib import registry
from ..lib.guard import system
from .insight import RANK, URGENCY
from .rule import PEOPLE, PLACEHOLDER
from .run import BUSY

_logger = logging.getLogger(__name__)

LIMIT = 3000            # dokumen berjalan per aturan; bila lebih, hasilnya menyebutkannya
EVIDENCE_EVERY = 20     # jam; bukti yang hanya bertambah umur tidak dicatat berulang
EXPIRED_COOLDOWN = 24   # jam; yang kedaluwarsa tidak langsung muncul lagi
URGENCY_RANK = {key: i for i, (key, _label) in enumerate(URGENCY)}


class InsightEngine(models.AbstractModel):
    _name = 'clickerp.insight.engine'
    _description = 'Mesin Rekomendasi'

    # ------------------------------------------------------------------ fakta
    @api.model
    def _as_user(self, records, user):
        """Rekaman yang sama dengan hak baca `user` di semua perusahaannya."""
        return records.with_env(self.env(user=user.id, su=False, context={'allowed_company_ids': user.sudo().company_ids.ids, 'lang': user.sudo().lang, 'tz': user.sudo().tz}))

    @api.model
    def _plain(self, fact, value):
        if isinstance(value, models.BaseModel):
            return value.display_name if value else None
        if isinstance(value, datetime):
            return fields.Datetime.to_string(value)
        if isinstance(value, date):
            return fields.Date.to_string(value)
        return bool(value) if fact.type == 'boolean' else None if value is False or value == '' else value

    @api.model
    def _facts(self, records, codes):
        """{id: {kode: nilai}}. Nilai kosong menjadi None, yaitu tidak diketahui."""
        catalog, out = registry.facts_of(records._name), {rec.id: {} for rec in records}
        for code in codes:
            fact = catalog[code]
            if fact.compute:
                values = fact.compute(records)
                for rec in records:
                    out[rec.id][code] = self._plain(fact, values.get(rec.id))
            else:
                for rec in records:
                    holder, last = registry.walk(rec, fact.path)
                    out[rec.id][code] = self._plain(fact, self._in_company_currency(rec, holder[:1], last) if fact.type == 'money' else holder[:1][last])
        return out

    @api.model
    def _today(self, record):
        """Hari ini menurut jam perusahaan pemilik dokumen, sama dengan yang dipakai data tanggalnya."""
        return ('company_id' in record._fields and record.company_id or self.env.company)._clickerp_local_day()

    @api.model
    def _in_company_currency(self, record, holder, name):
        """Nilai uang disamakan ke mata uang perusahaan supaya ambang aturan berarti sama untuk semua dokumen."""
        field, value = holder._fields[name], holder[name]
        company = 'company_id' in record._fields and record.company_id or self.env.company
        currency = holder[field.get_currency_field(holder)] if field.type == 'monetary' and field.get_currency_field(holder) else None
        return currency._convert(value, company.currency_id, company, company._clickerp_local_day()) if value and currency and currency != company.currency_id else value

    @api.model
    def _fact_visible(self, fact, record, user):
        """Boleh dibaca `user`: kelompok izin, hak modal, dan setiap rekaman yang dilewati."""
        mine = self._as_user(record.sudo(False), user)
        if fact.groups and not any(user.has_group(g) for g in fact.groups) or fact.cost and not can_see_cost(mine.env):
            return False
        if any(m not in mine.env or not mine.env[m].has_access('read') for m in fact.models):
            return False
        for reads in fact.reads:
            related = reads(record.sudo())
            if related and not self._as_user(related.sudo(False), user).has_access('read'):
                return False
        if fact.path:
            holder = mine
            for name in fact.path.split('.'):
                if not holder.has_access('read') or not holder._has_field_access(holder._fields[name], 'read'):
                    return False
                if holder._fields[name].relational:
                    holder = holder.sudo()[name].sudo(False)[:1]
        return True

    @api.model
    def _display(self, fact, value, record):
        _ = self.env._
        if value is None:
            return _('tidak ada data')
        if fact.type == 'money':
            company = 'company_id' in record._fields and record.company_id or self.env.company
            return format_amount(self.env, value, company.currency_id)
        if fact.type == 'days':
            return _('%s hari', round(value))
        if fact.type == 'percent':
            return '%s%%' % round(value)
        if fact.type == 'number':
            return ('%g' % round(value, 2)).replace('.', ',')
        if fact.type == 'boolean':
            return _('ya') if value else _('tidak')
        if fact.type == 'selection':
            return dict(self.env['clickerp.insight.rule']._options(fact)).get(value, value)
        if fact.type == 'date':
            return format_date(self.env, value[:10], lang_code='id_ID', date_format='d MMM y')
        return str(value)

    @api.model
    def _evidence(self, record, codes, values):
        """Data pendukung yang bisa ditelusuri ke rekaman sumbernya."""
        catalog, out = registry.facts_of(record._name), []
        for code in codes:
            fact = catalog[code]
            source = fact.source(record) if fact.source else registry.walk(record, fact.path)[0][:1] if fact.path else record
            source = source[:1] if source else record
            out.append({'fact': code, 'label': fact.label, 'value': values.get(code), 'display': self._display(fact, values.get(code), record), 'kind': fact.kind,
                        'detail': (fact.detail(record) if fact.detail and values.get(code) is not None else '') or '', 'source': {'model': source._name, 'id': source.id, 'name': registry.name_of(source)}})
        return out

    @api.model
    def _render(self, text, evidence, record):
        shown = {e['fact']: e['display'] for e in evidence}
        return PLACEHOLDER.sub(lambda m: registry.name_of(record) if m[1] == 'name' else shown.get(m[1], '?'), text or '')

    # ------------------------------------------------------------------ penerima
    @api.model
    def _managers(self, user):
        """Atasan langsung. Diisi `clickerp_roles` dari struktur karyawan."""
        return self.env['res.users']

    @api.model
    def _away(self, user):
        return False

    @api.model
    def _stand_ins(self, user):
        """Yang menggantikan saat `user` berhalangan. Diisi `clickerp_roles`."""
        return self.env['res.users']

    @api.model
    def _people(self, record, kind):
        subject = registry.SUBJECTS[record._name]
        resolve = subject.people.get(kind.replace('_manager', ''))
        users = resolve(record.sudo()) if resolve else None
        users = (users or self.env['res.users']).sudo().filtered(lambda u: u.active and not u.share and not u._is_superuser())
        return self.env['res.users'].sudo().union(*(self._managers(u) for u in users)) if kind.endswith('_manager') else users

    @api.model
    def _recipients(self, definition, record, memo=None):
        """[(pengguna, baris penerima, sebagai)]. Satu orang hanya menerima satu; baris yang lebih atas menang. `memo`: pengganti tiap orang, supaya tidak dicari ulang untuk setiap dokumen."""
        out, seen, labels, memo = [], set(), dict(PEOPLE), {} if memo is None else memo
        for line in definition['audiences']:
            if line['kind'] == 'group':
                group = self.env['res.groups'].sudo().browse(line['group']).exists()
                users = group.all_user_ids.filtered(lambda u: u.active and not u.share and not u._is_superuser())
                label = group.full_name or ''
            elif line['kind'] == 'user':
                users, label = self.env['res.users'].sudo().browse(line['user']).exists().filtered('active'), labels['user']
            else:
                users, label = self._people(record, line['kind']), labels[line['kind']]
            for user in users:
                if user.id not in seen:
                    seen.add(user.id)
                    out.append((user, line, label))
            for user in users:
                if user.id not in memo:
                    memo[user.id] = self._stand_ins(user)
                for other in memo[user.id]:
                    if other.id not in seen:
                        seen.add(other.id)
                        out.append((other, line, self.env._('Pengganti %s yang sedang berhalangan', user.name)))
        return out

    @api.model
    def _may_receive(self, user, record, codes):
        mine = self._as_user(record.sudo(False), user)
        if 'company_id' in record._fields and record.sudo().company_id and record.sudo().company_id not in user.sudo().company_ids:
            return False
        catalog = registry.facts_of(record._name)
        return mine.has_access('read') and all(self._fact_visible(catalog[c], record, user) for c in codes)

    # ------------------------------------------------------------------ prioritas
    @api.model
    def _weigh(self, severity, due, today):
        """→ (prioritas, kemendesakan, urutan). Tabelnya tetap dan dijelaskan di dokumentasi, bukan skor tersembunyi."""
        if due:
            gap = (fields.Date.to_date(due[:10]) - today).days
            urgency = 'now' if gap <= 0 else 'soon' if gap <= 3 else 'week' if gap <= 7 else 'later'
        else:
            urgency = {'critical': 'soon', 'warning': 'week'}.get(severity, 'later')
        points = {'critical': 2, 'warning': 1, 'info': 0}[severity] + {'now': 2, 'soon': 1}.get(urgency, 0)
        priority = 'urgent' if points >= 4 else 'high' if points == 3 or severity == 'critical' else 'normal' if points == 2 or severity == 'warning' else 'low'
        return priority, urgency, RANK[priority] * 10 + URGENCY_RANK[urgency]

    # ------------------------------------------------------------------ evaluasi
    @api.model
    def _base(self, subject):
        """`subject`: registry.Subject atau registry.Scope."""
        return subject.base(self.env) if callable(subject.base) else subject.base

    @api.model
    def _verdicts(self, definition, records):
        """[(dokumen, memenuhi, nilai, syarat terbukti)]"""
        catalog = registry.facts_of(records._name)
        types, codes, out = {c: f.type for c, f in catalog.items()}, definition['facts'], []
        for start in range(0, len(records), 200):
            batch = records[start:start + 200].with_context(insight_memo={})
            values = self._facts(batch, codes)
            for rec in batch:
                ok, proven = cond.evaluate(definition['conditions'], types, values[rec.id], self._today(rec))
                out.append((rec, ok, values[rec.id], proven))
        return out

    @api.model
    def _simulate(self, rule, limit=LIMIT):
        """[(dokumen, memenuhi, nilai)] dengan hak pengelola: data yang tidak boleh ia lihat dianggap tidak diketahui."""
        definition, user = rule._definition(), self.env.user
        subject = registry.reach(rule.subject, definition['facts'])
        catalog = registry.facts_of(rule.subject)
        types = {c: f.type for c, f in catalog.items()}
        records = self.env[rule.subject].search(self._base(subject), limit=limit)
        out = []
        for rec, _ok, values, _p in self._verdicts(definition, records.sudo()):
            values = {c: v if self._fact_visible(catalog[c], rec, user) else None for c, v in values.items()}
            out.append((rec, cond.evaluate(definition['conditions'], types, values, self._today(rec))[0], values))
        return out

    @api.model
    def _in_force(self, definition):
        today = fields.Date.to_string(self.env.company._clickerp_local_day())
        return (not definition.get('date_from') or definition['date_from'] <= today) and (not definition.get('date_to') or today <= definition['date_to'])

    @api.model
    def _evaluate(self, rule, records=None):
        """Nilai satu aturan. Tanpa `records`: semua dokumen berjalan ditambah yang masih punya rekomendasi aktif. → jumlah dokumen yang memenuhi."""
        rule = rule.sudo()
        version, Insight = rule.current_version_id, self.env['clickerp.insight'].sudo()
        definition = version.definition
        subject = registry.SUBJECTS.get(definition['subject'])
        if not subject or subject.model not in self.env:
            return 0
        subject = registry.reach(subject.model, definition['facts'])
        Insight.search([('rule_id', '=', rule.id), *([] if records is None else [('res_id', 'in', records.ids)])])._finish_screens()
        Model, base, full = self.env[subject.model].sudo(), self._base(subject), records is None
        if full:
            records = Model.search(base, limit=LIMIT + 1, order='id desc')
            rule_note = self.env._(' Hanya %s dokumen terbaru yang diperiksa.', LIMIT) if len(records) > LIMIT else ''
            records = records[:LIMIT]
        live = Insight.search([('rule_id', '=', rule.id), ('res_model', '=', subject.model), *([] if full else [('res_id', 'in', records.ids)])])
        gone = live.filtered(lambda i: not Model.browse(i.res_id).exists())
        acted = gone.filtered('acted_at')
        acted._move('resolved', self.env._('Sudah ditindaklanjuti'))        # sebagian dokumen memang dibersihkan sistem sesudah diproses
        (gone - acted)._move('resolved', self.env._('Dokumennya sudah dihapus'))
        live -= gone
        records = (records.sudo() | Model.browse(live.mapped('res_id'))).exists()
        scope = records.filtered_domain(base)
        if rule.company_id and 'company_id' in Model._fields:
            scope = scope.filtered(lambda r: r.company_id == rule.company_id)
        self.env['clickerp.insight.process']._observe(scope)
        matches = [v for v in self._verdicts(definition, scope) if v[1]] if self._in_force(definition) else []
        rows = {}
        for row in live:
            rows.setdefault(row.res_id, {})[row.user_id.id] = row
        plans = []
        for record, _ok, values, proven in matches:
            due = values.get(definition.get('due_fact') or '')
            amount = values.get(subject.amount) if subject.amount in values else self._facts(record, [subject.amount])[record.id][subject.amount] if subject.amount else 0
            plans.append((self._weigh(definition['severity'], due, self._today(record)), -(amount or 0), record, values, proven, due))
        plans.sort(key=lambda p: (p[0][2], p[1], p[2].id))
        load = {user.id: count for user, count in Insight._read_group([('rule_id', '=', rule.id), ('state', '!=', 'actioned')], ['user_id'], ['__count'])}
        memo = {}
        for weight, amount, record, values, proven, due in plans:
            kept = self._deliver(rule, version, record, values, proven, weight, due, -amount, rows.pop(record.id, {}), load, memo)
            kept._move('expired', self.env._('Penerimanya bukan lagi orang ini'))
        for left in rows.values():
            for row in left.values():
                row._move('resolved', self.env._('Kondisinya sudah tidak ada') if self._in_force(definition) else self.env._('Masa berlaku aturan berakhir'))
        if full:
            system(rule).write({'last_run_at': fields.Datetime.now(), 'last_result': self.env._('%(m)s dari %(n)s dokumen memenuhi syarat.', m=len(matches), n=len(scope)) + rule_note})
        return len(matches)

    @api.model
    def _deliver(self, rule, version, record, values, proven, weight, due, amount, rows, load, memo=None):
        """Buat atau perbarui satu baris per penerima. → baris lama yang penerimanya tidak lagi berhak."""
        definition, Insight, now = version.definition, self.env['clickerp.insight'].sudo(), fields.Datetime.now()
        left, evidence, fingerprint = dict(rows), None, None
        key = ':'.join(map(str, ('rule', rule.id, record._name, record.id, *(values.get(c) for c in definition['facts'] if registry.facts_of(record._name)[c].renews))))
        actions = {a.code: a.id for a in self.env['clickerp.insight.action'].sudo().search([])}
        for user, line, label in self._recipients(definition, record, memo):
            if user.id not in left and load.get(user.id, 0) >= definition['max_per_user']:
                continue        # jatahnya penuh; hak bacanya tidak perlu diperiksa
            if not self._may_receive(user, record, definition['facts']):
                continue
            row = left.pop(user.id, None)
            if not row and not self._may_create(rule, definition, user, record, key, weight, load):
                continue
            if evidence is None:
                evidence = self._evidence(record, definition['facts'], values)
                proof = [i['fact'] for i in proven]
                for item in evidence:
                    item['proof'] = item['fact'] in proof
                stable = {e['fact']: e['value'] for e in evidence if registry.facts_of(record._name)[e['fact']].type != 'days'}
                fingerprint = hashlib.sha256(json.dumps([version.id, stable, weight[0]], sort_keys=True, default=str).encode()).hexdigest()[:16]
            cause, cause_kind = self._cause(definition, record, evidence, user)
            text = {k: self._render(definition.get(k) or '', evidence, record) for k in ('title', 'body', 'impact', 'expected')}
            responsible = self._people(record, 'owner')[:1]
            vals = {
                'title': text['title'], 'body': text['body'], 'impact': text['impact'], 'expected': text['expected'], 'cause': cause, 'cause_kind': cause_kind, 'severity': definition['severity'], 'code': rule.code,
                'rule_id': rule.id, 'version_id': version.id, 'domain_id': rule.domain_id.id, 'company_id': record.company_id.id if 'company_id' in record._fields else False,
                'res_model': record._name, 'res_id': record.id, 'res_name': registry.name_of(record), 'domain': [('id', '=', record.id)], 'count': 1, 'amount': amount, 'evidence': evidence,
                'audience': label, 'guidance': self._render(line['guidance'], evidence, record), 'priority': weight[0], 'urgency': weight[1], 'rank': weight[2], 'checked_at': now,
                'due_at': fields.Datetime.to_datetime(due) if due else False, 'responsible_id': responsible.id, 'action_id': actions.get(line['action']), 'workflow': line['workflow'],
                'alternative_ids': [(6, 0, [actions[c] for c in line['alternatives'] if c in actions])], 'correlation': self._correlation(record),
                'prompt': self.env._('Jelaskan rekomendasi “%(t)s” pada %(d)s %(n)s, dan langkah yang sebaiknya saya ambil.', t=text['title'], d=registry.reach(record._name, definition['facts']).label.lower(), n=registry.name_of(record))}
            if row:
                self._refresh_row(row, {**vals, 'dedup_key': key}, weight, fingerprint, definition)
                continue
            try:
                with self.env.cr.savepoint():
                    row = Insight.create({**vals, 'user_id': user.id, 'dedup_key': key, 'expires_at': now + timedelta(days=definition['expire_days'])})
            except UniqueViolation:
                continue    # proses lain baru saja membuatnya
            self.env['clickerp.insight.log']._add(row, 'evidence', self.env._('Ditemukan: %s', self._proof_text(evidence)), {'fingerprint': fingerprint, 'evidence': evidence, 'version': version.number})
            load[user.id] = load.get(user.id, 0) + 1
        return Insight.browse([row.id for row in left.values()])

    @api.model
    def _proof_text(self, evidence):
        return '; '.join(f"{e['label']}: {e['display']}" for e in evidence if e.get('proof')) or '; '.join(f"{e['label']}: {e['display']}" for e in evidence[:3])

    @api.model
    def _refresh_row(self, row, vals, weight, fingerprint, definition):
        """Perbarui isi. Status pilihan pengguna dihormati, kecuali masalahnya bertambah berat atau tindakannya tidak menyelesaikan apa pun."""
        now, _ = fields.Datetime.now(), self.env._
        worse = weight[2] < row.rank
        if row.dedup_key != vals['dedup_key']:
            row._move('new', _('Datanya berubah lagi'), snooze_until=False)
        elif row.state == 'snoozed' and worse:
            row._move('new', _('Bertambah mendesak saat ditunda'), snooze_until=False)
        elif row.state == 'actioned' and row.acted_at and row.acted_at < now - timedelta(hours=max(definition['cooldown_hours'], 1)) and not self._waiting(row):
            row._move('new', _('Sudah ditindaklanjuti, tetapi kondisinya belum berubah'))
        Log = self.env['clickerp.insight.log']
        last = Log.sudo().search([('insight_id', '=', row.id), ('kind', '=', 'evidence')], limit=1)
        if not last or (last.data or {}).get('fingerprint') != fingerprint and (worse or last.at < now - timedelta(hours=EVIDENCE_EVERY) or (last.data or {}).get('version') != row.version_id.browse(vals['version_id']).number):
            Log._add(row, 'evidence', _('Bukti diperbarui: %s', self._proof_text(vals['evidence'])), {'fingerprint': fingerprint, 'evidence': vals['evidence'], 'version': row.version_id.browse(vals['version_id']).number})
        row.write(vals)

    @api.model
    def _waiting(self, row):
        return any(run.state in BUSY for run in row.run_ids)

    @api.model
    def _may_create(self, rule, definition, user, record, key, weight, load):
        """Redam, jeda, dan batas per orang."""
        if load.get(user.id, 0) >= definition['max_per_user']:
            return False
        Insight, now = self.env['clickerp.insight'].sudo(), fields.Datetime.now()
        if definition.get('suppress') and Insight.search_count([('user_id', '=', user.id), ('res_model', '=', record._name), ('res_id', '=', record.id), ('code', 'in', definition['suppress'])], limit=1):
            return False
        last = Insight.with_context(active_test=False).search([('user_id', '=', user.id), ('dedup_key', '=', key), ('active', '=', False)], order='closed_at desc, id desc', limit=1)
        if not last or not last.closed_at:
            return True
        if last.state == 'dismissed':
            return last.closed_at < now - timedelta(days=definition['dismiss_days']) or weight[2] // 10 < last.rank // 10
        return last.closed_at < now - timedelta(hours=max(definition['cooldown_hours'], EXPIRED_COOLDOWN) if last.state == 'expired' else definition['cooldown_hours'])

    @api.model
    def _cause(self, definition, record, evidence, user):
        if definition.get('cause'):
            used = set(PLACEHOLDER.findall(definition['cause']))
            certain = all(e['kind'] == 'fact' for e in evidence if e['fact'] in used) and used - {'name'}
            return self._render(definition['cause'], evidence, record), 'fact' if certain else 'inference'
        text = self.env['clickerp.insight.context']._blocker_text(self._as_user(record.sudo(False), user))
        return (text, 'inference') if text else (False, False)

    @api.model
    def _correlation(self, record):
        return record._work_correlation() if hasattr(record, '_work_correlation') else f'{record._name}:{record.id}'

    # ------------------------------------------------------------------ pemicu
    @api.model
    def _rules_for(self, model, code):
        rules = self.env['clickerp.insight.rule'].sudo().search([('state', '=', 'active'), ('kind', '=', 'custom'), ('current_version_id', '!=', False), ('subject', '=', model)])
        return rules.filtered(lambda r: r.current_version_id.definition['trigger'] != 'schedule' and (not r.current_version_id.definition.get('event_codes') or code in r.current_version_id.definition['event_codes']))

    @api.model
    def _evaluate_document(self, model, res_id, code):
        """Satu dokumen berubah: nilai ulang aturan yang menyangkutnya. Galat diteruskan agar antrean mencoba lagi."""
        if model not in registry.SUBJECTS or model not in self.env:
            return
        record = self.env[model].sudo().browse(res_id)
        for rule in self._rules_for(model, code):
            self._evaluate(rule, record)

    @api.model
    def _recheck(self, rows):
        """Nilai ulang rekomendasi tertentu. Yang kondisinya hilang langsung selesai."""
        groups = {}
        for row in rows.filtered(lambda i: i.active and i.res_id and i.rule_id.state == 'active' and i.rule_id.current_version_id):
            groups.setdefault((row.rule_id, row.res_model), set()).add(row.res_id)
        for (rule, model), ids in groups.items():
            self._evaluate(rule, self.env[model].sudo().browse(sorted(ids)))

    @api.model
    def _cron_run(self):
        """Aturan yang jatuh giliran. Satu aturan yang gagal tidak menghentikan yang lain dan dicoba lagi pada giliran cron berikutnya."""
        now = fields.Datetime.now()
        self.env['clickerp.insight']._wake_and_expire()
        rules = self.env['clickerp.insight.rule'].sudo().search([('state', '=', 'active'), ('kind', '=', 'custom'), ('current_version_id', '!=', False)])
        for rule in rules:
            definition = rule.current_version_id.definition
            if definition['trigger'] == 'event' and rule.last_run_at or rule.last_run_at and rule.last_run_at > now - timedelta(hours=definition['schedule_hours'], minutes=-1):
                continue    # aturan peristiwa tetap dinilai sekali saat baru diaktifkan, untuk dokumen yang sudah ada
            try:
                with self.env.cr.savepoint():
                    self._evaluate(rule)
            except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
                raise
            except Exception as error:  # pylint: disable=broad-except
                _logger.exception('Aturan %s gagal dinilai', rule.code)
                system(rule).last_result = self.env._('Gagal diperiksa, akan dicoba lagi: %s', str(error)[:150])

    # ------------------------------------------------------------------ hak melihat milik orang lain
    @api.model
    def _scopes(self, user):
        """{cakupan: pengguna yang rekomendasinya boleh diminta}. `None` berarti semua orang. Tim dan departemen diisi `clickerp_roles`."""
        out = {'mine': user}
        if user.has_group('clickerp_insights.group_insight_org'):
            out['organization'] = None
        return out

    @api.model
    def _visible_rows(self, rows, viewer):
        """Milik sendiri selalu terlihat. Milik orang lain hanya bila dokumen dan semua datanya boleh dibaca penonton; ringkasan orang lain tidak pernah."""
        out, memo = rows.browse(), {}
        for row in rows:
            if row.user_id == viewer:
                out |= row
                continue
            if not row.res_id or row.res_model not in registry.SUBJECTS or row.res_model not in self.env or not row.version_id:
                continue
            key = (row.res_model, row.res_id, row.version_id.id)
            if key not in memo:
                record = self.env[row.res_model].sudo().browse(row.res_id).exists()
                known = registry.facts_of(row.res_model)
                codes = row.version_id.definition['facts']
                memo[key] = bool(record) and all(c in known for c in codes) and self._may_receive(viewer, record, codes)
            if memo[key]:
                out |= row
        return out

    @api.model
    def _check_row(self, insight_id):
        """Baris yang boleh dilihat pengguna ini, atau AccessError. Pesannya sama untuk yang tidak ada dan yang tidak boleh dilihat."""
        user = self.env.user
        row = self.env['clickerp.insight'].sudo().with_context(active_test=False).browse(int(insight_id)).exists()
        if row and row.user_id != user:
            allowed = any(users is None or row.user_id in users for users in self.sudo()._scopes(user).values())
            row = self.sudo()._visible_rows(row, user) if allowed else row.browse()
        if not row or row.user_id == user and row.company_id and row.company_id not in user.sudo().company_ids:
            raise AccessError(self.env._('Rekomendasi ini tidak ada atau bukan untuk Anda.'))
        return row
