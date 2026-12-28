"""Mesin evaluasi laporan keuangan untuk model account.report bawaan Community Odoo 20.

Community hanya menyediakan MODEL definisi (account.report / .line / .expression / .column); pengevaluasinya
ada di edisi Enterprise. Modul ini menulis pengevaluasi sendiri untuk engine: domain, account_codes,
aggregation, external. Semua kueri memakai env PENGGUNA (ACL + aturan rekaman berlaku; tanpa sudo), kecuali pembaca yang sebagian barisnya disamarkan
(`_clickerp_masked_lines`): angkanya tetap lengkap, tetapi rincian yang disamarkan hanya tampil sebagai satu jumlah.

Subformula domain yang didukung: sum, -sum, sum_if_pos, sum_if_neg, -sum_if_pos, -sum_if_neg, count_rows,
debit, -debit, credit, -credit (token terakhir adalah perluasan ClickERP)."""
import ast
import re
from collections import defaultdict
from datetime import timedelta

from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import formatLang

MAX_GROUPS = 500
CODES_SPLIT = re.compile(r'(?=[+-])')
CODES_TERM = re.compile(r'^(?P<sign>[+-]?)(?P<prefix>[A-Za-z\d.]*)(?:\\\((?P<excluded>[A-Za-z\d.,]*)\))?(?P<bal>[DC]?)$')
REF = re.compile(r'(?P<code>[A-Za-z_][^().\s*/+\-]*)\.(?P<label>[A-Za-z_][^().\s*/+\-]*)')
NUM = re.compile(r'\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+')
NO_GROUP = 'Tanpa nilai'
MASKED = 'masked'       # kunci kelompok untuk baris yang rinciannya disamarkan
MASKED_NAME = 'Gaji dan karyawan (digabung)'


def safe_arith(text):
    """Hitung ekspresi aritmetika (+ - * / dan kurung) tanpa eval. Pembagian nol -> 0."""
    s = re.sub(r'\s+', '', text)
    pos = [0]

    def peek():
        return s[pos[0]] if pos[0] < len(s) else ''

    def factor():
        c = peek()
        if c == '-':
            pos[0] += 1
            return -factor()
        if c == '+':
            pos[0] += 1
            return factor()
        if c == '(':
            pos[0] += 1
            v = expr()
            if peek() != ')':
                raise UserError('Rumus tidak valid: kurung tidak seimbang.')
            pos[0] += 1
            return v
        m = NUM.match(s, pos[0])
        if not m:
            raise UserError(f'Rumus tidak valid dekat “{s[pos[0]:pos[0] + 10]}”.')
        pos[0] = m.end()
        return float(m.group())

    def term():
        v = factor()
        while peek() in ('*', '/'):
            op = s[pos[0]]
            pos[0] += 1
            r = factor()
            v = v * r if op == '*' else (v / r if r else 0.0)
        return v

    def expr():
        v = term()
        while peek() in ('+', '-'):
            op = s[pos[0]]
            pos[0] += 1
            r = term()
            v = v + r if op == '+' else v - r
        return v

    value = expr()
    if pos[0] != len(s):
        raise UserError('Rumus tidak valid: sisa teks tak terbaca.')
    return value


def month_end(d):
    nxt = d.replace(day=28) + timedelta(days=4)
    return nxt - timedelta(days=nxt.day)


class Evaluator:
    """Mengevaluasi laporan generik. Subkelas di handlers.py menimpa columns/lines untuk laporan khusus."""

    def __init__(self, report, options):
        self.report = report
        self.env = report.env
        self.options = options
        self.periods = options['_periods']
        self.company = self.env.company
        self.AML = self.env['account.move.line']
        self.masked = report._clickerp_masked_lines()
        if self.masked is not None:
            self.AML = self.AML.sudo()      # neraca yang barisnya hilang sebagian tidak seimbang; perusahaannya tetap dibatasi `base_domain`
        self._results = {}
        self._balances = {}
        self._accounts = {}
        self._active = set()
        self.group_names = {}
        self.lines_by_code = {l.code: l for l in report.line_ids if l.code}
        if len(set(self.env.companies.mapped('currency_id'))) > 1:
            raise UserError('Laporan v1 hanya mendukung perusahaan terpilih yang bermata uang sama.')
        self.currency = self.company.currency_id

    # ---------------------------------------------------------------- tanggal & domain
    def fy_start(self, d):
        return self.company.compute_fiscalyear_dates(d)['date_from']

    def scope_range(self, scope, p):
        df, dt = p['date_from'], p['date_to']
        if scope == 'from_beginning':
            return None, dt
        if scope == 'from_fiscalyear':
            return self.fy_start(dt), dt
        if scope == 'to_beginning_of_fiscalyear':
            return None, self.fy_start(dt) - timedelta(days=1)
        if scope == 'to_beginning_of_period':
            return None, (df or dt) - timedelta(days=1)
        return df, dt  # strict_range

    def base_domain(self):
        dom = [('company_id', 'in', self.env.companies.ids), ('display_type', 'not in', ('line_section', 'line_note'))]
        dom.append(('parent_state', 'in', ('posted', 'draft')) if self.options.get('include_draft') else ('parent_state', '=', 'posted'))
        if self.options.get('journal_ids'):
            dom.append(('journal_id', 'in', self.options['journal_ids']))
        return dom

    def shown_domain(self, domain):
        """Domain untuk rincian per baris: tanpa yang disamarkan."""
        return domain if self.masked is None else Domain(domain) & ~self.masked

    def masked_sums(self, domain, aggregates):
        """Jumlah baris yang disamarkan di `domain`, atau None bila tidak ada."""
        if self.masked is None:
            return None
        count, *values = self.AML._read_group(Domain(domain) & self.masked, [], ['__count', *aggregates])[0]
        return values if count else None

    def grouped(self, domain, field, aggregates, limit=None):
        """Kelompok per `field`. Pengelompokan selain akun menyebut orangnya, jadi yang disamarkan menjadi satu kelompok."""
        if self.masked is None or field == 'account_id':
            return self.AML._read_group(domain, [field], aggregates, limit=limit)
        rows, lump = self.AML._read_group(self.shown_domain(domain), [field], aggregates, limit=limit), self.masked_sums(domain, aggregates)
        return rows + ([(MASKED, *lump)] if lump else [])

    @staticmethod
    def date_domain(rng):
        df, dt = rng
        dom = []
        if df:
            dom.append(('date', '>=', df))
        if dt:
            dom.append(('date', '<=', dt))
        return dom

    # ---------------------------------------------------------------- format
    def fmt(self, value, figure='monetary', blank_if_zero=False):
        if value is None:
            return ''
        digits = self.currency.decimal_places
        if abs(value) < 0.5 * 10 ** -(digits if figure == 'monetary' else 2):
            value = 0.0
        if blank_if_zero and not value:
            return ''
        if figure == 'percentage':
            return f'{value:.1f}%'
        if figure == 'integer':
            return formatLang(self.env, value, digits=0)
        if figure == 'float':
            return formatLang(self.env, value, digits=2)
        return formatLang(self.env, value, digits=digits)

    # ---------------------------------------------------------------- akun
    def acc_info(self, ids):
        missing = [i for i in ids if i not in self._accounts]
        if missing:
            for rec in self.env['account.account'].browse(missing).read(['code', 'name']):
                self._accounts[rec['id']] = (rec['code'] or '', rec['name'] or '')
        return {i: self._accounts[i] for i in ids}

    def account_balances(self, rng):
        key = (rng[0], rng[1])
        if key not in self._balances:
            rows = self.AML._read_group(self.base_domain() + self.date_domain(rng), ['account_id'], ['balance:sum'])
            self._balances[key] = {acc.id: bal for acc, bal in rows}
        return self._balances[key]

    # ---------------------------------------------------------------- engine
    @staticmethod
    def line_groupby(line):
        raw = (line.user_groupby or line.groupby or '').split(',')[0].strip()
        return raw if raw and raw in line.env['account.move.line']._fields else ''

    def evaluate(self, expr, p):
        key = (expr.id, p)
        if key in self._results:
            return self._results[key]
        if key in self._active:
            raise UserError(f'Rumus melingkar pada baris “{expr.report_line_id.name}”.')
        self._active.add(key)
        try:
            fn = getattr(self, f'_eval_{expr.engine}', None)
            res = fn(expr, p) if fn else {'total': None, 'groups': {}, 'domain': None}
        finally:
            self._active.discard(key)
        self._results[key] = res
        return res

    @staticmethod
    def _gkey(v):
        return v.id if hasattr(v, 'id') else v

    def _remember(self, gb, v):
        key = self._gkey(v)
        if (gb, key) not in self.group_names:
            if not key:
                name = NO_GROUP
            elif key == MASKED:
                name = MASKED_NAME
            elif gb == 'account_id':
                code, nm = self.acc_info([key])[key]
                name = f'{code} {nm}'.strip()
            else:
                name = v.display_name if hasattr(v, 'display_name') else str(v)
            self.group_names[(gb, key)] = name
        return key

    def _eval_domain(self, expr, p):
        try:
            domain = ast.literal_eval(expr.formula)
        except (ValueError, SyntaxError) as exc:
            raise UserError(f'Domain tidak valid pada “{expr.report_line_id.name}”.') from exc
        rng = self.scope_range(expr.date_scope or 'strict_range', self.periods[p])
        full = list(domain) + self.base_domain() + self.date_domain(rng)
        sub = (expr.subformula or 'sum').strip()
        neg = sub.startswith('-')
        core = sub.lstrip('-')
        cond = 'pos' if core.endswith('_if_pos') else ('neg' if core.endswith('_if_neg') else None)
        measure = {'debit': 'debit', 'credit': 'credit', 'count_rows': '__count'}.get(core, 'balance')
        if core not in ('sum', 'sum_if_pos', 'sum_if_neg', 'debit', 'credit', 'count_rows'):
            raise UserError(f'Subformula “{sub}” tidak didukung.')
        agg = '__count' if measure == '__count' else f'{measure}:sum'
        gb = self.line_groupby(expr.report_line_id)

        def fin(v):
            v = v or 0.0
            if cond == 'pos' and v < 0:
                v = 0.0
            if cond == 'neg' and v > 0:
                v = 0.0
            return -v if neg else v

        groups, raw_total = {}, 0.0
        if gb:
            for row in self.grouped(full, gb, [agg], limit=MAX_GROUPS):
                k = self._remember(gb, row[0])
                groups[k] = fin(row[1])
                raw_total += row[1] or 0.0
        else:
            rows = self.AML._read_group(full, [], [agg])
            raw_total = (rows[0][0] if rows else 0.0) or 0.0
        return {'total': fin(raw_total), 'groups': groups, 'domain': full}

    def _eval_account_codes(self, expr, p):
        rng = self.scope_range(expr.date_scope or 'strict_range', self.periods[p])
        per_acc = self.account_balances(rng)
        info = self.acc_info(list(per_acc))
        total, groups, matched = 0.0, defaultdict(float), set()
        for term in (t for t in CODES_SPLIT.split(re.sub(r'\s+', '', expr.formula)) if t):
            m = CODES_TERM.match(term)
            if not m or m['prefix'].startswith('tag('):
                raise UserError(f'Rumus kode akun tidak didukung: {term}')
            sign = -1.0 if m['sign'] == '-' else 1.0
            excluded = [e for e in (m['excluded'] or '').split(',') if e]
            for aid, bal in per_acc.items():
                code = info[aid][0]
                if not code.startswith(m['prefix']) or any(code.startswith(e) for e in excluded):
                    continue
                if (m['bal'] == 'D' and bal <= 0) or (m['bal'] == 'C' and bal >= 0):
                    continue
                total += sign * bal
                groups[aid] += sign * bal
                matched.add(aid)
        for aid in groups:
            self.group_names.setdefault(('account_id', aid), f'{info[aid][0]} {info[aid][1]}'.strip())
        domain = [('account_id', 'in', sorted(matched))] + self.base_domain() + self.date_domain(rng)
        return {'total': total, 'groups': dict(groups), 'domain': domain}

    def _eval_external(self, expr, p):
        rng = self.scope_range(expr.date_scope or 'strict_range', self.periods[p])
        dom = [('target_report_expression_id', '=', expr.id), ('company_id', 'in', self.env.companies.ids)] + self.date_domain(rng)
        rows = self.env['account.report.external.value'].search(dom, order='date, id')
        total = (rows[-1].value if rows else 0.0) if expr.formula == 'most_recent' else sum(rows.mapped('value'))
        return {'total': total, 'groups': {}, 'domain': None}

    def _eval_aggregation(self, expr, p):
        formula = expr.formula.strip()
        if formula == 'sum_children':
            total = 0.0
            for child in expr.report_line_id.children_ids:
                e = child.expression_ids.filtered(lambda x: x.label == expr.label)[:1]
                if e:
                    total += self.evaluate(e, p)['total'] or 0.0
            return {'total': total, 'groups': {}, 'domain': None}

        def sub(m):
            line = self.lines_by_code.get(m['code'])
            if not line:
                raise UserError(f'Baris dengan kode “{m["code"]}” tidak ditemukan (rumus “{formula}”).')
            e = line.expression_ids.filtered(lambda x: x.label == m['label'])[:1]
            if not e:
                raise UserError(f'Ekspresi “{m["code"]}.{m["label"]}” tidak ada.')
            return f"({self.evaluate(e, p)['total'] or 0.0!r})"
        return {'total': safe_arith(REF.sub(sub, formula)), 'groups': {}, 'domain': None}

    # ---------------------------------------------------------------- keluaran
    def custom_actions(self):
        """Tombol aksi khusus laporan: [{'key','label'}]; dijalankan lewat do_<key>() pada kelas laporan."""
        return []

    def column_defs(self):
        cols = self.report.column_ids
        out = []
        if len(cols) == 1:
            for i, per in enumerate(self.periods):
                out.append({'label': per['label'], 'figure': cols.figure_type or 'monetary',
                            'expr_label': cols.expression_label, 'p': i, 'blank_if_zero': cols.blank_if_zero})
        else:
            for c in cols:
                out.append({'label': c.name, 'sub': self.periods[0]['label'], 'figure': c.figure_type or 'monetary',
                            'expr_label': c.expression_label, 'p': 0, 'blank_if_zero': c.blank_if_zero})
        return out

    def _expr(self, line, label):
        return line.expression_ids.filtered(lambda e: e.label == label)[:1]

    def _cell(self, expr, p, col, group=None, gb=None):
        if not expr:
            return {'raw': None, 'text': '', 'figure': col['figure'], 'audit': None}
        res = self.evaluate(expr, p)
        v = res['groups'].get(group, 0.0) if group is not None else res['total']
        fig = expr.figure_type or col['figure']
        audit = None
        if expr.engine in ('domain', 'account_codes', 'external') and res['domain'] is not None:
            audit = {'e': expr.id, 'p': p, 'g': [gb or 'account_id', group] if group is not None else None}
        return {'raw': v, 'text': self.fmt(v, fig, col['blank_if_zero'] or expr.blank_if_zero), 'figure': fig, 'audit': audit}

    def build_lines(self):
        cols = self.column_defs()
        out = []
        for line in self.report.line_ids.filtered(lambda l: not l.parent_id).sorted('sequence'):
            self._emit(line, 0, None, cols, out)
        return out

    def _emit(self, line, level, parent, cols, out):
        lid = f'l{line.id}'
        cells = [self._cell(self._expr(line, c['expr_label']), c['p'], c) for c in cols]
        sub = []
        for child in line.children_ids.sorted('sequence'):
            self._emit(child, level + 1, lid, cols, sub)
        groups = self._group_lines(line, level + 1, lid, cols)
        nonzero = lambda cs: any(c['raw'] and abs(c['raw']) >= 0.005 for c in cs)  # noqa: E731
        if line.hide_if_zero and not nonzero(cells) and not any(nonzero(s['columns']) for s in sub + groups):
            return
        out.append({'id': lid, 'name': line.name, 'level': level, 'parent': parent, 'columns': cells,
                    'foldable': bool(sub or groups), 'folded': bool(groups) and not sub and not self.options.get('unfold_all'),
                    'bold': bool(sub) or level == 0})
        out.extend(sub)
        for g in groups:
            g['hidden_default'] = not self.options.get('unfold_all')
        out.extend(groups)

    def _group_lines(self, line, level, parent, cols):
        gb = self.line_groupby(line)
        if not gb:
            return []
        keys = set()
        exprs = {}
        for c in cols:
            e = self._expr(line, c['expr_label'])
            exprs[(c['expr_label'])] = e
            if e and e.engine in ('domain', 'account_codes'):
                keys |= set(self.evaluate(e, c['p'])['groups'])
        rows = []
        for key in keys:
            cells = []
            for c in cols:
                e = exprs[c['expr_label']]
                cells.append(self._cell(e, c['p'], c, group=key, gb=gb) if e and e.engine in ('domain', 'account_codes')
                             else {'raw': None, 'text': '', 'figure': c['figure'], 'audit': None})
            if any(x['raw'] and abs(x['raw']) >= 0.005 for x in cells):
                rows.append({'id': f'l{line.id}|{gb}:{key}', 'name': self.group_names.get((gb, key), str(key)), 'level': level,
                             'parent': parent, 'columns': cells, 'foldable': False, 'folded': False, 'bold': False})
        rows.sort(key=lambda r: r['name'])
        return rows

    # ---------------------------------------------------------------- drill-down
    def audit_action(self, token):
        expr = self.env['account.report.expression'].browse(int(token['e'])).exists()
        if not expr or expr.report_line_id.report_id != self.report:
            raise UserError('Ekspresi tidak ditemukan pada laporan ini.')
        res = self.evaluate(expr, int(token['p']))
        domain = list(res['domain'] or [])
        if token.get('g') and token['g'][1] == MASKED:
            raise UserError('Rincian gaji dan karyawan tidak ditampilkan untuk peran Anda.')
        if token.get('g'):
            domain.append((token['g'][0], '=', token['g'][1]))
        return {'type': 'ir.actions.act_window', 'name': f'{expr.report_line_id.name}', 'res_model': 'account.move.line',
                'views': [[False, 'list'], [False, 'form']], 'domain': domain, 'context': {'search_default_posted': 0}}
