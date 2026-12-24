"""API layar Insights. Semua angka dihitung dari baris yang boleh dilihat pengguna; tidak ada angka contoh."""
from datetime import timedelta
from statistics import median

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..lib import registry
from .insight import CLOSED, PRIORITY, SHOWN, STATES, URGENCY
from .run import BUSY, DRAFT, OPEN
from .run import STATES as RUN_STATES

PAGE = 30
SUMMARY = 10    # dokumen yang ditampilkan langsung di dalam ringkasan
FRESH = 10      # menit; bukti yang lebih tua diperiksa ulang saat rekomendasinya dibuka
RECENT = 24     # jam; tindakan yang baru berhasil tidak ditawarkan lagi
SCAN = 1500     # baris yang diperiksa haknya per permintaan
SCOPES = [('mine', 'Milik saya'), ('team', 'Tim saya'), ('department', 'Departemen saya'), ('organization', 'Organisasi')]


class InsightWorkspace(models.AbstractModel):
    _name = 'clickerp.insight.workspace'
    _description = 'Layar Insights'

    @api.model
    def _rows(self, params, history=False, everything=False):
        """→ (baris yang lolos hak dan saringan, terpotong). Cakupan yang tidak diizinkan ditolak, bukan dikecilkan diam-diam."""
        user, engine = self.env.user, self.env['clickerp.insight.engine'].sudo()
        scope, scopes = params.get('scope') or 'mine', engine._scopes(user)
        if scope not in scopes:
            raise AccessError(self.env._('Anda tidak berhak melihat rekomendasi pada cakupan ini.'))
        domain = [] if scopes[scope] is None else [('user_id', 'in', scopes[scope].ids)]
        companies = self.env.companies.ids
        domain += ['|', ('company_id', '=', False), ('company_id', 'in', companies)]
        if scope != 'mine':
            domain += [('res_id', '!=', False)]
        for key, field, allowed in (('priority', 'priority', dict(PRIORITY)), ('state', 'state', dict(STATES)), ('urgency', 'urgency', dict(URGENCY))):
            if params.get(key) in allowed:
                domain.append((field, '=', params[key]))
        if params.get('domain'):
            domain.append(('domain_id.code', '=', str(params['domain'])))
        if isinstance(params.get('rule_id'), int):
            domain.append(('rule_id', '=', params['rule_id']))
        if isinstance(params.get('search'), str) and params['search'].strip():
            text = params['search'].strip()[:80]
            domain += ['|', ('title', 'ilike', text), ('res_name', 'ilike', text)]
        if not everything and params.get('state') not in dict(STATES):
            domain.append(('active', '=', False) if history else ('state', 'in', SHOWN))
        Insight = self.env['clickerp.insight'].sudo().with_context(active_test=False)
        rows = Insight.search(domain, limit=SCAN + 1, order='closed_at desc, id desc' if history else 'rank, amount desc, id')
        cut = len(rows) > SCAN
        rows = engine._visible_rows(rows[:SCAN], user)
        return rows if history or everything else rows.with_env(self.env)._uncovered().sudo(), cut

    @api.model
    def _item(self, row):
        mine = row.user_id == self.env.user      # dugaan penyebab ditulis menurut hak baca penerimanya
        run = row.run_ids.filtered(lambda r: r.state in OPEN)[:1] if row.active else row.run_ids.browse()
        return {'progress': {'state': run.state, 'text': f'{run.name}: {dict(RUN_STATES)[run.state].lower()}'} if run else None, 'id': row.id, 'title': row.title, 'body': row.body or '', 'severity': row.severity, 'priority': row.priority, 'priority_label': dict(PRIORITY)[row.priority], 'urgency': row.urgency or '',
                'urgency_label': dict(URGENCY).get(row.urgency, ''), 'state': row.state, 'state_label': dict(STATES)[row.state], 'domain': row.domain_id.name or '', 'document': row.res_name or '', 'document_type': self._type(row),
                'guidance': row.guidance or '', 'cause': (row.cause or '') if mine or row.cause_kind == 'fact' else '', 'cause_kind': row.cause_kind or '', 'impact': row.impact or '', 'owner': row.responsible_id.name or '', 'for': row.user_id.name, 'mine': mine,
                'summary': not row.res_id, 'found': fields.Datetime.to_string(row.first_seen_at) if row.first_seen_at else '', 'closed': fields.Datetime.to_string(row.closed_at) if row.closed_at else '', 'reason': row.close_reason or ''}

    @api.model
    def _type(self, row):
        subject = registry.reach(row.res_model, (row.version_id.definition or {}).get('facts')) if row.res_model in registry.SUBJECTS else None
        return subject.label if subject and row.res_id else ''

    @api.model
    def _frame(self, params):
        user = self.env.user
        scopes = self.env['clickerp.insight.engine'].sudo()._scopes(user)
        return {'scopes': [{'key': k, 'label': v} for k, v in SCOPES if k in scopes], 'priorities': PRIORITY, 'states': STATES, 'urgencies': URGENCY,
                'domains': [{'key': d.code, 'label': d.name} for d in self.env['clickerp.insight.domain'].sudo().search([])], 'can_rules': user.has_group('clickerp_insights.group_insight_rule')}

    @api.model
    def get_page(self, page='inbox', params=None):
        params = params if isinstance(params, dict) else {}
        if page not in ('inbox', 'priority', 'history', 'analytics'):
            page = 'inbox'
        if page in ('inbox', 'priority') and (params.get('scope') or 'mine') == 'mine' and self.env['clickerp.insight'].sudo()._is_stale(self.env.user):
            self.env['clickerp.insight']._refresh_for(self.env.user)
        return {'page': page, **self._frame(params), **getattr(self, f'_page_{page}')(params)}

    @api.model
    def _page_inbox(self, params):
        rows, cut = self._rows(params)
        offset = max(0, params.get('offset') or 0) if isinstance(params.get('offset') or 0, int) else 0
        counts = {key: sum(r.priority == key for r in rows) for key, _label in PRIORITY}
        return {'items': [self._item(r) for r in rows[offset:offset + PAGE]], 'total': len(rows), 'offset': offset, 'limit': PAGE, 'counts': counts, 'cut': cut}

    @api.model
    def _page_history(self, params):
        rows, cut = self._rows(params, history=True)
        offset = max(0, params.get('offset') or 0) if isinstance(params.get('offset') or 0, int) else 0
        return {'items': [self._item(r) for r in rows[offset:offset + PAGE]], 'total': len(rows), 'offset': offset, 'limit': PAGE, 'cut': cut}

    @api.model
    def _page_priority(self, params):
        """Papan prioritas × kemendesakan. Tiap kotak memuat yang teratas dan jumlah sebenarnya."""
        rows, cut = self._rows({k: v for k, v in params.items() if k not in ('priority', 'urgency')})
        columns = []
        for urgency, label in URGENCY:
            group = [r for r in rows if (r.urgency or 'later') == urgency]
            columns.append({'key': urgency, 'label': label, 'total': len(group), 'items': [self._item(r) for r in group[:12]]})
        return {'columns': columns, 'total': len(rows), 'cut': cut}

    @api.model
    def _page_analytics(self, params):
        days = params.get('days') if params.get('days') in (30, 90, 365) else 30
        since = fields.Datetime.now() - timedelta(days=days)
        rows, cut = self._rows({k: v for k, v in params.items() if k in ('scope', 'domain', 'rule_id')}, everything=True)
        rows = rows.filtered(lambda r: r.res_id and r.first_seen_at and r.first_seen_at >= since)
        # Satu masalah bisa dikirim ke beberapa orang; mutu aturan dihitung per kiriman.
        rules, share = {}, lambda part, whole: round(100 * part / whole) if whole else None
        for row in rows:
            rules.setdefault(row.rule_id, []).append(row)
        table = []
        for rule, group in sorted(rules.items(), key=lambda kv: -len(kv[1])):
            closed = [r for r in group if r.state in CLOSED]
            table.append({'id': rule.id, 'name': rule.name or group[0].code, 'domain': rule.domain_id.name or '', 'sent': len(group), 'open': len(group) - len(closed), 'acted': sum(bool(r.acted_at) for r in group),
                          'resolved': sum(r.state == 'resolved' for r in group), 'ignored': sum(r.state == 'dismissed' for r in group), 'ignored_pct': share(sum(r.state == 'dismissed' for r in group), len(group)) or 0})
        reaction = [(r.acted_at - r.first_seen_at).total_seconds() / 3600 for r in rows if r.acted_at]
        solved = [r for r in rows if r.state == 'resolved']
        reasons = {}
        for row in rows:
            if row.state == 'dismissed':
                reasons[row.close_reason or '-'] = reasons.get(row.close_reason or '-', 0) + 1
        cards = [
            {'label': self.env._('Dikirim'), 'value': len(rows), 'note': self.env._('%s hari terakhir', days)},
            {'label': self.env._('Ditindaklanjuti'), 'value': share(sum(bool(r.acted_at) for r in rows), len(rows)), 'unit': '%', 'note': self.env._('lewat tombol di Insights')},
            {'label': self.env._('Masalah selesai'), 'value': share(len(solved), len(rows)), 'unit': '%', 'note': self.env._('kondisinya hilang, dengan atau tanpa tombol')},
            {'label': self.env._('Waktu tanggap'), **self._duration(median(reaction) if reaction else None), 'note': self.env._('median dari ditemukan sampai ditindak')}]
        return {'days': days, 'cards': cards, 'rules': table, 'reasons': sorted(({'label': k, 'count': v} for k, v in reasons.items()), key=lambda r: -r['count'])[:8], 'processes': self._processes(params), 'cut': cut}

    @api.model
    def _duration(self, hours):
        """Lama waktu dalam satuan yang enak dibaca: menit, jam, atau hari."""
        if hours is None:
            return {'value': None, 'unit': ''}
        if hours < 1:
            return {'value': max(1, round(hours * 60)), 'unit': self.env._(' menit')}
        return {'value': round(hours), 'unit': self.env._(' jam')} if hours < 48 else {'value': round(hours / 24), 'unit': self.env._(' hari')}

    @api.model
    def _processes(self, params):
        """Hambatan per proses, hanya dari dokumen yang boleh dibaca pengguna ini."""
        out = []
        for process in sorted(registry.PROCESSES.values(), key=lambda p: p.order):
            if process.model not in self.env or params.get('domain') and process.domain != params['domain'] or not self.env[process.model].has_access('read'):
                continue
            subject = registry.SUBJECTS.get(process.model)
            if not subject:
                continue
            records = self.env[process.model].search(self.env['clickerp.insight.engine']._base(subject), limit=500, order='id desc')
            stages = self.env['clickerp.insight.process'].sudo()._bottlenecks(process, records) if records else []
            if stages:
                worst = max(stages, key=lambda s: (s['stalled'], s['days']))
                out.append({'code': process.code, 'name': process.name, 'open': sum(s['count'] for s in stages), 'stalled': sum(s['stalled'] for s in stages), 'worst': worst['label'] if worst['stalled'] else '', 'stages': stages,
                            'cut': len(records) == 500})
        return out

    # ------------------------------------------------------------------ satu rekomendasi
    @api.model
    def get_detail(self, insight_id):
        """Isi laci konteks. Dokumen dan hubungannya dibaca dengan hak pengguna."""
        engine = self.env['clickerp.insight.engine']
        row = engine._check_row(insight_id)
        mine = row.user_id == self.env.user
        if mine:
            row.sudo().run_ids._pull()
        if mine and row.active and row.res_id and (not row.checked_at or row.checked_at < fields.Datetime.now() - timedelta(minutes=FRESH)):
            engine.sudo()._recheck(row)
        if mine and row.state == 'new':
            row._move('seen')
        record = self.env[row.res_model].browse(row.res_id).exists() if row.res_id and row.res_model in self.env else None
        if record is not None and record and not record.has_access('read'):
            record = None
        context = self.env['clickerp.insight.context'].resolve(row.res_model, row.res_id) if record and row.res_model in registry.SUBJECTS else None
        version = row.version_id
        return {**self._item(row), 'audience': row.audience or '', 'evidence': row.evidence or [], 'context': context, 'actions': self._actions(row, record) if mine and row.active and record else [],
                'runs': self._runs(row), 'expected': row.expected or '', 'checked': fields.Datetime.to_string(row.checked_at) if row.checked_at else '', 'records': self._summary_records(row) if mine and row.active and not row.res_id else [],
                'log': [{'at': fields.Datetime.to_string(line.at), 'kind': line.kind, 'text': line.text, 'who': line.user_id.name or ''} for line in row.log_ids[:40]],
                'rule': {'name': row.rule_id.name or row.code, 'version': version.number or 0, 'text': row.rule_id._describe(version.definition['subject'], version.definition['conditions']) if version else ''},
                'expires': fields.Datetime.to_string(row.expires_at) if row.expires_at else '', 'due': fields.Date.to_string(row.due_at) if row.due_at else '', 'can_act': mine and row.active, 'domain_filter': row.domain or [], 'res_model': row.res_model,
                'res_id': row.res_id or False, 'ai': self.env['clickerp.ai.service'].is_configured(), 'prompt': row.prompt or ''}

    @api.model
    def _runs(self, row):
        """Riwayat tindakan. Membuka dokumen tidak ikut karena tidak mengubah apa pun."""
        labels = dict(RUN_STATES)
        return [{'id': r.id, 'name': r.name, 'state': r.state, 'label': labels[r.state], 'result': r.result or '', 'who': r.user_id.name, 'approver': r.approved_by.name or '',
                 'at': fields.Datetime.to_string(r.finished_at or r.requested_at)} for r in row.run_ids.filtered(lambda r: r.action_id.code != 'open')[:20]]

    @api.model
    def _summary_records(self, row):
        """Dokumen di balik satu ringkasan, dibaca dengan hak pengguna. Yang sudah punya rekomendasi sendiri bisa langsung ditindak."""
        if row.res_model not in self.env or not self.env[row.res_model].has_access('read'):
            return []
        records = self.env[row.res_model].search(row.domain or [], limit=SUMMARY)
        live = self.env['clickerp.insight'].sudo().search([('user_id', '=', self.env.uid), ('res_model', '=', row.res_model), ('res_id', 'in', records.ids), ('state', 'in', SHOWN)], order='rank desc, id desc')
        by_document = {i.res_id: i for i in live}
        return [{'id': r.id, 'name': registry.name_of(r), 'insight_id': by_document[r.id].id if r.id in by_document else False, 'guidance': by_document[r.id].guidance or '' if r.id in by_document else ''} for r in records]

    @api.model
    def _actions(self, row, record):
        """Tindakan utama dan alternatifnya, lengkap dengan akibat, kebutuhan persetujuan, dan alasan bila belum bisa. Yang pertama tersedia menjadi saran.

        Urutannya pasti: urutan aturannya, lalu yang sudah punya aktivitas terbuka turun, begitu juga pesan lewat jalur lain bila satu pesan sudah berjalan, lalu yang tertahan paling bawah. Pesan atau tombol yang baru berhasil tidak ditawarkan lagi."""
        Run, _, out = self.env['clickerp.insight.action.run'], self.env._, []
        labels, since = dict(RUN_STATES), fields.Datetime.now() - timedelta(hours=RECENT)
        planned = record.activity_ids.filtered(lambda a: a.user_id == self.env.user)[:1] if 'activity_ids' in record._fields else None
        for act in row.action_id | row.alternative_ids | Run._always(row):
            handler = registry.ACTIONS.get(act.code)
            if not handler:
                continue
            spec, runs = act._spec(record._name, row.workflow), row.run_ids.filtered(lambda r: r.action_id == act and (r.workflow or False) == (row.workflow if act.code == 'workflow' else False))
            sent = runs.filtered(lambda r: r.state in BUSY or (r.state == 'done' and r.finished_at and r.finished_at > since))[:1] if act.code == 'message' else None
            for channel in (Run._message_channels(record) if act.code == 'message' else None) or [None]:
                mine = runs.filtered(lambda r: (r.channel or '') == (channel.code if channel else ''))
                busy, draft = mine.filtered(lambda r: r.state in BUSY)[:1], mine.filtered(lambda r: r.state in DRAFT)[:1]
                if handler.retry == 'after' and mine.filtered(lambda r: r.state == 'done' and r.finished_at and r.finished_at > since):
                    continue
                values = {**Run._default_values(row, act.code), **({'channel': channel.code} if channel else {})}
                blocked = act._blocked(self.env, record, row.workflow, values) or ''
                if not blocked and busy and handler.retry == 'after':
                    blocked = _('sedang berjalan, %s', labels[busy.state].lower())
                name, effect = spec.label if spec else _('Pesan %s', channel.name) if channel else act.name, channel.note if channel and channel.note else act.description or ''
                if act.code == 'activity' and planned:
                    effect = _('Sudah ada aktivitas Anda: %s', planned.summary or planned.activity_type_id.name)
                if sent and sent not in mine:
                    effect = _('Sudah dihubungi: %s, %s', sent.name, labels[sent.state].lower())
                out.append({'key': f'{act.code}:{channel.code if channel else ""}', 'code': act.code, 'name': _('Lanjutkan %s', name if act.code == 'workflow' else name[0].lower() + name[1:]) if draft and not blocked else name, 'icon': channel.icon if channel else act.icon,
                            'effect': effect, 'level': handler.level, 'approval': act._sensitive(record, row.workflow) and not draft.approved_by, 'blocked': blocked, 'later': bool(sent) or act.code == 'activity' and bool(planned),
                            'inputs': [{**i, 'required': bool(i.get('required'))} for i in handler.inputs if i['type'] != 'choice'], 'values': values, 'best': False})
        out.sort(key=lambda a: 2 if a['blocked'] else 1 if a['later'] else 0)
        if out and not out[0]['blocked']:
            out[0]['best'] = True
        return out

    @api.model
    def people(self, term=''):
        """Pilihan orang untuk isian tindakan."""
        users = self.env['res.users'].search([('share', '=', False), ('name', 'ilike', str(term)[:50])], limit=20, order='name')
        return [{'id': u.id, 'name': u.name} for u in users]
