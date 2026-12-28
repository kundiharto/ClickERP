"""Dari mana uang masuk dan keluar dalam beberapa minggu ke depan.

Tiap sumber mengembalikan daftar butir. Yang dihitung hanya yang sudah menjadi janji: dokumen yang terbuka, gaji beserta setorannya, pajak, angsuran, dan pengeluaran
rutin. Penjualan yang belum terjadi tidak ditebak. Gaji selalu berupa jumlah semua orang. Semua angka dalam mata uang perusahaan; masuk bertanda plus."""
from collections import defaultdict
from datetime import timedelta
from statistics import median

from dateutil.relativedelta import relativedelta

from odoo import api, models
from odoo.tools import format_date

OVERDUE_GAP = (7, 28)          # yang sudah lewat perkiraannya: dianggap dibayar sekian hari lagi (biasa, hati-hati)
ENOUGH = 3                     # faktur lunas paling sedikit sebelum kebiasaan bayar seorang pelanggan dipercaya
BILL_NEAR = {'once': 14, 'week': 3, 'month': 14, 'quarter': 30, 'year': 60}     # tagihan sedekat ini menggantikan pengeluaran rutinnya
MONTHS_BACK = 6


def month_end(day):
    return day + relativedelta(day=31)


class CashSources(models.AbstractModel):
    _name = 'clickerp.cash.sources'
    _description = 'Sumber Prakiraan Arus Kas'

    @api.model
    def _item(self, kind, key, label, amount, due, date=None, careful=None, partner='', model='', res_id=0, counted=True, why=''):
        date = date or due
        return {'kind': kind, 'key': key, 'label': label, 'partner': partner, 'amount': amount, 'due': due, 'date': date, 'careful': careful or date, 'model': model, 'res_id': res_id,
                'counted': counted, 'why': why, 'changed_by': False}

    @api.model
    def _month(self, day):
        return format_date(self.env, day, lang_code='id_ID', date_format='MMMM y')

    @api.model
    def _collect(self, plan, today, end):
        """Semua butir sampai `end`. Dijalankan dengan hak sistem; pemanggilnya sudah memeriksa siapa yang boleh melihat."""
        items, advances = self._from_ledger(plan, today)
        return [*items, *self._from_transit(plan, today), *self._from_purchases(plan, today, advances), *self._from_payroll(plan, today, end), *self._from_severance(plan, today), *self._from_deposits(plan, today, end),
                *self._from_taxes(plan, today), *self._from_loans(plan, today, end), *self._from_routines(plan, today, end)]

    # ------------------------------------------------------------------ piutang dan utang
    @api.model
    def _slip_moves(self, company):
        """Entri gaji dan tagihan hak akhir. Utangnya dihitung dari dokumennya, supaya tidak dua kali dan tidak menyebut orangnya."""
        moves = self.env['hr.payslip'].search([('company_id', '=', company.id), ('move_id', '!=', False)]).move_id if 'hr.payslip' in self.env else self.env['account.move']
        return moves | self.env['hcm.severance'].search([('company_id', '=', company.id), ('bill_id', '!=', False)]).bill_id if 'hcm.severance' in self.env else moves

    @api.model
    def _from_ledger(self, plan, today):
        """→ (butir, {pemasok: uang muka yang belum terpakai})."""
        company = plan.company_id
        lines = self.env['account.move.line'].search([
            ('company_id', '=', company.id), ('parent_state', '=', 'posted'), ('account_id.account_type', 'in', ('asset_receivable', 'liability_payable')),
            ('reconciled', '=', False), ('amount_residual', '!=', 0)], order='date_maturity, date, id')
        slips = self._slip_moves(company)
        groups = defaultdict(list)
        for line in lines:
            if line.move_id not in slips:
                groups[line.account_id.account_type, line.partner_id.commercial_partner_id, line.partner_id.browse() if line.partner_id else line.account_id].append(line)
        incoming = [partner for side, partner, _account in groups if side == 'asset_receivable' and partner]
        habits, usual = self.env['clickerp.forecast'].payment_profiles([p.id for p in incoming]) if incoming else ({}, 0)
        vat_owed = self._vat_accounts(company)[1]
        items, advances = [], {}
        for (side, partner, _account), found in groups.items():
            sign = 1 if side == 'asset_receivable' else -1
            credits = sum(-sign * l.amount_residual for l in found if sign * l.amount_residual < 0)
            refunds = sum(-l.amount_residual for l in found if sign > 0 and l.amount_residual < 0 and l.move_id.move_type == 'out_refund')
            credits_left = credits
            for line in found:
                amount = sign * line.amount_residual
                if amount <= 0:
                    continue
                used = min(amount, credits_left)
                credits_left -= used
                amount = company.currency_id.round(amount - used)
                if not amount:
                    continue
                due = line.date_maturity or line.date
                if line.account_id in vat_owed:
                    due = max(due, month_end(line.date + relativedelta(months=1)))      # batas setornya, bukan tanggal penutupan bukunya
                vals = dict(partner=partner.name or '', model='account.move', res_id=line.move_id.id)
                key, label = f'account.move.line,{line.id}', line.move_id.name or line.name or ''
                if sign < 0:
                    items.append(self._item('payable', key, label, -amount, due, max(due, today), **vals))
                    continue
                late = (today - due).days
                if line.move_id.payment_state == 'in_payment':
                    items.append(self._item('receivable', key, label, amount, due, today, **vals))
                    continue
                habit = habits.get(partner.id)
                trusted = habit and habit['n'] >= ENOUGH
                usually = max(round(habit['recent'] if trusted else usual), 0)
                slower = max(habit['p80'] if trusted else usual, usually)
                dates = [due + timedelta(days=days) for days in (usually, slower)]
                dates = [day if day >= today else today + timedelta(days=gap) for day, gap in zip(dates, OVERDUE_GAP)]
                counted = late <= plan.overdue_days
                items.append(self._item('receivable', key, label, amount, due, dates[0], max(dates), counted=counted, why='' if counted else self.env._('Terlambat %s hari', late), **vals))
            if sign > 0 and min(credits_left, refunds) > 0:
                # Uang titipan yang belum dipakai bukan pemasukan baru; nota kredit yang tersisa dianggap dikembalikan.
                line = next(l for l in found if l.move_id.move_type == 'out_refund')
                items.append(self._item('refund', f'account.move.line,{line.id}', line.move_id.name, -min(credits_left, refunds), line.date, today, partner=partner.name or '', model='account.move', res_id=line.move_id.id))
            elif sign < 0 and partner and credits_left > 0:
                advances[partner] = credits_left
        return items, advances

    @api.model
    def _from_transit(self, plan, today):
        """Pembayaran yang sudah dicatat tetapi mutasi banknya belum datang."""
        journals = self._cash_journals(plan.company_id)
        accounts = (journals.inbound_payment_method_line_ids | journals.outbound_payment_method_line_ids).payment_account_id - journals.default_account_id
        if not accounts:
            return []
        total = sum(self.env['account.move.line'].search([('company_id', '=', plan.company_id.id), ('account_id', 'in', accounts.ids), ('parent_state', '=', 'posted'),
                                                          ('reconciled', '=', False)]).mapped('amount_residual'))
        return [self._item('transit', 'transit,0', self.env._('Pembayaran yang belum tampil di mutasi bank'), total, today)] if total else []

    @api.model
    def _cash_journals(self, company):
        return self.env['account.journal'].search([('type', 'in', ('bank', 'cash')), ('company_id', '=', company.id)])

    # ------------------------------------------------------------------ pembelian
    @api.model
    def _from_purchases(self, plan, today, advances):
        """Order yang sudah dikonfirmasi dan belum ditagih, dibayar menurut termin pemasoknya sejak barangnya datang."""
        company, currency, items = plan.company_id, plan.company_id.currency_id, []
        orders = self.env['purchase.order'].search([('company_id', '=', company.id), ('state', '=', 'purchase'), ('invoice_status', '!=', 'invoiced')], order='date_planned, id')
        for order in orders:
            open_amount = sum(l.price_total * max(max(l.product_qty, l.qty_received) - l.qty_invoiced, 0) / l.product_qty for l in order.order_line if l.product_qty and not l.display_type)
            amount = order.currency_id._convert(open_amount, currency, company, today)
            partner = order.partner_id.commercial_partner_id
            used = min(amount, advances.get(partner, 0))
            if used > 0:
                advances[partner] -= used
                amount -= used
            if currency.compare_amounts(amount, 0) <= 0:
                continue
            planned = (order.date_planned or order.date_order).date()
            late = (today - planned).days
            counted = late <= plan.overdue_days
            arrival = max(planned, today)
            term = order.payment_term_id
            parts = [(part['date'], part['company_amount']) for part in term._compute_terms(
                date_ref=arrival, currency=currency, company=company, tax_amount=0, tax_amount_currency=0, sign=1, untaxed_amount=amount, untaxed_amount_currency=amount)['line_ids']] if term else [(arrival, amount)]
            for number, (day, part) in enumerate(parts):
                items.append(self._item('purchase', f'purchase.order,{order.id},{number}', order.name, -part, day, max(day, today), partner=partner.name or '', model='purchase.order', res_id=order.id,
                                        counted=counted, why='' if counted else self.env._('Seharusnya datang %s hari lalu', late)))
        return items

    # ------------------------------------------------------------------ gaji dan setorannya
    @api.model
    def _payroll_months(self, company, today):
        """{akhir bulan: slip yang sudah disahkan} beberapa bulan terakhir."""
        if 'hr.payslip' not in self.env:
            return {}
        slips = self.env['hr.payslip'].search([('company_id', '=', company.id), ('state', 'in', ('validated', 'paid')), ('date_to', '>=', today - relativedelta(months=MONTHS_BACK))])
        return dict(sorted(slips.grouped(lambda s: month_end(s.date_to)).items()))

    @api.model
    def _usual_wage(self, months):
        """Gaji sebulan yang biasa: nilai tengah tiga bulan terakhir, supaya bulan THR tidak dianggap biasa."""
        return median([sum(slips.mapped('net_wage')) for slips in list(months.values())[-3:]]) if months else 0.0

    @api.model
    def _from_payroll(self, plan, today, end):
        months, items = self._payroll_months(plan.company_id, today), []
        if not months:
            return items
        gaps = [(max(paid.mapped('paid_date')) - last).days for last, slips in months.items() if (paid := slips.filtered('paid_date'))]
        gap = timedelta(days=min(max(gaps[-1], -15), 31) if gaps else 0)
        for last, slips in months.items():
            unpaid = slips.filtered(lambda s: s.state == 'validated')
            if total := sum(unpaid.mapped('net_wage')):
                items.append(self._item('payroll', f'payroll,{last:%Y-%m}', self.env._('Gaji %(month)s, %(count)s orang', month=self._month(last), count=len(unpaid.employee_id)), -total, last + gap, max(last + gap, today)))
        last, usual = list(months)[-1], self._usual_wage(months)
        if last < today - timedelta(days=100) or usual <= 0:
            return items                                        # penggajiannya tidak lagi dikerjakan di sini
        while (last := month_end(last + relativedelta(days=1))) + gap <= end:
            items.append(self._item('payroll', f'payroll,{last:%Y-%m}', self.env._('Gaji %s, perkiraan', self._month(last)), -usual, last + gap, max(last + gap, today)))
        return items

    @api.model
    def _from_severance(self, plan, today):
        """Hak akhir yang sudah disetujui, tanpa menyebut orangnya. Setelah tagihannya dibukukan, pajaknya terbaca dari akun utang pajaknya."""
        if 'hcm.severance' not in self.env:
            return []
        items = []
        for right in self.env['hcm.severance'].search([('company_id', '=', plan.company_id.id), ('state', '=', 'approved'), ('bill_id.state', 'in', ('draft', 'posted'))]):
            bill = right.bill_id
            left, due = bill.amount_residual if bill.state == 'posted' else bill.amount_total, bill.invoice_date_due or right.last_day
            if left > 0:
                items.append(self._item('payroll', f'hcm.severance,{right.id}', self.env._('Hak akhir karyawan'), -left, due, max(due, today)))
            if bill.state == 'draft' and right.tax:
                items.append(self._item('tax', f'hcm.severance,{right.id},tax', self.env._('Pajak hak akhir'), -right.tax, month_end(today) + timedelta(days=15)))
        return items

    @api.model
    def _from_deposits(self, plan, today, end):
        if 'hcm.deposit' not in self.env:
            return []
        company, items, policy = plan.company_id, [], self.env['hcm.policy']._for(plan.company_id)
        found = self.env['hcm.deposit'].search([('company_id', '=', company.id)], order='month, date_due')
        for deposit in found.filtered(lambda d: d.state == 'todo' and d.remaining > 0):
            items.append(self._item('deposit', f'hcm.deposit,{deposit.id}', deposit.display_name, -deposit.remaining, deposit.date_due, max(deposit.date_due, today), model='hcm.deposit', res_id=deposit.id))
        days = {'health': policy.deposit_health_day, 'labor': policy.deposit_labor_day, 'tax': policy.deposit_tax_day}
        for kind, rows in found.grouped('kind').items():
            usual, month = median(rows[-3:].mapped('amount')), rows[-1].month
            if usual <= 0 or month < today - timedelta(days=130):
                continue
            while True:
                month += relativedelta(months=1)
                due = found._due_date(month, days[kind], kind == 'health' and policy.deposit_health_same_month)
                if due > end:
                    break
                items.append(self._item('deposit', f'deposit,{kind},{month:%Y-%m}', self.env._('%(kind)s %(month)s, perkiraan', kind=rows[-1]._kind_label(), month=self._month(month)), -usual, due, max(due, today)))
        return items

    # ------------------------------------------------------------------ pajak
    @api.model
    def _vat_accounts(self, company):
        """→ (PPN keluaran dan masukan, utang PPN)."""
        none = self.env['account.account']
        conf = self.env['clickerp.tax.config'].search([('company_id', '=', company.id)], limit=1) if 'clickerp.tax.config' in self.env else None
        return (conf.ppn_output_account_id | conf.ppn_input_account_id, conf.ppn_payable_account_id) if conf else (none, none)

    @api.model
    def _owed_by_month(self, company, accounts):
        """[(akhir bulan, utang)]. Jumlahnya selalu sama dengan saldo akunnya sekarang; yang sudah dibayar mengurangi bulan yang paling lama."""
        rows = self.env['account.move.line']._read_group([('company_id', '=', company.id), ('parent_state', '=', 'posted'), ('account_id', 'in', accounts.ids)], ['date:month'], ['balance:sum'], order='date:month desc')
        left, owed = -sum(balance for _month, balance in rows), []
        for month, balance in rows[:12]:
            part = min(max(-balance, 0), max(left, 0))
            if part > 0:
                owed.append((month_end(month), part))
                left -= part
        return owed[::-1]

    @api.model
    def _from_taxes(self, plan, today):
        if 'clickerp.tax.config' not in self.env:
            return []
        company, items = plan.company_id, []
        vat = self._vat_accounts(company)[0]
        conf = self.env['clickerp.tax.config'].search([('company_id', '=', company.id)], limit=1)
        withheld = conf.withholding_account_id | self.env['clickerp.tax.object'].with_company(company).with_context(active_test=False).search([]).payable_account_id
        if 'hcm.deposit' in self.env:
            withheld -= self.env['hcm.deposit'].search([('company_id', '=', company.id)]).account_ids
        if 'hcm.severance' in self.env:
            withheld |= self.env['hcm.policy']._for(company).severance_tax_account_id
        withheld = withheld.filtered(lambda a: a.account_type != 'liability_payable') - vat       # yang bertipe utang usaha sudah terbaca sebagai utang
        for code, name, accounts, due_of in (('vat', self.env._('PPN'), vat, lambda last: month_end(last + relativedelta(days=1))),
                                             ('withheld', self.env._('PPh yang dipotong'), withheld, lambda last: last + timedelta(days=15))):
            for last, amount in self._owed_by_month(company, accounts) if accounts else []:
                due = due_of(last)
                items.append(self._item('tax', f'tax,{code},{last:%Y-%m}', f'{name} {self._month(last)}', -amount, due, max(due, today)))
        return items

    # ------------------------------------------------------------------ pinjaman dan pengeluaran rutin
    @api.model
    def _from_loans(self, plan, today, end):
        if 'account.loan.line' not in self.env:
            return []
        lines = self.env['account.loan.line'].search([('company_id', '=', plan.company_id.id), ('loan_id.state', '=', 'running'), ('state', 'in', ('planned', 'draft', 'waiting')), ('date', '<=', end)], order='date, id')
        return [self._item('loan', f'account.loan.line,{l.id}', self.env._('Angsuran %(number)s %(loan)s', number=l.sequence, loan=l.loan_id.name), -(l.principal + l.interest), l.date, max(l.date, today),
                           partner=l.loan_id.partner_id.name or '', model='account.loan', res_id=l.loan_id.id) for l in lines]

    @api.model
    def _from_routines(self, plan, today, end):
        items = []
        for routine in plan.routine_ids:
            days, near = routine._dates(today, end), BILL_NEAR[routine.repeat]
            billed, own = [], routine.bill_ids.filtered(lambda bill: bill.state != 'cancel' and bill.cash_routine_date)
            row = lambda day, bill=None: self._item('routine', f'routine,{routine.id},{day}', routine.name, (bill and bill.amount_total_signed) or (routine.amount if routine.direction == 'in' else -routine.amount),
                                                    day, max(day, today), partner=routine.partner_id.name or '', model=routine._name, res_id=routine.id)
            # Draf yang belum dikonfirmasi sampai lewat tanggalnya tetap harus dibayar
            items += [row(bill.cash_routine_date, bill) for bill in own if bill.state == 'draft' and bill.cash_routine_date < today]
            if routine.partner_id and days:
                kinds = ('in_invoice', 'in_receipt') if routine.direction == 'out' else ('out_invoice', 'out_receipt')
                billed = self.env['account.move'].search([
                    ('company_id', '=', plan.company_id.id), ('state', '=', 'posted'), ('cash_routine_id', '=', False), ('move_type', 'in', kinds), ('commercial_partner_id', '=', routine.partner_id.commercial_partner_id.id),
                    ('invoice_date_due', '>=', days[0] - timedelta(days=near)), ('invoice_date_due', '<=', days[-1] + timedelta(days=near))]).mapped('invoice_date_due')
            for day in days:
                bill = routine._bill_of(day, own)
                if bill:
                    items += [row(day, bill)] if bill.state == 'draft' and bill.cash_routine_date >= today else []
                    continue
                close = min((d for d in billed if abs((d - day).days) <= near), key=lambda d: abs((d - day).days), default=None)
                if close:
                    billed.remove(close)
                    continue
                items.append(row(day))
        return items
