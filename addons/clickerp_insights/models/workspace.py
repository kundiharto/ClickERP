"""API layar Insights. Semua angka dihitung dari baris yang boleh dilihat pengguna; tidak ada angka contoh."""
from datetime import timedelta
from statistics import median

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..lib import registry
from .insight import CLOSED, PRIORITY, SHOWN, STATES, URGENCY

PAGE = 30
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
        return engine._visible_rows(rows[:SCAN], user), cut

    @api.model
    def _item(self, row):
        mine = row.user_id == self.env.user      # dugaan penyebab ditulis menurut hak baca penerimanya
        return {'id': row.id, 'title': row.title, 'body': row.body or '', 'severity': row.severity, 'priority': row.priority, 'priority_label': dict(PRIORITY)[row.priority], 'urgency': row.urgency or '',
                'urgency_label': dict(URGENCY).get(row.urgency, ''), 'state': row.state, 'state_label': dict(STATES)[row.state], 'domain': row.domain_id.name or '', 'document': row.res_name or '', 'document_type': self._type(row),
                'guidance': row.guidance or '', 'cause': (row.cause or '') if mine or row.cause_kind == 'fact' else '', 'cause_kind': row.cause_kind or '', 'impact': row.impact or '', 'owner': row.responsible_id.name or '', 'for': row.user_id.name, 'mine': mine,
                'summary': not row.res_id, 'found': fields.Datetime.to_string(row.first_seen_at) if row.first_seen_at else '', 'closed': fields.Datetime.to_string(row.closed_at) if row.closed_at else '', 'reason': row.close_reason or ''}

    @api.model
    def _type(self, row):
        subject = registry.SUBJECTS.get(row.res_model)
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
        if mine and row.state == 'new':
            row._move('seen')
        record = self.env[row.res_model].browse(row.res_id).exists() if row.res_id and row.res_model in self.env else None
        if record is not None and record and not record.has_access('read'):
            record = None
        context = self.env['clickerp.insight.context'].resolve(row.res_model, row.res_id) if record and row.res_model in registry.SUBJECTS else None
        version = row.version_id
        return {**self._item(row), 'audience': row.audience or '', 'evidence': row.evidence or [], 'context': context, 'actions': self._actions(row, record) if mine and row.active and record else [],
                'log': [{'at': fields.Datetime.to_string(line.at), 'kind': line.kind, 'text': line.text, 'who': line.user_id.name or ''} for line in row.log_ids[:40]],
                'rule': {'name': row.rule_id.name or row.code, 'version': version.number or 0, 'text': row.rule_id._describe(version.definition['subject'], version.definition['conditions']) if version else ''},
                'expires': fields.Datetime.to_string(row.expires_at) if row.expires_at else '', 'due': fields.Date.to_string(row.due_at) if row.due_at else '', 'can_act': mine and row.active, 'domain_filter': row.domain or [], 'res_model': row.res_model,
                'res_id': row.res_id or False, 'ai': self.env['clickerp.ai.service'].is_configured(), 'prompt': row.prompt or ''}

    @api.model
    def _actions(self, row, record):
        """Tindakan utama dan alternatifnya, lengkap dengan akibat, kebutuhan persetujuan, dan alasan bila belum bisa. Yang pertama tersedia menjadi saran."""
        Run, out = self.env['clickerp.insight.action.run'], []
        for act in row.action_id | row.alternative_ids | Run._always(row):
            handler = registry.ACTIONS.get(act.code)
            if not handler:
                continue
            spec = registry.WORKFLOWS.get((record._name, row.workflow)) if act.code == 'workflow' else None
            blocked = act._blocked(self.env, record, row.workflow)
            out.append({'code': act.code, 'name': spec.label if spec else act.name, 'icon': act.icon, 'effect': act.description or '', 'approval': act._sensitive(record, row.workflow), 'blocked': blocked or '',
                        'inputs': [{**i, 'required': bool(i.get('required'))} for i in handler.inputs], 'values': Run._default_values(row, act.code), 'best': False})
        best = next((a for a in out if not a['blocked']), None)
        if best:
            best['best'] = True
        return out

    @api.model
    def people(self, term=''):
        """Pilihan orang untuk isian tindakan."""
        users = self.env['res.users'].search([('share', '=', False), ('name', 'ilike', str(term)[:50])], limit=20, order='name')
        return [{'id': u.id, 'name': u.name} for u in users]
