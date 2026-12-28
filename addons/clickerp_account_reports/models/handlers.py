"""Penangan laporan khusus (tidak bisa diungkapkan lewat rumus generik): Buku Besar, Neraca Saldo,
Buku Besar Mitra, Umur Piutang/Hutang. Memakai pembantu Evaluator (domain dasar, tanggal, format)."""
from collections import defaultdict
from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.fields import Domain

from .engine import MASKED, MASKED_NAME, NO_GROUP, Evaluator

PAGE = 80
RECV_PAY = ('asset_receivable', 'liability_payable')


def _cell(ev, value, figure='monetary', audit=None, blank_if_zero=False):
    return {'raw': value, 'text': ev.fmt(value, figure, blank_if_zero), 'figure': figure, 'audit': audit}


def _blank():
    return {'raw': None, 'text': '', 'figure': 'monetary', 'audit': None}


class LedgerBase(Evaluator):
    """Dasar Buku Besar / Neraca Saldo / Buku Besar Mitra: satu baris per kelompok (akun atau mitra)."""
    group_field = 'account_id'
    extra_domain = []
    unfoldable = True

    def column_defs(self):
        sub = self.periods[0]['label']
        return [{'label': 'Saldo awal', 'sub': '', 'figure': 'monetary'}, {'label': 'Debit', 'sub': sub, 'figure': 'monetary'},
                {'label': 'Kredit', 'sub': sub, 'figure': 'monetary'}, {'label': 'Saldo akhir', 'sub': '', 'figure': 'monetary'}]

    def _gname(self, key):
        if self.group_field == 'account_id':
            code, name = self.acc_info([key])[key]
            return f'{code} {name}'.strip()
        return self.group_names.get((self.group_field, key), NO_GROUP)

    def _opening_map(self, df):
        out = defaultdict(float)
        if not df:
            return out
        before = df - timedelta(days=1)
        base = self.base_domain() + self.extra_domain
        if self.group_field == 'account_id':
            sets = [base + [('account_id.include_initial_balance', '=', True), ('date', '<=', before)]]
            fy = self.fy_start(df)
            if fy <= before:
                sets.append(base + [('account_id.include_initial_balance', '=', False), ('date', '>=', fy), ('date', '<=', before)])
        else:
            sets = [base + [('date', '<=', before)]]
        for dom in sets:
            for rec, bal in self.grouped(dom, self.group_field, ['balance:sum']):
                out[self._remember_g(rec)] += bal or 0.0
        return out

    def _remember_g(self, rec):
        key = rec.id if hasattr(rec, 'id') else rec
        self.group_names[(self.group_field, key)] = MASKED_NAME if key == MASKED else rec.display_name if (hasattr(rec, 'display_name') and key) else NO_GROUP
        return key

    def _rows(self):
        p = self.periods[0]
        df, dt = p['date_from'], p['date_to']
        opening = self._opening_map(df)
        dom = self.base_domain() + self.extra_domain + self.date_domain((df, dt))
        movement = {}
        for rec, deb, cred in self.grouped(dom, self.group_field, ['debit:sum', 'credit:sum']):
            movement[self._remember_g(rec)] = (deb or 0.0, cred or 0.0)
        rows = []
        for k in set(opening) | set(movement):
            o = opening.get(k, 0.0)
            d, c = movement.get(k, (0.0, 0.0))
            if abs(o) < 0.005 and abs(d) < 0.005 and abs(c) < 0.005:
                continue
            rows.append((k, o, d, c))
        rows.sort(key=lambda r: self._gname(r[0]))
        return rows

    def build_lines(self):
        out, tot = [], [0.0, 0.0, 0.0, 0.0]
        for k, o, d, c in self._rows():
            closing = o + d - c
            tot = [tot[0] + o, tot[1] + d, tot[2] + c, tot[3] + closing]
            line = {'id': f'g{k}', 'name': self._gname(k), 'level': 0, 'parent': None, 'foldable': self.unfoldable,
                    'folded': self.unfoldable, 'bold': False, 'lazy': self.unfoldable,
                    'columns': [_cell(self, o), _cell(self, d, audit={'k': 'grp', 'id': k}),
                                _cell(self, c, audit={'k': 'grp', 'id': k}), _cell(self, closing)]}
            if self.unfoldable:
                line['unfold_token'] = {'k': 'grp', 'id': k, 'off': 0, 'run': None}
            if k == MASKED:      # tidak bisa dibuka, dan angkanya tidak menuju daftar barisnya
                line.update(foldable=False, folded=False, lazy=False)
                line.pop('unfold_token', None)
                for cell in line['columns']:
                    cell['audit'] = None
            out.append(line)
        out.append({'id': 'total', 'name': 'Total', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [_cell(self, v) for v in tot]})
        return out

    def _group_domain(self, key):
        return [(self.group_field, '=', key)]

    def _line_name(self, r):
        parts = [str(r.date), r.move_name or '']
        if self.group_field == 'account_id' and r.partner_id:
            parts.append(r.partner_id.display_name)
        if self.group_field == 'partner_id':
            parts.append(r.account_id.code or '')
        lbl = r.name or ''
        return ' · '.join(x for x in parts if x) + (f' — {lbl}' if lbl and lbl != '/' and lbl != r.move_name else '')

    def unfold(self, token):
        key, off = token['id'], int(token.get('off') or 0)
        if key == MASKED:
            raise UserError('Rincian gaji dan karyawan tidak ditampilkan untuk peran Anda.')
        p = self.periods[0]
        run = token.get('run')
        if run is None:
            run = self._opening_map(p['date_from']).get(key, 0.0)
        dom = self.base_domain() + self.extra_domain + self._group_domain(key) + self.date_domain((p['date_from'], p['date_to']))
        recs = self.AML.search(self.shown_domain(dom), order='date, id', limit=PAGE + 1, offset=off)
        parent = f'g{key}'
        out = []
        if off == 0:
            out.append({'id': f'{parent}|open', 'name': 'Saldo awal', 'level': 1, 'parent': parent, 'foldable': False, 'folded': False,
                        'bold': False, 'columns': [_blank(), _blank(), _blank(), _cell(self, run)]})
            lump = self.masked_sums(dom, ['balance:sum', 'debit:sum', 'credit:sum'])
            if lump:
                balance, debit, credit = lump
                run += balance
                out.append({'id': f'{parent}|{MASKED}', 'name': MASKED_NAME, 'level': 1, 'parent': parent, 'foldable': False, 'folded': False, 'bold': False,
                            'columns': [_blank(), _cell(self, debit, blank_if_zero=True), _cell(self, credit, blank_if_zero=True), _cell(self, run)]})
        for r in recs[:PAGE]:
            run += r.balance
            out.append({'id': f'{parent}|m{r.id}', 'name': self._line_name(r), 'level': 1, 'parent': parent, 'foldable': False,
                        'folded': False, 'bold': False,
                        'columns': [_blank(), _cell(self, r.debit, blank_if_zero=True), _cell(self, r.credit, blank_if_zero=True),
                                    _cell(self, run, audit={'k': 'move', 'id': r.move_id.id})]})
        if len(recs) > PAGE:
            out.append({'id': f'{parent}|more{off + PAGE}', 'name': 'Muat lebih banyak…', 'level': 1, 'parent': parent,
                        'foldable': False, 'folded': False, 'bold': False, 'kind': 'load_more',
                        'unfold_token': {'k': 'grp', 'id': key, 'off': off + PAGE, 'run': run},
                        'columns': [_blank(), _blank(), _blank(), _blank()]})
        return out

    def audit_action(self, token):
        k = token.get('k')
        if k == 'move':
            return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': int(token['id']),
                    'views': [[False, 'form']], 'target': 'current'}
        if k == 'grp':
            p = self.periods[0]
            dom = self.base_domain() + self.extra_domain + self._group_domain(token['id']) + self.date_domain((p['date_from'], p['date_to']))
            return {'type': 'ir.actions.act_window', 'name': self._gname(token['id']), 'res_model': 'account.move.line',
                    'views': [[False, 'list'], [False, 'form']], 'domain': dom}
        raise UserError('Token drill-down tidak dikenal.')


class GeneralLedger(LedgerBase):
    pass


class TrialBalance(LedgerBase):
    unfoldable = False

    def _unallocated_earnings(self):
        """Hasil akun laba-rugi tahun-tahun fiskal sebelumnya yang belum ditutup ke laba ditahan.
        Akun laba-rugi direset tiap tahun fiskal, jadi tanpa baris ini neraca saldo tidak seimbang."""
        df = self.periods[0]['date_from']
        if not df:
            return 0.0
        dom = self.base_domain() + [('account_id.include_initial_balance', '=', False), ('date', '<', self.fy_start(df))]
        rows = self.AML._read_group(dom, [], ['balance:sum'])
        return (rows[0][0] if rows else 0.0) or 0.0

    def build_lines(self):
        out = super().build_lines()
        s = self._unallocated_earnings()
        if abs(s) >= 0.005:
            total = out.pop()
            cols = total['columns']
            row = {'id': 'unalloc', 'name': 'Laba ditahan belum dialokasikan (tahun sebelumnya)', 'level': 0, 'parent': None,
                   'foldable': False, 'folded': False, 'bold': False,
                   'columns': [_cell(self, s), _cell(self, 0.0, blank_if_zero=True), _cell(self, 0.0, blank_if_zero=True), _cell(self, s)]}
            out.append(row)
            total['columns'] = [_cell(self, cols[0]['raw'] + s), cols[1], cols[2], _cell(self, cols[3]['raw'] + s)]
            out.append(total)
        return out


class PartnerLedger(LedgerBase):
    group_field = 'partner_id'
    extra_domain = [('account_id.account_type', 'in', RECV_PAY)]


class Aged(Evaluator):
    """Umur piutang/hutang per mitra, sebagai-dari tanggal (memperhitungkan pelunasan setelah tanggal itu)."""
    account_type = 'asset_receivable'
    BUCKETS = [('Belum jatuh tempo', None, 0), ('1–30', 1, 30), ('31–60', 31, 60), ('61–90', 61, 90), ('91–120', 91, 120), ('> 120', 121, None)]

    def column_defs(self):
        sub = f"per {self.periods[0]['date_to']}"
        return [{'label': b[0], 'sub': sub if i == 0 else '', 'figure': 'monetary'} for i, b in enumerate(self.BUCKETS)] + \
               [{'label': 'Total', 'sub': '', 'figure': 'monetary'}]

    def _items(self):
        dt = self.periods[0]['date_to']
        dom = self.base_domain() + [('account_id.account_type', '=', self.account_type), ('date', '<=', dt)]
        if dt >= fields.Date.context_today(self.env['res.users']):
            dom.append(('reconciled', '=', False))  # percepat: sampai hari ini hanya baris yang masih terbuka
        recs = self.AML.search(dom)
        ids = recs.ids
        PR = self.env['account.partial.reconcile'].sudo(self.AML.env.su)
        deb = {r.id: v for r, v in PR._read_group([('debit_move_id', 'in', ids), ('max_date', '<=', dt)], ['debit_move_id'], ['amount:sum'])}
        cre = {r.id: v for r, v in PR._read_group([('credit_move_id', 'in', ids), ('max_date', '<=', dt)], ['credit_move_id'], ['amount:sum'])}
        sign = 1.0 if self.account_type == 'asset_receivable' else -1.0
        out = []
        for r in recs:
            residual = sign * (r.balance - deb.get(r.id, 0.0) + cre.get(r.id, 0.0))
            if abs(residual) >= 0.005:
                out.append((r, residual))
        return out, dt

    def _is_masked(self, items):
        """Baris yang rinciannya disamarkan di antara `items`."""
        return self.AML.browse() if self.masked is None else self.AML.search(Domain('id', 'in', [r.id for r, _amount in items]) & self.masked)

    def _bucket(self, days):
        for i, (_n, lo, hi) in enumerate(self.BUCKETS):
            if (lo is None or days >= lo) and (hi is None or days <= hi):
                return i
        return 0

    def build_lines(self):
        items, dt = self._items()
        per_partner = defaultdict(lambda: [0.0] * 6)
        masked = self._is_masked(items)
        for r, amount in items:
            due = r.date_maturity or r.date
            key = MASKED if r in masked else r.partner_id.id
            per_partner[key][self._bucket((dt - due).days)] += amount
            self.group_names[('partner_id', key)] = MASKED_NAME if r in masked else r.partner_id.display_name or NO_GROUP
        out, tot = [], [0.0] * 6
        for pid in sorted(per_partner, key=lambda k: self.group_names[('partner_id', k)]):
            vals = per_partner[pid]
            tot = [a + b for a, b in zip(tot, vals)]
            shown = pid != MASKED
            out.append({'id': f'p{pid}', 'name': self.group_names[('partner_id', pid)], 'level': 0, 'parent': None, 'foldable': shown,
                        'folded': shown, 'bold': False, 'lazy': shown, **({'unfold_token': {'k': 'partner', 'id': pid}} if shown else {}),
                        'columns': [_cell(self, v, blank_if_zero=True) for v in vals] + [_cell(self, sum(vals))]})
        out.append({'id': 'total', 'name': 'Total', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [_cell(self, v) for v in tot] + [_cell(self, sum(tot))]})
        return out

    def unfold(self, token):
        pid = token['id']
        items, dt = self._items()
        masked = self._is_masked(items)
        items = [(r, amount) for r, amount in items if r not in masked]
        out = []
        for r, amount in sorted(((r, a) for r, a in items if (r.partner_id.id or False) == (pid or False)),
                                key=lambda x: (x[0].date_maturity or x[0].date, x[0].id)):
            due = r.date_maturity or r.date
            cells = [_blank() for _ in range(6)]
            cells[self._bucket((dt - due).days)] = _cell(self, amount, audit={'k': 'move', 'id': r.move_id.id})
            out.append({'id': f'p{pid}|m{r.id}', 'name': f"{r.move_name or ''} · jatuh tempo {due}", 'level': 1, 'parent': f'p{pid}',
                        'foldable': False, 'folded': False, 'bold': False, 'columns': cells + [_cell(self, amount)]})
        return out

    def audit_action(self, token):
        if token.get('k') == 'move':
            return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': int(token['id']),
                    'views': [[False, 'form']], 'target': 'current'}
        raise UserError('Token drill-down tidak dikenal.')


class AgedPayable(Aged):
    account_type = 'liability_payable'


HANDLERS = {'general_ledger': GeneralLedger, 'trial_balance': TrialBalance, 'partner_ledger': PartnerLedger,
            'aged_receivable': Aged, 'aged_payable': AgedPayable}


def make_report(report, options):
    cls = HANDLERS.get(report.clickerp_handler) or Evaluator
    return cls(report, options)
