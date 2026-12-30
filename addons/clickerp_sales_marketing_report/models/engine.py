"""B. Mesin perhitungan: satu-satunya rumus untuk layar, grafik, PDF, XLSX, CSV, dan periode terkunci.

Masukan: fakta (`facts.py`), periode, dan cakupan. Keluaran: hasil berisi Decimal dan daftar dokumen pembentuk tiap angka.
Deterministik dan tanpa AI. Rasio selalu jumlah pembilang ÷ jumlah penyebut; persentase tidak pernah dijumlahkan atau dirata-ratakan.
Setiap tahap funnel dihitung dari himpunan dokumennya sendiri, sehingga relasi satu-ke-banyak tidak menggandakan angka."""
from collections import defaultdict
from types import SimpleNamespace

from odoo import api, models

from ..lib import analytics
from ..lib.metrics import M
from ..lib.numbers import D, ZERO, percent, plain, ratio, rupiah, total
from ..lib.periods import shift_months
from .facts import COGS_SOURCES, ESTIMATES

ENGINE_VERSION = '1.0'
NOT_AVAILABLE, NOT_SUPPORTED, ESTIMATED, OK = 'na', 'unsupported', 'estimate', 'ok'
STATES = {OK: '', ESTIMATED: 'Estimasi', NOT_AVAILABLE: 'Data tidak tersedia', NOT_SUPPORTED: 'Belum didukung', 'restricted': 'Perlu hak lihat biaya'}


class Scope:
    """Cakupan hitungan: seluruh perusahaan, satu tim penjualan, atau satu sales."""

    def __init__(self, kind, key=False, name='', team=None):
        """`team`: batasi cakupan sales pada satu tim, untuk tabel perbandingan di laporan tim."""
        self.kind, self.key, self.name, self.team = kind, key or False, name, team

    def match(self, user_id, team_id):
        if self.team is not None and team_id != self.team:
            return False
        return self.kind == 'org' or (self.kind == 'team' and team_id == self.key) or (self.kind == 'user' and user_id == self.key)


class Result:
    def __init__(self):
        self.metrics, self.docs, self.tables = {}, {}, {}

    def put(self, key, value, num=None, den=None, n=None, state=OK, note='', docs=None):
        """`docs`: (model, [(id, tanggal, nilai | None)]). Nilai None → dokumen tanpa nominal."""
        if value is None and state in (OK, ESTIMATED):
            state = NOT_AVAILABLE
        self.metrics[key] = {'value': value, 'num': num, 'den': den, 'n': n, 'state': state, 'note': note}
        if docs:
            self.docs[key] = docs
            if n is None:
                self.metrics[key]['n'] = len({row[0] for row in docs[1]})

    def rate(self, key, num, den, note='', docs=None, empty='', state=OK):
        self.put(key, ratio(num, den), num, den, int(den) if den == int(den) and M[key].unit == 'percent' else None, state, note if den else empty or note, docs)

    def value(self, key):
        return self.metrics.get(key, {}).get('value')


class SalesReportEngine(models.AbstractModel):
    _name = 'clickerp.sales.report.engine'
    _description = 'Mesin Perhitungan Laporan Penjualan'

    @api.model
    def _compute(self, facts, period, scope, policy, light=False):
        """`light`: hanya angka untuk tabel perbandingan, tanpa piutang, retensi, dan daftar."""
        res = Result()
        in_scope = SimpleNamespace(
            sq=[o for o in facts.orders if period.holds(o.sq_date) and scope.match(o.sq_user, o.team_id)],
            so=[o for o in facts.orders if period.holds(o.so_date) and scope.match(o.so_user, o.team_id)],
            invoices=[i for i in facts.invoices if period.holds(i.date) and scope.match(i.user_id, i.team_id)],
            all_invoices=[i for i in facts.invoices if i.date < period.end and scope.match(i.user_id, i.team_id)])
        self._values(res, facts, period, scope, in_scope)
        self._profit(res, facts, in_scope)
        self._discounts(res, facts, in_scope)
        self._win_loss(res, facts, period, scope)
        self._customers(res, facts, period, scope, in_scope)
        self._funnel(res, facts, period, scope, in_scope)
        if not light:
            cutoff = min(period.last_day, facts.today)
            self._cohorts(res, facts, in_scope)
            self._receivables(res, facts, scope, cutoff)
            self._retention(res, facts, scope, in_scope, cutoff, policy)
            self._concentration(res, scope, in_scope)
            self._attach(res, facts, in_scope, policy)
            self._csat(res, facts, period, scope)
            self._queue(res, facts, scope)
        return res

    @api.model
    def _trend(self, facts, months, scope):
        """Penjualan bersih dan nilai SO per bulan, dengan bulan yang sama tahun lalu bila riwayatnya ada."""
        rows = []
        for month in months:
            before = month.last_year()

            def net(period):
                return total(i.net for i in facts.invoices if period.holds(i.date) and scope.match(i.user_id, i.team_id))
            rows.append({'label': month.label, 'net_sales': net(month), 'last_year': net(before) if facts.first_date and facts.first_date < before.end else None,
                         'so_value': total(o.value for o in facts.orders if month.holds(o.so_date) and scope.match(o.so_user, o.team_id))})
        return rows

    def _queue(self, res, facts, scope):
        """Pekerjaan yang sedang menunggu hari ini, dari penawaran sampai penagihan."""
        mine = [o for o in facts.orders if scope.match(o.so_user or o.user_id, o.team_id)]
        waiting = [o for o in mine if o.state == 'sent']
        rows = [('queue_sq', 'SQ menunggu jawaban', [o for o in waiting if not o.validity_date or o.validity_date >= facts.today], 'sq_date'),
                ('queue_expired', 'SQ lewat masa berlaku', [o for o in waiting if o.validity_date and o.validity_date < facts.today], 'sq_date'),
                ('queue_delivery', 'SO belum terkirim penuh', [o for o in mine if o.state == 'sale' and o.delivery_status in ('pending', 'started', 'partial')], 'so_date'),
                ('queue_invoice', 'SO siap difakturkan', [o for o in mine if o.state == 'sale' and o.invoice_status == 'to invoice'], 'so_date')]
        res.tables['queue'] = []
        for key, label, orders, moment in rows:
            ages = [(facts.today - getattr(o, moment)).days for o in orders]
            res.docs[key] = ('sale.order', [(o.id, getattr(o, moment), o.value) for o in orders])
            res.tables['queue'].append({'key': key, 'label': label, 'count': D(len(orders)), 'value': total(o.value for o in orders), 'age': analytics.median(ages)})

    # ------------------------------------------------------------------ A. nilai
    def _values(self, res, facts, period, scope, sets):
        so, invoices = sets.so, [i for i in sets.invoices if not i.refund]
        refunds = [i for i in sets.invoices if i.refund]
        so_docs = ('sale.order', [(o.id, o.so_date, o.value) for o in so])
        res.put('so_value', total(o.value for o in so), docs=so_docs)
        res.put('so_count', D(len(so)), docs=so_docs)
        inv_docs, refund_docs = (('account.move', [(i.id, i.date, i.net) for i in group]) for group in (invoices, refunds))
        res.put('invoice_value', total(i.net for i in invoices), docs=inv_docs)
        res.put('invoice_count', D(len(invoices)), docs=inv_docs)
        res.put('credit_note_value', -total(i.net for i in refunds), docs=refund_docs)
        res.put('credit_note_count', D(len(refunds)), docs=refund_docs)
        res.put('net_sales', total(i.net for i in sets.invoices), docs=('account.move', [(i.id, i.date, i.net) for i in sets.invoices]))
        cash = [(i.id, d, amount) for i in facts.invoices if scope.match(i.user_id, i.team_id) for d, amount in i.cash if period.holds(d)]
        res.put('cash_collected', total(row[2] for row in cash), docs=('account.move', cash), note=(
            f'{len(facts.unposted_payments)} pembayaran tanpa jurnal tidak ikut dihitung.' if facts.unposted_payments and scope.kind == 'org' else ''))
        paid = [i for i in facts.invoices if period.holds(i.paid_date) and scope.match(i.user_id, i.team_id)]
        paid_docs = ('account.move', [(i.id, i.paid_date, i.net) for i in paid])
        res.put('invoice_paid_value', total(i.net for i in paid), docs=paid_docs)
        res.put('invoice_paid_count', D(len(paid)), docs=paid_docs)
        res.rate('avg_so', res.value('so_value'), D(len(so)), empty='Belum ada SO.', docs=so_docs)
        res.rate('avg_invoice', res.value('invoice_value'), D(len(invoices)), empty='Belum ada faktur.', docs=inv_docs)

    # ------------------------------------------------------------------ B. laba
    def _profit(self, res, facts, sets):
        revenue, cost, by_source, docs = ZERO, ZERO, defaultdict(lambda: ZERO), []
        for inv in sets.invoices:
            known = [(net, c) for net, c, source in facts.margins.get(inv.id, []) if c is not None]
            for net, _cost, source in facts.margins.get(inv.id, []):
                by_source[source] += abs(net)
            if known:
                revenue += total(net for net, _c in known)
                cost += total(c for _net, c in known)
                docs.append((inv.id, inv.date, total(net - c for net, c in known)))
        whole = total(by_source.values())
        res.tables['cogs_sources'] = [{'key': key, 'label': label, 'amount': by_source[key], 'share': ratio(by_source[key], whole)} for key, label in COGS_SOURCES.items() if by_source.get(key)]
        if not docs:
            note = 'Belum ada faktur.' if not sets.invoices else 'HPP belum diketahui. Isi harga modal produk atau proses pengirimannya.'
            res.put('gross_profit', None, note=note)
            res.put('gm_pct', None, note=note)
            return
        notes, guessed = [], total(by_source[s] for s in ESTIMATES)
        if guessed:
            notes.append(f'{percent(guessed / whole, 0)} memakai modal perkiraan.')
        if by_source['unknown']:
            notes.append(f"{percent(by_source['unknown'] / whole, 0)} belum punya HPP dan tidak dihitung.")
        state = ESTIMATED if guessed else OK
        res.put('gross_profit', revenue - cost, state=state, note=' '.join(notes), docs=('account.move', docs))
        res.put('gm_pct', ratio(revenue - cost, revenue), revenue - cost, revenue, state=state, note=' '.join(notes), docs=('account.move', docs))

    # ------------------------------------------------------------------ C. diskon
    def _discounts(self, res, facts, sets):
        cut, net, docs = ZERO, ZERO, []
        for order in sets.so:
            lines = facts.order_lines.get(order.id, [])
            mine = total(line.cut for line in lines)
            cut += mine
            net += total(line.net for line in lines)
            if mine:
                docs.append((order.id, order.so_date, mine))
        doc = ('sale.order', docs)
        res.put('discount_total', cut, docs=doc)
        res.rate('discount_rate', cut, net + cut, empty='Belum ada SO.', docs=doc)
        res.metrics['discount_rate']['n'] = len(sets.so)
        res.rate('discount_avg', cut, D(len(docs)), empty='Tidak ada SO yang diberi diskon.', docs=doc)
        special = [(o.id, o.so_date, o.value) for o in sets.so if facts.overrides.get(o.id)]
        res.put('override_count', D(sum(facts.overrides.get(o.id, 0) for o in sets.so)), docs=('sale.order', special))
        res.rate('override_rate', D(len(special)), D(len(sets.so)), empty='Belum ada SO.', docs=('sale.order', special))

    # ------------------------------------------------------------------ D. pelanggan
    def _customers(self, res, facts, period, scope, sets):
        first = {}
        for order in sets.so:
            if order.customer and (order.customer not in first or order.so_date < first[order.customer].so_date):
                first[order.customer] = order

        def existing(customer, moment):
            paid = facts.first_paid.get(customer)
            return bool(paid) and paid < moment
        old = [o for o in first.values() if existing(o.customer, o.so_date)]
        new = [o for o in first.values() if not existing(o.customer, o.so_date)]

        def docs(orders, moment='so_date'):
            return ('sale.order', [(o.id, getattr(o, moment), o.value) for o in orders])
        res.put('customers_active', D(len(first)), docs=docs(first.values()))
        res.put('customers_new', D(len(new)), docs=docs(new))
        res.put('customers_existing', D(len(old)), docs=docs(old))
        opened = {}
        for inv in facts.invoices:
            if inv.paid_date and inv.customer and inv.paid_date == facts.first_paid.get(inv.customer) and period.holds(inv.paid_date):
                opened.setdefault(inv.customer, inv)
        opened = [i for i in opened.values() if scope.match(i.user_id, i.team_id)]
        res.put('new_active_customers', D(len(opened)), docs=('account.move', [(i.id, i.paid_date, i.net) for i in opened]))
        sq_old = [o for o in sets.sq if existing(o.customer, o.sq_date)]
        sq_new = [o for o in sets.sq if not existing(o.customer, o.sq_date)]
        res.put('sq_new', D(len(sq_new)), docs=docs(sq_new, 'sq_date'))
        res.put('sq_existing', D(len(sq_old)), docs=docs(sq_old, 'sq_date'))

    # ------------------------------------------------------------------ F. funnel menurut aktivitas periode
    def _funnel(self, res, facts, period, scope, sets):
        sq_docs = ('sale.order', [(o.id, o.sq_date, o.value) for o in sets.sq])
        guessed = sum(1 for o in sets.sq if o.sq_estimated)
        note = f'{guessed} SQ tanpa catatan waktu kirim memakai tanggal penawarannya.' if guessed else ''
        res.put('sq_count', D(len(sets.sq)), docs=sq_docs, note=note)
        res.put('sq_value', total(o.value for o in sets.sq), docs=sq_docs, note=note)
        moves = [d for d in facts.deliveries if period.holds(d.date) and scope.match(d.user, d.team_id)]
        for prefix, rows in (('do', [d for d in moves if d.outgoing]), ('return', [d for d in moves if not d.outgoing])):
            docs = ('stock.picking', [(d.id, d.date, d.amount) for d in rows])
            res.put(f'{prefix}_count', D(len(rows)), docs=docs)
            res.put(f'{prefix}_value', total(d.amount for d in rows), docs=docs, note='Isi paket rakitan tidak ikut dinilai.' if any(d.kit for d in rows) else '')
        gone = [o for o in facts.orders if o.first_confirmed_at and period.holds(o.gone_date) and scope.match(o.gone_user, o.team_id)]
        docs = ('sale.order', [(o.id, o.gone_date, o.value) for o in gone])
        res.put('so_cancel_count', D(len(gone)), docs=docs)
        res.put('so_cancel_value', total(o.value for o in gone), docs=docs)
        res.rate('period_conversion', D(len(sets.so)), D(len(sets.sq)), empty='Belum ada SQ.', docs=sq_docs)
        res.tables['funnel'] = [
            {'key': key, 'label': label, 'count': res.value(count), 'value': res.value(value), 'metric': count}
            for key, label, count, value in (('sq', 'SQ dikirim', 'sq_count', 'sq_value'), ('so', 'SO dikonfirmasi', 'so_count', 'so_value'), ('do', 'DO selesai', 'do_count', 'do_value'),
                                             ('invoice', 'Faktur terbit', 'invoice_count', 'invoice_value'), ('paid', 'Faktur lunas', 'invoice_paid_count', 'invoice_paid_value'))]

    # ------------------------------------------------------------------ E. cohort: SQ yang sama diikuti sampai lunas
    def _cohorts(self, res, facts, sets):
        items = [(o.sq_date, o.so_date) for o in sets.sq]
        for days in analytics.COHORT_DAYS:
            row = analytics.cohort(items, facts.today, days)
            note = f"{row['immature']} SQ belum berumur {days} hari dan belum dihitung." if row['immature'] else ''
            docs = ('sale.order', [(o.id, o.sq_date, o.value) for o in sets.sq if (facts.today - o.sq_date).days >= days])
            res.rate(f'cohort_{days}d', D(row['won']), D(row['mature']), note=note, empty=note or 'Belum ada SQ.', docs=docs)

        def paid(order):
            invoices = facts.order_invoices.get(order.id)
            return bool(invoices) and all(facts.invoice[i].paid_date for i in invoices)
        steps = [('SQ dikirim', lambda o: True), ('Menjadi SO', lambda o: o.so_date), ('Sudah dikirim', lambda o: o.so_date and o.id in facts.delivered_orders),
                 ('Sudah difakturkan', lambda o: o.so_date and facts.order_invoices.get(o.id)), ('Lunas', lambda o: o.so_date and paid(o))]
        res.tables['cohort_funnel'] = []
        for label, test in steps:
            group = [o for o in sets.sq if test(o)]
            res.tables['cohort_funnel'].append({'label': label, 'count': D(len(group)), 'value': total(o.value for o in group), 'share': ratio(len(group), len(sets.sq))})

    # ------------------------------------------------------------------ G. menang dan kalah
    def _win_loss(self, res, facts, period, scope):
        deals = [d for d in facts.deals if period.holds(d.date) and scope.match(d.user, d.team_id)]
        won, lost = ([d for d in deals if d.outcome == outcome] for outcome in ('won', 'lost'))

        def docs(rows):
            return ('sale.order', [(d.latest.id, d.date, d.value) for d in rows])
        guessed = sum(1 for d in lost if d.estimated)
        note = f'{guessed} memakai tanggal perubahan terakhir karena waktu kalahnya tidak tercatat.' if guessed else ''
        res.put('won_count', D(len(won)), docs=docs(won))
        res.put('lost_count', D(len(lost)), docs=docs(lost), note=note)
        res.rate('win_rate', D(len(won)), D(len(won) + len(lost)), empty='Belum ada yang menang atau kalah.', docs=docs(won + lost))
        res.put('lost_value', total(d.value for d in lost), docs=docs(lost), note=note)
        reasons, rivals = defaultdict(lambda: [0, ZERO]), defaultdict(lambda: [0, ZERO])
        for deal in lost:
            for bucket, names in ((reasons, [deal.reason or 'Tidak dicatat']), (rivals, deal.rivals)):
                for name in names:
                    bucket[name][0] += 1
                    bucket[name][1] += deal.value
        for key, bucket in (('lost_reasons', reasons), ('competitors', rivals)):
            res.tables[key] = [{'label': name, 'count': D(count), 'value': value, 'share': ratio(count, len(lost))}
                               for name, (count, value) in sorted(bucket.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))]

    # ------------------------------------------------------------------ H. piutang
    def _receivables(self, res, facts, scope, cutoff):
        lines, credit = facts.receivables(cutoff)
        lines = [row for row in lines if scope.match(row.invoice.holder_id, row.invoice.team_id)]       # piutang milik yang menagihnya sekarang
        amounts, documents = defaultdict(lambda: ZERO), defaultdict(set)
        open_docs, late_docs = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
        for row in lines:
            key = analytics.bucket(row.due, cutoff)
            amounts[key] += row.amount
            documents[key].add(row.invoice.id)
            open_docs[row.invoice.id] += row.amount
            if key != 'current':
                late_docs[row.invoice.id] += row.amount
        whole, late = total(amounts.values()), total(late_docs.values())

        def docs(rows):
            return ('account.move', [(i, facts.invoice[i].date, amount) for i, amount in rows.items()])
        note = f'Belum dikurangi kredit dan uang masuk yang belum dialokasikan sebesar {rupiah(credit)}.' if credit and scope.kind == 'org' else ''
        res.put('ar_outstanding', whole, docs=docs(open_docs), note=note)
        res.put('ar_overdue', late, docs=docs(late_docs))
        res.rate('ar_overdue_share', late, whole, empty='Tidak ada piutang.', docs=docs(late_docs))
        res.metrics['ar_overdue_share']['n'] = len(open_docs)
        res.tables['aging'] = [{'key': key, 'label': label, 'amount': amounts[key], 'count': D(len(documents[key])), 'share': ratio(amounts[key], whole)} for key, label in analytics.BUCKETS]
        debtors = defaultdict(lambda: [ZERO, ZERO, 0])
        for row in lines:
            entry, days = debtors[row.invoice.customer], (cutoff - row.due).days
            entry[0] += row.amount
            if days > 0:
                entry[1] += row.amount
                entry[2] = max(entry[2], days)
        pay_days = defaultdict(list)
        for inv in facts.invoices:
            if inv.paid_date and inv.paid_date <= cutoff and inv.customer in debtors:
                pay_days[inv.customer].append((inv.paid_date - inv.date).days)
        res.tables['debtors'] = [{'customer': c, 'amount': a, 'overdue': o, 'days': d, 'pay_days': analytics.median(pay_days[c])}
                                 for c, (a, o, d) in sorted(debtors.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))[:15]]

    # ------------------------------------------------------------------ I. retensi dan risiko berhenti
    def _retention(self, res, facts, scope, sets, cutoff, policy):
        buys = defaultdict(list)
        for inv in facts.invoices:
            if not inv.refund and inv.customer and inv.date <= cutoff:
                buys[inv.customer].append(inv)
        served = {}
        for inv in sets.invoices:
            if not inv.refund and inv.customer and inv.date <= cutoff:
                served[inv.customer] = max(served.get(inv.customer, inv), inv, key=lambda i: (i.date, i.id))
        repeat = [i for c, i in served.items() if min(b.date for b in buys[c]) < i.date]
        docs = ('account.move', [(i.id, i.date, i.net) for i in repeat])
        res.put('repeat_customers', D(len(repeat)), docs=docs)
        res.rate('repeat_rate', D(len(repeat)), D(len(served)), empty='Belum ada faktur.', docs=docs)
        months = policy['retention_months']
        start, before = shift_months(cutoff, -months), shift_months(cutoff, -2 * months)
        base = {i.customer: i for i in sets.all_invoices if not i.refund and i.customer and before < i.date <= start}
        kept = [c for c in base if any(start < b.date <= cutoff for b in buys[c])]
        res.rate('retention_rate', D(len(kept)), D(len(base)), note=f'Jendela {months} bulan.', empty=f'Belum ada pembelian pada {months} bulan sebelum jendela terakhir.',
                 docs=('account.move', [(i.id, i.date, i.net) for i in base.values()]))
        risky, measured = [], 0
        for customer, invoices in buys.items():
            last = max(invoices, key=lambda i: (i.date, i.id))
            if not scope.match(last.user_id, last.team_id):
                continue
            row = analytics.cycle([i.date for i in invoices], cutoff, D(policy['churn_factor']))
            measured += row['risk'] is not None
            if row['risk'] in ('watch', 'high'):
                yearly = total(i.net for i in facts.invoices if i.customer == customer and start < i.date <= cutoff)
                risky.append({'customer': customer, 'last': last.date, 'idle': row['idle'], 'cycle': row['median'], 'risk': row['risk'], 'value': yearly, 'invoice': last})
        risky.sort(key=lambda r: (r['risk'] != 'high', -r['value'], r['customer']))
        if measured:
            res.put('churn_risk_count', D(len(risky)), n=measured, note=f'Dari {measured} pelanggan yang siklus belinya bisa diukur.',
                    docs=('account.move', [(r['invoice'].id, r['last'], r['invoice'].net) for r in risky]))
        else:
            res.put('churn_risk_count', None, note='Belum ada pelanggan dengan 3 tanggal beli.')
        res.tables['churn'] = [{k: v for k, v in r.items() if k != 'invoice'} for r in risky[:15]]

    # ------------------------------------------------------------------ J. konsentrasi
    def _concentration(self, res, scope, sets):
        reps, customers = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
        for inv in sets.invoices:
            reps[inv.user_id or 0] += inv.net
            customers[inv.customer] += inv.net
        whole = total(customers.values())
        for key, group, count in (('top_1_rep_share', reps, 1), ('top_3_rep_share', reps, 3), ('top_5_customer_share', customers, 5)):
            if scope.kind == 'user' and group is reps:
                res.put(key, None, state=NOT_SUPPORTED, note='Hanya untuk tim dan perusahaan.')
                continue
            top = total(sorted((v for k, v in group.items() if k), reverse=True)[:count])
            res.put(key, ratio(top, whole) if whole > 0 else None, top, whole, n=len([k for k in group if k]), note='' if whole > 0 else 'Belum ada penjualan bersih.')
        res.tables['top_customers'] = [{'customer': c, 'value': v, 'share': ratio(v, whole) if whole > 0 else None}
                                       for c, v in sorted(customers.items(), key=lambda kv: (-kv[1], kv[0]))[:10] if c and v > 0]

    # ------------------------------------------------------------------ K. cross-sell
    def _attach(self, res, facts, sets, policy):
        accessories, calibration = (facts.category_tree(policy[k]) for k in ('accessory_category_ids', 'calibration_category_ids'))
        products, main, with_acc, with_cal, with_any = 0, [], [], [], []
        for order in sets.so:
            lines = [line for line in facts.order_lines.get(order.id, []) if line.goods]
            products += len({line.product_id for line in lines})
            has_acc, has_cal = any(li.categ_id in accessories for li in lines), any(li.categ_id in calibration for li in lines)
            row = (order.id, order.so_date, order.value)
            if any(not li.service and li.categ_id not in accessories and li.categ_id not in calibration for li in lines):
                main.append(row)
                with_acc += [row] if has_acc else []
                with_cal += [row] if has_cal else []
                with_any += [row] if has_acc or has_cal else []
        res.rate('lines_per_so', D(products), D(len(sets.so)), empty='Belum ada SO.')
        for key, rows, ready in (('accessory_rate', with_acc, accessories), ('calibration_rate', with_cal, calibration), ('cross_sell_rate', with_any, accessories or calibration)):
            if ready:
                res.rate(key, D(len(rows)), D(len(main)), empty='Belum ada SO dengan produk utama.', docs=('sale.order', rows))
            else:
                res.put(key, None, state=NOT_SUPPORTED, note='Pilih kategorinya di Laporan Penjualan ▸ Konfigurasi ▸ Pengaturan Laporan.')

    # ------------------------------------------------------------------ kepuasan pelanggan
    def _csat(self, res, facts, period, scope):
        if facts.ratings is None or scope.kind != 'org':
            res.put('csat', None, state=NOT_SUPPORTED, note='Helpdesk belum dipasang.' if facts.ratings is None else 'Penilaian tiket tidak terhubung ke sales, jadi hanya tersedia untuk seluruh perusahaan.')
            return
        rows = [r for r in facts.ratings if period.holds(r.date)]
        res.put('csat', ratio(sum(r.value for r in rows), len(rows)), D(sum(r.value for r in rows)), D(len(rows)), n=len(rows),
                note=f'{len(rows)} penilaian.' if rows else 'Belum ada penilaian.', docs=('clickerp.helpdesk.ticket', [(r.id, r.date, None) for r in rows]))

    # ------------------------------------------------------------------ hasil siap simpan
    @api.model
    def _plain(self, value):
        """Decimal dan tanggal → teks, supaya hasil yang sama bisa disimpan sebagai JSON tanpa kehilangan presisi."""
        if isinstance(value, dict):
            return {k: self._plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self._plain(v) for v in value]
        if hasattr(value, 'isoformat'):
            return value.isoformat()
        return plain(value.quantize(D('0.000001'))) if isinstance(value, type(ZERO)) else value
