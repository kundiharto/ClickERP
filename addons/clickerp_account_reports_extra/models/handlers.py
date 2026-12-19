"""Laporan Arus Kas (metode langsung) dan Laporan Pajak.

Arus kas v1: setiap pergerakan pada akun kas/bank diklasifikasikan menurut jenis akun lawan (counterpart) pada entri yang sama:
 • Investasi  : aset tetap / aset tidak lancar
 • Pendanaan  : ekuitas dan kewajiban tidak lancar (pinjaman) / kartu kredit
 • Operasi    : lainnya (piutang, hutang, pendapatan, beban, pajak, akun transit pembayaran)
Entri kas dipecah proporsional bila lawannya lebih dari satu kategori. Pelunasan faktur lewat akun transit
(pembayaran → rekonsiliasi bank) diklasifikasikan Operasi — pendekatan v1 yang dicatat di docs/KESENJANGAN.md.
"""
from collections import defaultdict

from odoo import fields, models
from odoo.addons.clickerp_account_reports.models import handlers as H
from odoo.addons.clickerp_account_reports.models.engine import Evaluator
from odoo.exceptions import UserError

INVEST = ('asset_fixed', 'asset_non_current')
FINANCE = ('equity', 'equity_unaffected', 'liability_non_current', 'liability_credit_card')
CASH = ('asset_cash',)


class AccountReport(models.Model):
    _inherit = 'account.report'

    clickerp_handler = fields.Selection(selection_add=[('cash_flow', 'Laporan Arus Kas'), ('tax_report', 'Laporan Pajak')],
                                        ondelete={'cash_flow': 'set null', 'tax_report': 'set null'})


class CashFlow(Evaluator):
    SECTIONS = [('operating', 'Arus Kas dari Aktivitas Operasi'), ('investing', 'Arus Kas dari Aktivitas Investasi'), ('financing', 'Arus Kas dari Aktivitas Pendanaan')]

    def column_defs(self):
        return [{'label': 'Jumlah', 'sub': self.periods[0]['label'], 'figure': 'monetary'}]

    @staticmethod
    def _category(account_type):
        if account_type in INVEST:
            return 'investing'
        if account_type in FINANCE:
            return 'financing'
        return 'operating'

    def _cash_lines(self, date_from, date_to):
        return self.AML.search(self.base_domain() + [('account_id.account_type', '=', 'asset_cash')] + self.date_domain((date_from, date_to)))

    def _balance_cash(self, upto):
        dom = self.base_domain() + [('account_id.account_type', '=', 'asset_cash'), ('date', '<=', upto)]
        data = self.AML._read_group(dom, [], ['balance:sum'])
        return data[0][0] or 0.0

    def _classified(self):
        """{kategori: {nama_akun_lawan: jumlah}} dan peta audit {kategori: [move_ids]}."""
        p = self.periods[0]
        res = {k: defaultdict(float) for k, _ in self.SECTIONS}
        moves = {k: set() for k, _ in self.SECTIONS}
        for cash in self._cash_lines(p['date_from'], p['date_to']):
            others = cash.move_id.line_ids.filtered(lambda l: l.account_id.account_type not in CASH and l.display_type not in ('line_section', 'line_note'))
            weight = sum(abs(o.balance) for o in others)
            if not weight:
                res['operating']['Tidak terklasifikasi'] += cash.balance
                moves['operating'].add(cash.move_id.id)
                continue
            for o in others:
                share = cash.balance * abs(o.balance) / weight
                cat = self._category(o.account_id.account_type)
                res[cat][o.account_id.display_name] += share
                moves[cat].add(cash.move_id.id)
        return res, moves

    def build_lines(self):
        p = self.periods[0]
        res, moves = self._classified()
        out = []
        opening = self._balance_cash(p['date_from'] - __import__('datetime').timedelta(days=1)) if p['date_from'] else 0.0
        out.append({'id': 'open', 'name': 'Kas dan setara kas pada awal periode', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._cell(self, opening)]})
        net = 0.0
        for key, title in self.SECTIONS:
            total = sum(res[key].values())
            net += total
            out.append({'id': key, 'name': title, 'level': 0, 'parent': None, 'foldable': bool(res[key]), 'folded': True, 'bold': True, 'lazy': True,
                        'unfold_token': {'k': 'section', 'id': key}, 'columns': [H._cell(self, total, audit={'k': 'section', 'id': key})]})
        out.append({'id': 'net', 'name': 'Kenaikan (penurunan) bersih kas dan setara kas', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._cell(self, net)]})
        out.append({'id': 'close', 'name': 'Kas dan setara kas pada akhir periode', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._cell(self, opening + net)]})
        return out

    def unfold(self, token):
        res, _m = self._classified()
        key = token['id']
        return [{'id': f'{key}|{i}', 'name': name, 'level': 1, 'parent': key, 'foldable': False, 'folded': False, 'bold': False, 'columns': [H._cell(self, amt)]}
                for i, (name, amt) in enumerate(sorted(res[key].items())) if abs(amt) >= 0.005]

    def audit_action(self, token):
        if token.get('k') != 'section':
            raise UserError('Token drill-down tidak dikenal.')
        _r, moves = self._classified()
        return {'type': 'ir.actions.act_window', 'name': dict(self.SECTIONS)[token['id']], 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', sorted(moves[token['id']]))]}


class TaxReport(Evaluator):
    """Dasar pengenaan & jumlah pajak per kode pajak, dipisah Penjualan / Pembelian."""
    SECTIONS = [('sale', 'Pajak Keluaran (Penjualan)'), ('purchase', 'Pajak Masukan (Pembelian)')]

    def column_defs(self):
        sub = self.periods[0]['label']
        return [{'label': 'Dasar Pengenaan', 'sub': sub, 'figure': 'monetary'}, {'label': 'Pajak', 'sub': '', 'figure': 'monetary'}]

    def _data(self):
        p = self.periods[0]
        dom = self.base_domain() + self.date_domain((p['date_from'], p['date_to']))
        tax_lines = self.AML._read_group(dom + [('tax_line_id', '!=', False)], ['tax_line_id'], ['balance:sum'])
        taxes = {}
        for tax, bal in tax_lines:
            taxes[tax.id] = {'tax': tax, 'tax_amount': bal, 'base': 0.0}
        base_lines = self.AML.search(dom + [('tax_ids', '!=', False)])
        for l in base_lines:
            for t in l.tax_ids:
                taxes.setdefault(t.id, {'tax': t, 'tax_amount': 0.0, 'base': 0.0})['base'] += l.balance
        return taxes

    def _signed(self, kind, v):
        return -v if kind == 'sale' else v          # pajak keluaran bersaldo kredit → tampil positif

    def build_lines(self):
        taxes = self._data()
        out = []
        for kind, title in self.SECTIONS:
            items = [d for d in taxes.values() if d['tax'].type_tax_use == kind]
            tb = sum(self._signed(kind, d['base']) for d in items)
            ta = sum(self._signed(kind, d['tax_amount']) for d in items)
            out.append({'id': kind, 'name': title, 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                        'columns': [H._cell(self, tb), H._cell(self, ta)]})
            for d in sorted(items, key=lambda x: x['tax'].name):
                out.append({'id': f'{kind}|{d["tax"].id}', 'name': d['tax'].display_name, 'level': 1, 'parent': kind, 'foldable': False, 'folded': False, 'bold': False,
                            'columns': [H._cell(self, self._signed(kind, d['base']), audit={'k': 'tax', 'id': d['tax'].id, 'part': 'base'}),
                                        H._cell(self, self._signed(kind, d['tax_amount']), audit={'k': 'tax', 'id': d['tax'].id, 'part': 'tax'})]})
        pay = sum(self._signed('sale', d['tax_amount']) for d in taxes.values() if d['tax'].type_tax_use == 'sale') \
            - sum(self._signed('purchase', d['tax_amount']) for d in taxes.values() if d['tax'].type_tax_use == 'purchase')
        out.append({'id': 'net', 'name': 'Pajak yang harus dibayar (keluaran − masukan)', 'level': 0, 'parent': None, 'foldable': False, 'folded': False, 'bold': True,
                    'columns': [H._blank(), H._cell(self, pay)]})
        return out

    def audit_action(self, token):
        if token.get('k') != 'tax':
            raise UserError('Token drill-down tidak dikenal.')
        p = self.periods[0]
        dom = self.base_domain() + self.date_domain((p['date_from'], p['date_to']))
        dom += [('tax_line_id', '=', token['id'])] if token['part'] == 'tax' else [('tax_ids', 'in', [token['id']])]
        return {'type': 'ir.actions.act_window', 'name': 'Item Jurnal', 'res_model': 'account.move.line', 'view_mode': 'list,form', 'domain': dom}


H.HANDLERS['cash_flow'] = CashFlow
H.HANDLERS['tax_report'] = TaxReport
