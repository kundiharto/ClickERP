"""F. Penyusun laporan: satu hasil lengkap per cakupan, dipakai layar, ekspor, dan periode terkunci tanpa hitungan tambahan."""
from odoo import api, models

from ..lib import analytics
from ..lib.metrics import COST_KEYS, M
from ..lib.numbers import D, percent, ratio, rupiah
from ..lib.periods import Period, shift_months
from .engine import ENGINE_VERSION, Scope

# Angka yang tampil di tabel perbandingan sales dan tim.
COMPARED = ['sq_count', 'so_count', 'so_value', 'do_count', 'net_sales', 'invoice_paid_value', 'cash_collected', 'win_rate', 'customers_new', 'gross_profit', 'gm_pct']
QUEUE_STEPS = {'queue_expired': 'Hubungi pelanggannya, lalu perpanjang atau tutup penawarannya.', 'queue_invoice': 'Buat fakturnya supaya bisa ditagih.', 'queue_delivery': 'Periksa stok dan jadwal kirimnya.'}


class SalesReportBuilder(models.AbstractModel):
    _name = 'clickerp.sales.report.builder'
    _description = 'Penyusun Laporan Penjualan'

    # ------------------------------------------------------------------ memuat
    @api.model
    def _since(self, period):
        """Rincian dimuat sejak awal pembanding terjauh: tahun lalu, periode lalu, dan tren 12 bulan."""
        return min(period.last_year().start, period.previous().start, shift_months(period.full_end, -12))

    @api.model
    def _facts(self, company, period):
        return self.env['clickerp.sales.report.facts']._load(company, self._since(period))

    @api.model
    def _scope(self, scope_type, key=False, team=None):
        names = {'org': lambda: 'Seluruh Perusahaan', 'team': lambda: self.env['crm.team'].sudo().browse(key).name, 'user': lambda: self.env['res.users'].sudo().browse(key).name}
        return Scope(scope_type, key, names[scope_type]() or '–', team)

    @api.model
    def _actuals(self, company, period, scope):
        """{metric_key: Decimal | None} satu periode, tanpa pembanding."""
        policy = self.env['clickerp.sales.report.policy']._for(company)._values()
        res = self.env['clickerp.sales.report.engine']._compute(self._facts(company, period), period, self._scope(*scope), policy)
        return {key: metric['value'] for key, metric in res.metrics.items()}

    # ------------------------------------------------------------------ menyusun
    @api.model
    def _build(self, company, period, scope_type, key=False, facts=None):
        """→ (hasil siap simpan dengan angka berbentuk teks, dokumen pembentuk per metrik)."""
        engine, Target = self.env['clickerp.sales.report.engine'], self.env['clickerp.sales.target']
        policy = self.env['clickerp.sales.report.policy']._for(company)
        values, facts, scope = policy._values(), facts or self._facts(company, period), self._scope(scope_type, key)
        running = period.start <= facts.today < period.end
        passed, days = period.elapsed(facts.today)
        previous, last_year = period.previous(), period.last_year()
        if running:
            previous, last_year = previous.cut(passed), last_year.cut(passed)
        res = engine._compute(facts, period, scope, values)
        compared = {}
        for name, other in (('previous', previous), ('last_year', last_year)):
            known = bool(facts.first_date) and facts.first_date < other.end
            compared[name] = {'label': other.label, 'available': known, 'values': {}}
            if known:
                past = engine._compute(facts, other, scope, values)
                compared[name]['values'] = {k: m['value'] for k, m in past.metrics.items()}
        before, now = compared['previous']['values'].get('customers_active'), res.value('customers_active')
        res.put('customer_growth', analytics.growth(now, before), None if before is None else now - before, before,
                note='' if before else 'Belum ada pelanggan pada periode sebelumnya.')
        target = Target._score(Target._resolve(company, period, scope_type, key), res.metrics, values)
        months = [Period.containing(shift_months(period.full_end, -i)) for i in range(12, 0, -1)]
        trend = engine._trend(facts, months, scope)
        for row, month in zip(trend, months):
            row['target'] = next((li['target'] for li in Target._resolve(company, month, scope_type, key)['lines'] if li['key'] == 'net_sales'), None)
        payload = {
            'engine': ENGINE_VERSION, 'policy_version': policy.version, 'company': company.name,
            'period': {'kind': period.kind, 'year': period.year, 'number': period.number, 'label': period.label, 'start': period.start, 'end': period.last_day, 'cutoff': min(period.last_day, facts.today),
                       'running': running, 'future': facts.today < period.start, 'elapsed': ratio(passed, days)},
            'scope': {'type': scope_type, 'id': key or False, 'name': scope.name, **(self._person(key, period) if scope_type == 'user' else {})},
            'metrics': res.metrics, **compared, 'target': target, 'trend': trend, 'tables': res.tables, 'history_from': facts.first_date}
        for name, kind in (('reps', 'user'), ('teams', 'team')):
            payload['tables'][name] = self._compare(facts, period, scope, values, kind) if scope_type == 'org' or (scope_type == 'team' and kind == 'user') else []
        self._name_customers(payload['tables'])
        payload['actions'] = self._actions(payload)
        return engine._plain(payload), res.docs

    @api.model
    def _parts(self, company, period, scope_type, key=False, facts=None):
        """→ (isi tanpa angka laba, angka laba, dokumen pembentuk): bentuk yang bisa disimpan untuk semua pengguna."""
        payload, docs = self._build(company, period, scope_type, key, facts)
        return *self._split_cost(payload), docs

    @api.model
    def _compare(self, facts, period, scope, policy, kind):
        """Satu baris per sales atau tim yang punya kegiatan atau target pada periode ini. Anggotanya dibaca dari dokumen, bukan daftar tetap."""
        engine, field = self.env['clickerp.sales.report.engine'], {'user': 0, 'team': 1}[kind]
        keys = set()
        for pairs in ([(o.sq_user, o.team_id) for o in facts.orders if period.holds(o.sq_date)], [(o.so_user, o.team_id) for o in facts.orders if period.holds(o.so_date)],
                      [(i.user_id, i.team_id) for i in facts.invoices if period.holds(i.date) or period.holds(i.paid_date) or any(period.holds(d) for d, _a in i.cash)],
                      [(d.user, d.team_id) for d in facts.deals if period.holds(d.date)], [(d.user, d.team_id) for d in facts.deliveries if period.holds(d.date)]):
            keys |= {pair[field] for pair in pairs if scope.match(*pair)}
        targets = self.env['clickerp.sales.target'].sudo().search([('company_id', '=', facts.company.id), ('is_active', '=', True), ('scope_type', '=', kind), ('period_start', '<', period.full_end), ('period_end', '>=', period.start)])
        keys |= {(t.user_id if kind == 'user' else t.team_id).id for t in targets if scope.kind == 'org' or t.team_id.id == scope.key}
        rows = []
        for key in keys:
            team = scope.key if kind == 'user' and scope.kind == 'team' else None
            # Dokumen tanpa sales atau tim tetap ditampilkan sebagai baris sendiri supaya jumlahnya cocok dengan total.
            one = self._scope(kind, key, team) if key else Scope(kind, False, 'Tanpa sales' if kind == 'user' else 'Tanpa tim', team)
            if not key:
                one.match = lambda user_id, team_id, field=field, team=team: not (user_id, team_id)[field] and (team is None or team_id == team)
            res = engine._compute(facts, period, one, policy, light=True)
            resolved = self.env['clickerp.sales.target']._resolve(facts.company, period, kind, key) if key else {'lines': []}
            sales = next((li['target'] for li in resolved['lines'] if li['key'] in ('net_sales', 'so_value')), None)
            basis = next((li['key'] for li in resolved['lines'] if li['key'] in ('net_sales', 'so_value')), None)
            rows.append({'id': key or False, 'name': one.name, **{k: res.value(k) for k in COMPARED},
                         'target': sales, 'target_metric': basis, 'progress': ratio(res.value(basis), sales) if sales else None})
        rows.sort(key=lambda r: (-r['net_sales'], -r['so_value'], r['name']))
        return rows

    @api.model
    def _person(self, user_id, period):
        """Identitas organisasi menurut tanggal akhir periode. Nomor karyawan memakai nomor badge; nomor KTP tidak pernah dibaca."""
        user = self.env['res.users'].sudo().browse(user_id)
        employee = self.env['hr.employee'].sudo().with_context(active_test=False).search([('user_id', '=', user_id), ('company_id', '=', self.env.company.id)], order='active desc, id', limit=1)
        version = employee._get_version(period.last_day) if employee else employee
        return {'employee_no': employee.barcode or None, 'job': version.job_id.name or None if version else None, 'department': version.department_id.name or None if version else None,
                'manager': employee.parent_id.name or None, 'team': user.sale_team_id.name or None, 'active': user.active}

    @api.model
    def _name_customers(self, tables):
        rows = [row for name in ('debtors', 'churn', 'top_customers') for row in tables.get(name, [])]
        names = {p.id: p.name for p in self.env['res.partner'].sudo().with_context(active_test=False).browse([r['customer'] for r in rows if r['customer']]).exists()}
        for row in rows:
            row['name'] = names.get(row['customer']) or 'Tanpa nama'

    @api.model
    def _actions(self, payload):
        """Hal yang perlu diputuskan, urut dari yang paling menahan uang. Aturannya tetap dan menyebut angkanya."""
        tables, metrics, out = payload['tables'], payload['metrics'], []
        old = next((r for r in tables['aging'] if r['key'] == 'd90_plus'), None)
        if old and old['amount']:
            out.append({'text': f"{rupiah(old['amount'])} piutang sudah lewat lebih dari 90 hari.", 'step': 'Tagih langsung ke pelanggannya, atau putuskan penyelesaiannya.', 'metric': 'ar_overdue', 'tone': 'rose'})
        for row in tables['queue']:
            if row['key'] in QUEUE_STEPS and row['count']:
                out.append({'text': f"{row['count']} {row['label']}, senilai {rupiah(row['value'])}.", 'step': QUEUE_STEPS[row['key']], 'metric': row['key'], 'tone': 'amber'})
        goal = next((li for li in payload['target']['lines'] if li['key'] in ('net_sales', 'so_value') and li['progress'] is not None), None)
        if goal and payload['period']['elapsed'] and goal['progress'] < D(payload['period']['elapsed']) - D('0.15'):
            out.append({'text': f"{M[goal['key']].label} baru {percent(goal['progress'], 0)} dari target, sedangkan waktunya sudah {percent(payload['period']['elapsed'], 0)}.",
                        'step': 'Dahulukan penawaran bernilai besar yang masih menunggu jawaban.', 'metric': 'queue_sq', 'tone': 'rose'})
        high = [r for r in tables['churn'] if r['risk'] == 'high']
        if high:
            out.append({'text': f'{len(high)} pelanggan sudah lewat dua kali batas siklus belinya.', 'step': 'Hubungi mulai dari yang nilainya terbesar.', 'metric': 'churn_risk_count', 'tone': 'amber'})
        share = metrics['top_1_rep_share']['value']
        if payload['scope']['type'] == 'org' and share and share > D('0.5') and metrics['top_1_rep_share']['n'] > 2:
            out.append({'text': f'{percent(share, 0)} penjualan bergantung pada satu sales.', 'step': 'Bagi pelanggan besarnya supaya tidak bergantung pada satu orang.', 'metric': 'net_sales', 'tone': 'blue'})
        return out[:6]

    # ------------------------------------------------------------------ pemisahan angka laba
    @api.model
    def _split_cost(self, payload):
        """Pisahkan angka laba dari hasil, supaya disimpan dan dikirim hanya untuk pemegang hak biaya."""
        secret = {'metrics': {k: payload['metrics'].pop(k) for k in COST_KEYS if k in payload['metrics']}, 'rows': {}, 'lines': {}, 'cogs_sources': payload['tables'].pop('cogs_sources', [])}
        for name in ('previous', 'last_year'):
            secret[name] = {k: payload[name]['values'].pop(k) for k in COST_KEYS if k in payload[name]['values']}
        for name in ('reps', 'teams'):
            secret['rows'][name] = [{k: row.pop(k) for k in COST_KEYS if k in row} for row in payload['tables'][name]]
        for line in payload['target']['lines']:
            if line['key'] in COST_KEYS:
                secret['lines'][line['key']] = {k: line[k] for k in ('target', 'actual', 'attainment', 'progress')}
                line.update(target=None, actual=None, attainment=None, progress=None)
        return payload, secret

    @api.model
    def _join_cost(self, payload, secret):
        """Gabungkan lagi untuk pemegang hak; untuk yang lain, metriknya ditandai terbatas."""
        if secret is None:
            for key in COST_KEYS:
                payload['metrics'][key] = {'value': None, 'num': None, 'den': None, 'n': None, 'state': 'restricted', 'note': ''}
            payload['tables']['cogs_sources'] = []
            for line in payload['target']['lines']:
                if line['key'] in COST_KEYS:
                    line['reason'] = 'restricted'
            return payload
        payload['metrics'].update(secret['metrics'])
        payload['tables']['cogs_sources'] = secret['cogs_sources']
        for name in ('previous', 'last_year'):
            payload[name]['values'].update(secret[name])
        for name in ('reps', 'teams'):
            for row, extra in zip(payload['tables'][name], secret['rows'][name]):
                row.update(extra)
        for line in payload['target']['lines']:
            line.update(secret['lines'].get(line['key'], {}))
        return payload

    # ------------------------------------------------------------------ pintu bersama layar dan ekspor
    @api.model
    def _report(self, period, scope_type, key=False, snapshot=None, ready=None):
        """Laporan untuk pengguna saat ini, sesudah haknya diperiksa. Periode terkunci memakai angka yang disimpan. `ready`: rekapan siap pakai dari layar."""
        access, Snapshot = self.env['clickerp.sales.report.access'], self.env['clickerp.sales.snapshot']
        access._check(scope_type, key)
        company = self.env.company
        snapshot = snapshot if snapshot is not None else Snapshot._latest(company, period, scope_type, key)
        if snapshot:
            return self._from_snapshot(snapshot)
        payload, secret, docs = (ready[k] for k in ('payload', 'cost_payload', 'documents')) if ready else self._parts(company, period, scope_type, key)
        payload = self._join_cost(payload, secret if access._sees_cost() else None)
        # Periodenya terkunci tetapi orang atau tim ini tidak punya kegiatan saat itu: angkanya dihitung langsung dan ditandai.
        return {**self._mask_person(payload), 'locked': None, 'unlisted': bool(Snapshot._latest(company, period, 'org'))}, docs

    @api.model
    def _mask_person(self, payload):
        """Nomor badge bisa dipakai untuk absen, jadi hanya tampil bagi pemiliknya dan petugas SDM."""
        scope = payload['scope']
        if scope.get('employee_no') and scope['id'] != self.env.uid and not self.env.user.has_group('hr.group_hr_user'):
            scope['employee_no'] = None
            scope['employee_no_hidden'] = True
        return payload

    @api.model
    def _from_snapshot(self, snapshot, cost=True):
        snapshot = snapshot.sudo()
        payload = self._join_cost(snapshot.payload, snapshot.cost_payload if cost and self.env['clickerp.sales.report.access']._sees_cost() else None)
        report = snapshot.report_id
        return {**self._mask_person(payload), 'locked': {'id': snapshot.id, 'report_id': report.id, 'number': snapshot.number or None, 'at': report.locked_at.isoformat(), 'by': report.locked_by_id.name,
                                      'revision': report.revision, 'reason': report.reason or None, 'latest': report.is_latest}}, {k: tuple(v) for k, v in snapshot.documents.items()}
