"""Saran gabungan: satu transfer untuk beberapa faktur, persis sama, dikurangi PPh yang dipotong pelanggan, atau dikurangi biaya transfer.

Hanya menyarankan. Pilihannya masuk ke panel yang sama dengan pilihan manual, dan tetap divalidasi orang. Potongan PPh ditambahkan modul lain
lewat `_clickerp_deduction_rules`."""
from odoo import models

from .bank_rec import RECV_PAY

MAX_ITEMS = 40     # faktur terbuka tertua yang ikut dicoba
MAX_SIZE = 8       # faktur per transfer
MAX_STEPS = 40000  # langkah pencarian; sesudah itu berhenti dan mengaku belum lengkap
MAX_FOUND = 60
MAX_SHOWN = 5
RANK = {'exact': 0, 'tax': 1, 'fee': 2}


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    # ------------------------------------------------------------------ titik ekstensi
    def _clickerp_deduction_rules(self, items):
        """Potongan yang mungkin diambil pelanggan: [{'label', 'account_id', 'account', ..., 'amounts': {id item: rupiah}}].
        Item yang tidak ada di `amounts` tidak dapat dipotong dengan aturan itu."""
        return []

    # ------------------------------------------------------------------ mencari
    def _clickerp_combo_partner(self):
        self.ensure_one()
        if self.partner_id:
            return self.partner_id.commercial_partner_id
        mentioned = self.env['account.move.line'].search(self._clickerp_dom([('account_id.account_type', 'in', RECV_PAY)]), order='date desc, id desc', limit=300)
        partners = mentioned.filtered(self._clickerp_label_matches).partner_id.commercial_partner_id
        return partners if len(partners) == 1 else partners.browse()

    def _clickerp_combo_items(self):
        partner = self._clickerp_combo_partner()
        if not partner:
            return self.env['account.move.line']
        inbound = self.amount > 0
        return self.env['account.move.line'].search(self._clickerp_dom([
            ('partner_id', 'child_of', partner.id), ('currency_id', '=', self.company_id.currency_id.id),
            ('account_id.account_type', '=', 'asset_receivable' if inbound else 'liability_payable'),
            ('amount_residual', '>' if inbound else '<', 0)]), order='date_maturity, date, id', limit=MAX_ITEMS)

    def _clickerp_subsets(self, values, low, high):
        """Himpunan indeks yang jumlahnya di antara `low` dan `high` (satuan terkecil mata uang); diakhiri None bila pencariannya dihentikan."""
        order = sorted(range(len(values)), key=lambda i: -values[i])
        tail = [0] * (len(order) + 1)
        for i in range(len(order) - 1, -1, -1):
            tail[i] = tail[i + 1] + values[order[i]]
        steps, stack = 0, [(0, 0, ())]
        while stack:
            steps += 1
            if steps > MAX_STEPS:
                yield None
                return
            start, total, chosen = stack.pop()
            if chosen and low <= total <= high:
                yield chosen
            if len(chosen) == MAX_SIZE:
                continue
            for i in range(len(order) - 1, start - 1, -1):
                value = values[order[i]]
                if total + value <= high and total + tail[i] >= low:
                    stack.append((i + 1, total + value, chosen + (order[i],)))

    def clickerp_combos(self):
        """{'combos': [...], 'more': ada kemungkinan lain, 'ambiguous': beberapa yang sama kuatnya}."""
        self.ensure_one()
        empty, cc, company = {'combos': [], 'more': False, 'ambiguous': False}, self.company_id.currency_id, self.company_id
        if self.is_reconciled or self._clickerp_currency() != cc or cc.is_zero(self.amount) or not cc.is_zero(self.amount - self._clickerp_paid_now()):
            return empty
        items = self._clickerp_combo_items()
        if not items:
            return empty
        unit = cc.rounding
        cents = lambda amount: round(abs(amount) / unit)
        target, inbound = cents(self.amount), self.amount > 0
        fee_account = company.clickerp_bank_fee_account_id
        fee = cents(company.clickerp_bank_fee_max) if fee_account else 0
        values = [cents(aml.amount_residual) for aml in items]
        rules = self._clickerp_deduction_rules(items) if inbound else []
        parts = [[cents(rule['amounts'][aml.id]) if aml.id in rule['amounts'] else None for aml in items] for rule in rules]
        # Uang masuk kurang dari fakturnya; uang keluar lebih besar dari tagihannya karena biaya transfer.
        rate = max((part / value for row in parts for part, value in zip(row, values) if part and value), default=0.0)
        slack = cents(1)   # pelanggan boleh membulatkan PPh per faktur sampai satu rupiah
        low, high = (target, max(target + fee, int((target + slack * MAX_SIZE) / (1 - min(rate, 0.5))) if rate else target)) if inbound else (target - fee, target)
        found, complete = [], True
        for chosen in self._clickerp_subsets(values, low, high):
            if chosen is None or len(found) >= MAX_FOUND:
                complete = False
                break
            gap = sum(values[i] for i in chosen) - target
            if not gap:
                if len(chosen) > 1:   # satu faktur yang persis sama sudah ada di Saran
                    found.append((chosen, 'exact', None))
                continue
            for rule, row in zip(rules, parts):
                if gap > 0 and all(row[i] is not None for i in chosen) and abs(sum(row[i] for i in chosen) - gap) <= slack * len(chosen):
                    found.append((chosen, 'tax', {key: value for key, value in rule.items() if key != 'amounts'}))
                    break
            else:
                if fee and abs(gap) <= fee:
                    found.append((chosen, 'fee', {'label': 'Biaya transfer', 'account_id': fee_account.id, 'account': f'{fee_account.code} {fee_account.name}'}))
        combos = []
        for chosen, kind, deduction in found:
            amls = items.browse([items[i].id for i in sorted(chosen)])
            total = abs(sum(amls.mapped('amount_residual')))
            mentioned = sum(self._clickerp_label_matches(aml) for aml in amls)
            combos.append(((mentioned != len(amls), RANK[kind], -mentioned), len(amls), {
                'key': ','.join(str(i) for i in amls.ids), 'kind': kind, 'items': [self._clickerp_item(aml) for aml in amls],
                'total': total, 'amount': abs(self.amount), 'gap': cc.round(total - abs(self.amount)), 'deduction': deduction, 'mentioned': mentioned}))
        combos.sort(key=lambda combo: combo[:2])
        best = [combo for combo in combos if combo[0] == combos[0][0]]
        for _rank, _size, combo in combos:
            combo['confidence'] = 'low'
        if len(best) == 1 and complete:
            best[0][2]['confidence'] = 'high' if best[0][2]['mentioned'] or best[0][2]['kind'] == 'exact' else 'medium'
        return {'combos': [combo for _rank, _size, combo in combos[:MAX_SHOWN]], 'more': not complete or len(combos) > MAX_SHOWN, 'ambiguous': len(best) > 1 or not complete}

    def _clickerp_paid_now(self):
        """Bagian transaksi yang belum dicocokkan, bertanda seperti jumlah transaksinya."""
        return -self._clickerp_open()[1]
