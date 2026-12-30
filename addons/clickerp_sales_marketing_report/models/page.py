"""Layar Laporan Penjualan. Server menyusun teks, angka, dan tujuan klik dari hasil `clickerp.sales.report.builder`; peramban hanya menggambar."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib import present, scoring
from ..lib.metrics import ARCHETYPES, COST_KEYS, GROUPS, M
from ..lib.numbers import D, group, percent, rupiah, short_money
from ..lib.periods import BULAN, Period, local_date
from .ready import LIMIT
from .report import COMPARED

ICONS = {'value': 'wallet', 'profit': 'trending-up', 'discount': 'tag', 'customer': 'users', 'funnel': 'activity', 'winloss': 'target', 'receivable': 'clock', 'retention': 'repeat',
         'concentration': 'chart-pie', 'attach': 'package', 'csat': 'star'}
TONES = {'value': 'violet', 'profit': 'mint', 'discount': 'amber', 'customer': 'blue', 'funnel': 'violet', 'winloss': 'mint', 'receivable': 'coral', 'retention': 'blue', 'concentration': 'amber', 'attach': 'violet', 'csat': 'amber'}
PAGES = {'team': 'Laporan Tim', 'user': 'Scorecard Sales', 'executive': 'Dasbor Eksekutif', 'documents': 'Dokumen Pembentuk Angka'}
MODELS = {'sale.order': 'Pesanan', 'account.move': 'Faktur', 'stock.picking': 'Pengiriman', 'clickerp.helpdesk.ticket': 'Tiket'}
QUEUES = {'queue_sq': 'SQ Menunggu Jawaban', 'queue_expired': 'SQ Lewat Masa Berlaku', 'queue_delivery': 'SO Belum Terkirim Penuh', 'queue_invoice': 'SO Siap Difakturkan'}
RISK = {'high': ('Tinggi', 'rose'), 'watch': ('Perlu dipantau', 'amber')}


class SalesReportPage(models.AbstractModel):
    _name = 'clickerp.sales.report.page'
    _description = 'Layar Laporan Penjualan'

    # ------------------------------------------------------------------ pintu
    @api.model
    def view_page(self, page, params=None, fresh=False):
        """Pintu layar: rekapan yang sudah siap bila ada, lengkap dengan jamnya. `stale`: layar perlu memanggil lagi dengan `fresh`."""
        params = dict(params or {})
        if page not in PAGES:
            raise UserError(self.env._('Halaman tidak dikenal.'))
        period, scope = self._period(params), self._scope(page, params)
        self.env['clickerp.sales.report.access']._check(*scope)
        if params.get('report_id') or self.env['clickerp.sales.snapshot']._latest(self.env.company, period, *scope):
            return {**self._compose(page, params), 'updated_at': None, 'stale': False}
        ready = self.env['clickerp.sales.report.ready']._of(period, *scope, fresh=bool(fresh))
        return {**self._compose(page, params, ready), 'updated_at': fields.Datetime.to_string(ready['at']), 'stale': ready['stale']}

    @api.model
    def get_page(self, page, params=None):
        """Dihitung langsung, tanpa rekapan siap pakai."""
        return self._compose(page, params)

    @api.model
    def _compose(self, page, params=None, ready=None):
        params = dict(params or {})
        if page not in PAGES:
            raise UserError(self.env._('Halaman tidak dikenal.'))
        period = self._period(params)
        scope_type, key = self._scope(page, params)
        report, docs = self._open(period, scope_type, key, params, ready)
        body = getattr(self, f'_page_{page}')(report, docs, params)
        access = self.env['clickerp.sales.report.access']
        locked = report['locked']
        return {
            'page': page, 'title': body.get('title') or (f"{PAGES[page]}: {report['scope']['name']}" if page != 'executive' else PAGES[page]), 'subtitle': self._subtitle(report),
            'period': {'kind': period.kind, 'year': period.year, 'number': period.number}, 'years': self._years(period), 'parts': self._parts(period.kind),
            'scope': f'{scope_type}:{key or 0}', 'scopes': self._scopes(page, scope_type, key), 'locked': locked, 'sections': body['sections'],
            'can_export': page != 'documents' and access._has('export'),
            'can_lock': page == 'team' and scope_type == 'org' and access._has('lock') and access._has('org') and not locked and not report['period']['running'] and not report['period']['future'],
            'can_revise': page == 'team' and scope_type == 'org' and access._has('lock') and access._has('org') and bool(locked) and locked['latest'],
        }

    @api.model
    def _open(self, period, scope_type, key, params, ready=None):
        """Laporan terkunci versi tertentu bila diminta, selain itu versi terbaru atau hitungan langsung."""
        snapshot = None
        if params.get('report_id'):
            self.env['clickerp.sales.report.access']._check(scope_type, key)
            snapshot = self.env['clickerp.sales.snapshot']._latest(self.env.company, period, scope_type, key, report_id=int(params['report_id']))
            if not snapshot:
                raise UserError(self.env._('Bagian ini tidak ada di laporan terkunci tersebut.'))
        return self.env['clickerp.sales.report.builder']._report(period, scope_type, key, snapshot, ready)

    @api.model
    def _period(self, params):
        today = local_date(fields.Datetime.now())
        try:
            if not params.get('kind') or not params.get('year'):
                return Period.containing(today)
            return Period(params['kind'], params['year'], params.get('number') or 1)
        except (ValueError, TypeError) as error:
            raise UserError(self.env._('Periode tidak dikenal.')) from error

    @api.model
    def _scope(self, page, params):
        """Cakupan dari parameter, atau yang paling luas yang boleh dilihat pengguna. Haknya selalu diperiksa lagi di `_report`."""
        access = self.env['clickerp.sales.report.access']
        scope, _sep, key = str(params.get('scope') or '').partition(':')
        try:
            key = int(key or params.get('id') or 0)
        except ValueError as error:
            raise UserError(self.env._('Cakupan tidak dikenal.')) from error
        allowed = {'user': ('user',), 'executive': ('org', 'team'), 'team': ('org', 'team')}.get(page, ('org', 'team', 'user'))
        if scope in allowed:
            return scope, False if scope == 'org' else key
        if page == 'user':
            return 'user', self._default_person()
        if access._has('org'):
            return 'org', False
        team = access._teams()[:1]
        if not team:
            raise guide_error(self.env, self.env._('Laporan tim untuk ketua tim penjualan. Hasil Anda sendiri ada di Laporan Penjualan ▸ Scorecard Sales.'),
                              'clickerp_sales_marketing_report.action_page_user', self.env._('Buka Scorecard Sales'), operation='read', kind=AccessError)
        return 'team', team.id

    @api.model
    def _scopes(self, page, scope_type, key):
        access, out = self.env['clickerp.sales.report.access'], []
        if page == 'documents':
            return []
        if page in ('team', 'executive'):
            if access._has('org'):
                out.append({'value': 'org:0', 'label': 'Seluruh Perusahaan'})
            out += [{'value': f'team:{t.id}', 'label': t.name} for t in access._teams() if t.active or t.id == key]
        else:
            out = [{'value': f'user:{u.id}', 'label': u.name} for u in self._people(key)]
        return out if len(out) > 1 else []

    @api.model
    def _default_person(self):
        """Pimpinan yang tidak berjualan langsung melihat salesnya, bukan scorecard kosong miliknya sendiri."""
        def sells(user):
            return bool(self.env['sale.order'].sudo().search_count([('company_id', '=', self.env.company.id), ('user_id', '=', user.id), ('state', '!=', 'draft')], limit=1))
        if sells(self.env.user):
            return self.env.uid
        return next((user.id for user in self._people(self.env.uid) if user != self.env.user and sells(user)), self.env.uid)

    @api.model
    def _people(self, key):
        """Sales yang boleh dilihat: dibaca dari anggota tim, dokumen, dan target, bukan daftar tetap."""
        access, company = self.env['clickerp.sales.report.access'], self.env.company
        if access._has('org'):
            self.env.cr.execute("""SELECT DISTINCT user_id FROM sale_order WHERE company_id = %(c)s AND user_id IS NOT NULL
                                   UNION SELECT invoice_user_id FROM account_move WHERE company_id = %(c)s AND invoice_user_id IS NOT NULL AND move_type IN ('out_invoice', 'out_refund', 'out_receipt')
                                   UNION SELECT sold_by_user_id FROM account_move WHERE company_id = %(c)s AND sold_by_user_id IS NOT NULL
                                   UNION SELECT user_id FROM clickerp_sales_target WHERE company_id = %(c)s AND user_id IS NOT NULL
                                   UNION SELECT m.user_id FROM crm_team_member m JOIN crm_team t ON t.id = m.crm_team_id WHERE m.active AND COALESCE(t.company_id, %(c)s) = %(c)s""", {'c': company.id})
            ids = {row[0] for row in self.env.cr.fetchall()}
        else:
            ids = access._led_user_ids()
        return self.env['res.users'].sudo().with_context(active_test=False).browse(ids | {self.env.uid, key} - {False}).exists().sorted(lambda u: (not u.active, u.name))

    @api.model
    def _years(self, period):
        self.env.cr.execute('SELECT EXTRACT(YEAR FROM MIN(date_order))::int FROM sale_order WHERE company_id = %s', [self.env.company.id])
        this = local_date(fields.Datetime.now()).year
        return list(range(max(this, period.year), min(self.env.cr.fetchone()[0] or this, this - 1, period.year) - 1, -1))

    @api.model
    def _parts(self, kind):
        return {'month': [{'id': i + 1, 'name': name} for i, name in enumerate(BULAN)], 'quarter': [{'id': i, 'name': f'Kuartal {i}'} for i in range(1, 5)]}.get(kind, [])

    @api.model
    def _subtitle(self, report):
        period, locked = report['period'], report['locked']
        if locked:
            stamp = fields.Datetime.context_timestamp(self.with_context(tz='Asia/Jakarta'), fields.Datetime.to_datetime(locked['at'].replace('T', ' ')[:19]))
            number = f"{locked['number']}. " if locked['number'] else ''
            return f"{period['label']}. {number}Dikunci {present.day(stamp.date().isoformat())} oleh {locked['by']}."
        if period['future']:
            return f"{period['label']} belum dimulai."
        return f"{period['label']}, dihitung langsung" + (f" sampai {present.day(period['cutoff'])}." if period['running'] else '.')

    # ------------------------------------------------------------------ potongan tampilan
    def _link(self, report, metric):
        return {'page': 'documents', 'params': {'metric': metric, 'scope': f"{report['scope']['type']}:{report['scope']['id'] or 0}", 'report_id': (report['locked'] or {}).get('report_id')}}

    def _card(self, report, docs, key, label=None):
        spec, metric = M[key], report['metrics'].get(key)
        text = present.show_metric(key, metric, short=True)
        missing = not metric or metric['value'] is None
        notes = [metric['note']] if metric and metric['note'] else []
        if metric and spec.unit == 'percent' and metric['den'] not in (None, '0') and not missing:
            show = (lambda v: short_money(v)) if self._money_ratio(key) else (lambda v: group(v))
            notes.insert(0, f"{show(metric['num'])} dari {show(metric['den'])}.")
        if metric and metric['state'] == 'estimate':
            notes.insert(0, 'Estimasi.')
        card = {'label': label or spec.label, 'display': text, 'missing': missing, 'note': ' '.join(notes), 'formula': f'{spec.formula} Sumber: {spec.source}.', 'icon': ICONS[spec.group], 'tone': TONES[spec.group],
                'action': self._link(report, key) if not missing and docs.get(key) and docs[key][1] else None}
        base = report['previous']
        if not missing and base['available'] and key in base['values']:
            step = present.change(key, metric['value'], base['values'][key])
            if step:
                card['change'] = {'value': step[0], 'text': f"{step[1]} dari {base['label']}", 'good': step[0] * (1 if spec.higher else -1)}
        line = next((li for li in report['target']['lines'] if li['key'] == key and li['progress'] is not None), None)
        if line:
            card['percent'] = float(D(line['progress']) * 100)
            card['note'] = ' '.join([f"Target {present.show(key, line['target'], short=True)}, tercapai {percent(line['progress'], 0)}.", card['note']]).strip()
        return card

    @staticmethod
    def _money_ratio(key):
        return key in ('gm_pct', 'discount_rate', 'ar_overdue_share', 'top_1_rep_share', 'top_3_rep_share', 'top_5_customer_share')

    def _cards(self, report, docs, keys):
        return {'type': 'cards', 'items': [self._card(report, docs, key) for key in keys]}

    def _status(self, report):
        """Pemberitahuan di atas halaman: periode terkunci, belum ada data, atau riwayat belum cukup."""
        out, locked = [], report['locked']
        if locked and locked['revision']:
            out.append({'type': 'notice', 'tone': 'blue', 'icon': 'lock', 'title': f"Revisi {locked['revision']}", 'text': f"Alasan: {locked['reason']}" + ('' if locked['latest'] else ' Sudah ada revisi yang lebih baru.')})
        elif locked and not locked['latest']:
            out.append({'type': 'notice', 'tone': 'amber', 'icon': 'lock', 'title': 'Versi lama', 'text': 'Laporan periode ini sudah direvisi. Buka periodenya di Laporan Penjualan ▸ Laporan Tim untuk melihat versi terbaru.'})
        if report.get('unlisted'):
            out.append({'type': 'notice', 'tone': 'amber', 'icon': 'info', 'title': 'Tidak tercatat di laporan terkunci', 'text': 'Saat periode ini dikunci belum ada kegiatan di sini. Angka berikut dihitung langsung.'})
        metrics = report['metrics']
        if not any(D(metrics[k]['value'] or 0) for k in ('sq_count', 'so_count', 'invoice_count', 'invoice_paid_count', 'cash_collected', 'lost_count')):
            out.append({'type': 'notice', 'tone': 'blue', 'icon': 'info', 'title': f"Belum ada kegiatan penjualan pada {report['period']['label']}",
                        'text': 'Angka terisi sendiri begitu penawaran dikirim, pesanan dikonfirmasi, atau faktur diterbitkan. Tidak ada yang perlu diisi di sini.'})
        elif not report['previous']['available']:
            out.append({'type': 'notice', 'tone': 'neutral', 'icon': 'info', 'title': 'Pembanding belum tersedia', 'text': f"Riwayat penjualan dimulai {present.day(report['history_from'])}, jadi belum ada periode sebelumnya."})
        return out

    def _target_section(self, report):
        target, rows = report['target'], []
        if not target['lines']:
            who = {'org': 'perusahaan', 'team': 'tim ini', 'user': 'sales ini'}[report['scope']['type']]
            return [{'type': 'notice', 'tone': 'amber', 'icon': 'target', 'title': 'Belum ada target', 'text': f'Target {who} untuk periode ini belum diisi, jadi pencapaian dan skornya belum bisa dihitung. Isi di Laporan Penjualan ▸ Target.'}]
        with_left = report['scope']['type'] == 'user' and not report['locked']      # isi laporan terkunci tidak berubah
        for line in target['lines']:
            unit_note = {'restricted': 'Perlu hak lihat biaya', **scoring.UNSCORED}.get(line['reason'], '')
            reached = line['attainment']
            rows.append([M[line['key']].label, present.show(line['key'], line['target']), present.show(line['key'], line['actual']),
                         *([self._left_cell(line)] if with_left else []),
                         {'bar': float(D(line['progress']) * 100), 'text': percent(line['progress'], 0), 'tone': self._tone(line)} if line['progress'] is not None else present.EMPTY,
                         f"{group(line['weight'], 1).removesuffix(',0')}%" if target['scored'] else present.EMPTY, f"{line['n']}" if line['n'] is not None else present.EMPTY,
                         {'text': unit_note, 'tone': 'neutral'} if unit_note else {'text': percent(reached, 0), 'tone': self._tone(line)}])
        hint = f"Memakai {target['source']}." + (f" {target['note']}" if target['note'] else '')
        if target['scored']:
            hint += {'ok': f" Skor {self._score_text(target)}.", 'partial': f" Skor {self._score_text(target)} dari {percent(target['coverage'], 0)} bobot yang bisa dinilai; bobot sisanya dibagikan ke metrik lain.",
                     'withheld': f" Skor belum ditampilkan karena baru {percent(target['coverage'] or 0, 0)} bobot yang bisa dinilai."}.get(target['status'], '')
        else:
            hint += ' Tanpa skor, karena bobotnya belum ditetapkan di tingkat ini.'
        return [{'type': 'table', 'title': 'Target dan Pencapaian', 'hint': hint, 'columns': ['Metrik', 'Target', 'Hasil', *(['Sisa'] if with_left else []), 'Kemajuan', 'Bobot', 'Jumlah data', 'Dinilai'], 'rows': rows}]

    @staticmethod
    def _score_text(target):
        return f"{group(D(target['score']) * 100, 1)} dari 100"

    @staticmethod
    def _tone(line):
        reached = D(line['attainment'] if line['attainment'] is not None else line['progress'])
        return 'mint' if reached >= 1 else 'amber' if reached >= D('0.7') else 'rose'

    def _funnel_sections(self, report):
        tables, link = report['tables'], self._link
        top = max([D(r['count']) for r in tables['funnel']] + [D(1)])
        now = {'type': 'bars', 'half': True, 'title': 'Kegiatan Periode Ini', 'hint': 'Dokumen yang terjadi pada periode ini, termasuk lanjutan dari bulan sebelumnya.', 'max': float(top), 'empty': '',
               'items': [{'label': r['label'], 'value': float(r['count']), 'display': group(r['count']), 'note': short_money(r['value']), 'tone': 'violet', 'action': link(report, r['metric']) if D(r['count']) else None} for r in tables['funnel']]}
        steps = tables['cohort_funnel']
        follow = {'type': 'component', 'component': 'funnel', 'half': True, 'title': 'Perjalanan SQ Periode Ini', 'hint': 'Penawaran yang sama diikuti sampai lunas, jadi tidak tercampur dokumen lama.', 'empty': not D(steps[0]['count']),
                  'data': {'steps': [{'label': r['label'], 'value': float(r['count']), 'note': short_money(r['value'])} for r in steps]},
                  'table': {'columns': ['Tahap', 'Jumlah', 'Dari yang dikirim', 'Nilai'], 'rows': [[r['label'], group(r['count']), percent(r['share'], 0) if r['share'] is not None else present.EMPTY, rupiah(r['value'])] for r in steps]}}
        return [now, follow]

    def _aging_section(self, report):
        tables = report['tables']
        tones = {'current': 'mint', 'd1_30': 'amber', 'd31_60': 'amber', 'd61_90': 'coral', 'd90_plus': 'rose'}
        rows = [r for r in tables['aging'] if D(r['amount'])]
        return {'type': 'bars', 'title': 'Umur Piutang', 'hint': f"Saldo per {present.day(report['period']['cutoff'])}, dihitung dari jatuh tempo.", 'empty': 'Tidak ada piutang.', 'max': max([float(r['amount']) for r in rows] + [1]),
                'items': [{'label': r['label'], 'value': float(r['amount']), 'display': short_money(r['amount']), 'note': f"{group(r['count'])} faktur, {percent(r['share'], 0)}", 'tone': tones[r['key']]} for r in tables['aging']] if rows else []}

    def _debtor_section(self, report):
        rows = report['tables']['debtors']
        return {'type': 'table', 'title': 'Pelanggan dengan Piutang', 'empty': 'Tidak ada piutang.', 'columns': ['Pelanggan', 'Piutang', 'Lewat tempo', 'Terlama', 'Biasanya lunas dalam'],
                'rows': [[r['name'], rupiah(r['amount']), rupiah(r['overdue']), {'text': f"{r['days']} hari", 'tone': 'rose' if r['days'] > 60 else 'amber'} if r['days'] else 'Belum lewat',
                          f"{group(r['pay_days'])} hari" if r['pay_days'] is not None else 'Belum pernah lunas'] for r in rows]}

    def _churn_section(self, report):
        rows = report['tables']['churn']
        return {'type': 'table', 'title': 'Pelanggan Berisiko Berhenti', 'hint': 'Sudah lebih lama tidak membeli dibanding siklusnya sendiri. Ini tanda untuk ditindaklanjuti, bukan kepastian.',
                'empty': report['metrics']['churn_risk_count']['note'] if report['metrics']['churn_risk_count']['value'] is None else 'Tidak ada pelanggan yang lewat dari siklus belinya.',
                'columns': ['Pelanggan', 'Pembelian terakhir', 'Siklus biasanya', 'Sudah', 'Penjualan 12 bulan', 'Risiko'],
                'rows': [[r['name'], present.day(r['last']), f"{group(r['cycle'])} hari", f"{r['idle']} hari", rupiah(r['value']), {'text': RISK[r['risk']][0], 'tone': RISK[r['risk']][1]}] for r in rows]}

    def _lost_section(self, report, half=False):
        rows = report['tables']['lost_reasons']
        rivals = report['tables']['competitors']
        hint = f"Pesaing yang dicatat saat ditutup atau disebut di pengajuan harga: {', '.join(f'{r['label']} ({group(r['count'])})' for r in rivals[:5])}." if rivals else 'Pesaing tercatat bila diisi saat menutup peluang, atau disebut di pengajuan harga.'
        return {'type': 'bars', 'half': half, 'title': 'Alasan Kalah', 'hint': hint, 'empty': 'Tidak ada penawaran yang kalah pada periode ini.',
                'items': [{'label': r['label'], 'value': float(r['count']), 'display': group(r['count']), 'note': short_money(r['value']), 'tone': 'neutral' if r['label'] == 'Tidak dicatat' else 'coral'} for r in rows[:8]]}

    def _compare_section(self, report, name, title, page, scope):
        rows = report['tables'][name]
        cost = report['metrics']['gm_pct']['state'] != 'restricted'
        keys = [k for k in COMPARED if k != 'gross_profit' and (cost or k not in COST_KEYS)]
        out = []
        for r in rows:
            head = {'text': r['name'], 'action': {'page': page, 'params': {'scope': f"{scope}:{r['id']}", 'report_id': (report['locked'] or {}).get('report_id')}}} if r['id'] else r['name']
            out.append([head, *[present.show(k, r.get(k), short=True) for k in keys],
                        {'bar': float(D(r['progress']) * 100), 'text': percent(r['progress'], 0), 'tone': 'mint' if D(r['progress']) >= 1 else 'violet'} if r['progress'] is not None else 'Belum ada target'])
        return {'type': 'table', 'title': title, 'empty': 'Belum ada kegiatan pada periode ini.', 'columns': [scope == 'user' and 'Sales' or 'Tim', *[M[k].label for k in keys], 'Target penjualan'], 'rows': out}

    def _trend_section(self, report):
        rows = report['trend']
        has_target = any(r['target'] is not None for r in rows)
        note = ' Bulan tanpa pembanding belum punya riwayat tahun lalu.' if any(r['last_year'] is None for r in rows) else ''
        return {'type': 'component', 'component': 'trend', 'title': 'Penjualan Bersih 12 Bulan', 'hint': f'Garis putus-putus adalah bulan yang sama tahun lalu.{note}',
                'points': [float(r['net_sales']) for r in rows], 'previous': [float(r['last_year']) if r['last_year'] is not None else None for r in rows], 'show_previous': any(r['last_year'] is not None for r in rows),
                'labels': [{'label': r['label'].split()[0][:3], 'title': r['label'], 'prev_title': f"{r['label'].split()[0]} tahun lalu"} for r in rows], 'empty': not any(D(r['net_sales']) or D(r['last_year'] or 0) for r in rows),
                'table': {'columns': ['Bulan', 'Penjualan bersih', 'Tahun lalu', 'Nilai SO', *(['Target'] if has_target else [])],
                          'rows': [[r['label'], rupiah(r['net_sales']), rupiah(r['last_year']) if r['last_year'] is not None else 'Belum ada riwayat', rupiah(r['so_value']), *([rupiah(r['target']) if r['target'] is not None else present.EMPTY] if has_target else [])] for r in rows]}}

    def _yoy_section(self, report):
        base = report['last_year']
        if not base['available']:
            return {'type': 'notice', 'tone': 'neutral', 'icon': 'calendar-range', 'title': 'Perbandingan tahun lalu belum tersedia', 'text': f"Belum ada riwayat untuk {base['label']}."}
        rows = []
        for key in ('so_value', 'net_sales', 'cash_collected', 'gross_profit', 'gm_pct', 'win_rate', 'customers_active', 'customers_new'):
            metric = report['metrics'][key]
            step = present.change(key, metric['value'], base['values'].get(key))
            good = step and step[0] * (1 if M[key].higher else -1)
            rows.append([M[key].label, present.show_metric(key, metric), present.show(key, base['values'].get(key)) if metric['state'] != 'restricted' else present.EMPTY,
                         {'text': f"{ {1: 'Naik', -1: 'Turun', 0: 'Tetap'}[step[0]]} {step[1]}", 'tone': 'mint' if good > 0 else 'rose' if good < 0 else 'neutral'} if step else present.EMPTY])
        return {'type': 'table', 'title': 'Dibanding Tahun Lalu', 'columns': ['Metrik', report['period']['label'], base['label'], 'Perubahan'], 'rows': rows}

    def _cogs_section(self, report):
        rows = report['tables']['cogs_sources']
        return [{'type': 'bars', 'half': True, 'title': 'Asal HPP', 'hint': 'Porsi penjualan menurut sumber HPP. Yang paling nyata dipakai lebih dulu.', 'empty': '', 'max': 100,
                 'items': [{'label': r['label'], 'value': float(D(r['share']) * 100), 'display': percent(r['share'], 0), 'note': short_money(r['amount']), 'tone': 'amber' if 'estimasi' in r['label'] else 'neutral' if r['key'] == 'unknown' else 'mint'} for r in rows]}] if rows else []

    def _all_metrics(self, report, docs, skip=()):
        """Daftar lengkap metrik per kelompok, termasuk yang belum tersedia beserta alasannya."""
        rows = []
        for code, title in GROUPS:
            for key, spec in M.items():
                if spec.group == code and key not in skip:
                    metric = report['metrics'].get(key)
                    action = self._link(report, key) if docs.get(key) and docs[key][1] and metric['value'] is not None else None
                    value = present.show_metric(key, metric)
                    rows.append([title, spec.label, {'text': value, 'action': action} if action else value, metric['note'] or ('Estimasi' if metric['state'] == 'estimate' else '')])
        return {'type': 'table', 'title': 'Semua Metrik', 'hint': 'Klik angkanya untuk melihat dokumen yang membentuknya.', 'columns': ['Kelompok', 'Metrik', 'Hasil', 'Catatan'], 'rows': rows}

    # ------------------------------------------------------------------ halaman
    def _page_team(self, report, docs, params):
        out = [*self._status(report), self._cards(report, docs, ['so_value', 'net_sales', 'cash_collected', 'invoice_paid_value', 'gross_profit', 'gm_pct', 'win_rate', 'ar_outstanding']), *self._target_section(report),
               *self._funnel_sections(report), self._cards(report, docs, ['cohort_30d', 'cohort_60d', 'cohort_90d', 'period_conversion'])]
        if report['scope']['type'] == 'org' and len(report['tables']['teams']) > 1:
            out.append(self._compare_section(report, 'teams', 'Perbandingan Tim', 'team', 'team'))
        out += [self._compare_section(report, 'reps', 'Perbandingan Sales', 'user', 'user'), self._yoy_section(report), self._aging_section(report), self._debtor_section(report),
                self._cards(report, docs, ['customers_new', 'customers_existing', 'repeat_customers', 'retention_rate']), self._churn_section(report), self._lost_section(report, half=bool(report['tables']['cogs_sources'])),
                *self._cogs_section(report), self._all_metrics(report, docs)]
        return {'sections': out}

    def _page_user(self, report, docs, params):
        scope, target = report['scope'], report['target']
        facts = [{'label': label, 'value': value} for label, value in (
            ('Nomor karyawan', scope.get('employee_no') or ('Hanya untuk SDM' if scope.get('employee_no_hidden') else 'Belum diisi')), ('Jabatan', scope.get('job') or 'Belum diisi'), ('Departemen', scope.get('department') or 'Belum diisi'), ('Tim', scope.get('team') or 'Belum masuk tim'),
            ('Atasan', scope.get('manager') or 'Belum diisi'), ('Peran target', dict(ARCHETYPES).get(target.get('archetype'), 'Belum ditetapkan')), ('Status', 'Aktif' if scope.get('active') else 'Nonaktif'))]
        score = {'label': 'Skor', 'icon': 'target', 'tone': 'mint', 'formula': 'Jumlah (pencapaian × bobot) ÷ jumlah bobot yang bisa dinilai. Metrik tanpa data tidak dianggap nol.', 'missing': target['score'] is None,
                 'display': group(D(target['score']) * 100, 1) if target['score'] is not None else ('Belum ada target' if not target['lines'] else 'Belum bisa dinilai'),
                 'note': f"Dari {percent(target['coverage'], 0)} bobot." if target['coverage'] is not None else '', 'percent': float(D(target['score']) * 100) if target['score'] is not None else None}
        cards = self._cards(report, docs, ['so_value', 'net_sales', 'cash_collected', 'gross_profit', 'gm_pct', 'win_rate', 'ar_outstanding'])
        cards['items'].insert(0, score)
        return {'sections': [*self._status(report), cards, *self._target_section(report), *self._chase_section(report), *self._funnel_sections(report), self._cards(report, docs, ['avg_so', 'avg_invoice', 'customers_new', 'retention_rate']),
                             self._aging_section(report), self._debtor_section(report), self._churn_section(report), self._lost_section(report), {'type': 'facts', 'title': 'Data Sales', 'items': facts}, self._all_metrics(report, docs)]}

    def _page_executive(self, report, docs, params):
        actions = [{'type': 'table', 'title': 'Perlu Keputusan', 'empty': 'Tidak ada yang mendesak.', 'columns': ['Yang terjadi', 'Langkah berikutnya', ''],
                    'rows': [[r['text'], r['step'], {'text': 'Lihat dokumen', 'action': self._link(report, r['metric'])}] for r in report['actions']]}]
        queue = {'type': 'table', 'title': 'Antrean dan Hambatan', 'hint': 'Yang sedang menunggu saat ini, dari penawaran sampai siap ditagih.' if not report['locked'] else 'Keadaan saat laporan dikunci.', 'columns': ['Tahap', 'Jumlah', 'Nilai', 'Lama menunggu (median)'],
                 'rows': [[{'text': r['label'], 'action': self._link(report, r['key'])} if D(r['count']) else r['label'], group(r['count']), rupiah(r['value']), f"{group(r['age'])} hari" if r['age'] is not None else present.EMPTY] for r in report['tables']['queue']]}
        top = report['tables']['top_customers']
        customers = {'type': 'bars', 'half': True, 'title': 'Pelanggan Teratas', 'hint': 'Menurut penjualan bersih.', 'empty': 'Belum ada faktur pada periode ini.',
                     'items': [{'label': r['name'], 'value': float(r['value']), 'display': short_money(r['value']), 'note': f"{percent(r['share'], 0)} dari penjualan" if r['share'] is not None else '', 'tone': 'violet'} for r in top], 'max': max([float(r['value']) for r in top] + [1])}
        return {'sections': [*self._status(report), self._cards(report, docs, ['net_sales', 'so_value', 'cash_collected', 'gm_pct', 'win_rate', 'ar_overdue', 'churn_risk_count', 'csat' if report['scope']['type'] == 'org' else 'retention_rate']), *actions,
                             self._trend_section(report), queue, *self._funnel_sections(report), self._compare_section(report, 'reps', 'Kinerja Sales', 'user', 'user'),
                             self._cards(report, docs, ['top_1_rep_share', 'top_3_rep_share', 'top_5_customer_share', 'cross_sell_rate']), customers, self._lost_section(report, half=True), self._churn_section(report), self._yoy_section(report), *self._target_section(report)]}

    def _page_documents(self, report, docs, params):
        """Dokumen di balik satu angka. Isinya mengikuti cakupan yang sudah diperiksa; tombol buka hanya bila pengguna berhak atas dokumennya."""
        key = params.get('metric')
        if key not in M and key not in QUEUES:
            raise UserError(self.env._('Angka tidak dikenal.'))
        if key in COST_KEYS and not self.env['clickerp.sales.report.access']._sees_cost():
            raise AccessError(self.env._('Angka laba hanya untuk pemegang hak melihat biaya.'))
        label = QUEUES.get(key) or M[key].label
        model, rows, *known = docs.get(key) or (None, [])
        count = known[0] if known else len(rows)  # rekapan siap pakai hanya membawa dokumen terbaru beserta jumlah seluruhnya
        rows = sorted(rows, key=lambda r: (str(r[1]), r[0]), reverse=True)
        sections = []
        if model:
            Model = self.env[model].with_context(active_test=False)
            records = {r.id: r for r in Model.sudo().browse([r[0] for r in rows[:LIMIT]]).exists()}
            may_open = set(Model.search([('id', 'in', list(records))]).ids) if Model.has_access('read') else set()
            body = []
            for rec_id, date, value in rows[:LIMIT]:
                record = records.get(rec_id)
                name = record.display_name if record else self.env._('Dokumen sudah dihapus')
                window = {'window': {'type': 'ir.actions.act_window', 'res_model': model, 'res_id': rec_id, 'views': [[False, 'form']]}} if rec_id in may_open else None
                body.append([{'text': name, 'action': window} if window else name, record.partner_id.sudo().commercial_partner_id.name or present.EMPTY if record and 'partner_id' in record._fields else present.EMPTY,
                             present.day(str(date)[:10]) if date else present.EMPTY, rupiah(D(value)) if value is not None else present.EMPTY])
            more = f' Menampilkan {LIMIT} terbaru dari {count}.' if count > LIMIT else ''
            sections.append({'type': 'table', 'title': MODELS[model], 'hint': (M[key].formula if key in M else 'Keadaan saat ini.') + more, 'columns': ['Dokumen', 'Pelanggan', 'Tanggal', 'Nilai'], 'rows': body, 'empty': 'Tidak ada dokumen.'})
        else:
            sections.append({'type': 'notice', 'tone': 'neutral', 'icon': 'info', 'title': 'Tidak ada dokumen', 'text': 'Angka ini tidak punya dokumen pada periode ini.'})
        shown = present.show_metric(key, report['metrics'].get(key)) if key in M else group(count)
        return {'title': f'{label}: {shown}', 'sections': sections}

    # ------------------------------------------------------------------ tombol
    @api.model
    def lock_period(self, params, revise=False):
        return self.env['clickerp.sales.report']._prepare(self._period(params), revise=bool(revise))._open_form()
