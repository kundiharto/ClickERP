"""Membaca faktur, kas, retur, dan HPP lewat pembaca yang sama dengan Laporan Penjualan, sehingga kedua angkanya tidak pernah berbeda."""
from collections import defaultdict

from odoo.addons.clickerp_sales_marketing_report.lib.numbers import D, ZERO
from odoo.addons.clickerp_sales_marketing_report.models.facts import ESTIMATES, Facts


class CommissionFacts(Facts):

    def __init__(self, env, company, until, today):     # sengaja tidak memanggil induknya: hanya tiga pembacaan yang diperlukan
        self.env, self.company, self.since, self.today = env, company, None, today
        self.cr = env.cr
        self.args = {'company': company.id, 'since': None}
        env.flush_all()
        self._invoices()
        self._cash()
        self.sold = [i for i in self.invoices if not i.refund and i.paid_date and i.paid_date <= until and i.total > 0]
        self.first = {}
        for inv in self.invoices:
            if not inv.refund and inv.customer:
                self.first[inv.customer] = min(inv.date, self.first.get(inv.customer, inv.date))

    def load_margins(self, since):
        self.since = self.args['since'] = since
        self._margins()

    def cash_share(self, inv):
        """(bagian faktur yang benar-benar diterima sebagai uang, terbukti di jurnal atau tidak)."""
        received = sum((amount for _day, amount in inv.cash), ZERO)
        if received <= 0:
            return D(1), False      # lunas lewat pembayaran tanpa jurnal: nilainya belum terbukti
        return min(received / inv.total, D(1)), True

    def margin(self, inv):
        """(margin, kepastian). None bila ada barang yang modalnya belum diketahui."""
        rows = self.margins.get(inv.id, [])
        if not rows or any(cost is None for _net, cost, _source in rows):
            return None, 'unavailable'
        return sum((net - cost for net, cost, _source in rows), ZERO), 'estimated' if any(source in ESTIMATES for *_x, source in rows) else 'available'

    def credit_notes(self, until):
        """[(nota kredit, id faktur asal, nilai yang tidak memotong tagihan faktur itu)]. Bagian yang memotong tagihannya sudah tidak ikut terhitung sebagai uang masuk."""
        links = {r.id: r.origin for r in self.rows("SELECT id, reversed_entry_id AS origin FROM account_move WHERE company_id = %(company)s AND move_type = 'out_refund' AND state = 'posted' AND reversed_entry_id IS NOT NULL")}
        applied = defaultdict(lambda: ZERO)
        for row in self.rows("""SELECT cl.move_id AS note, dl.move_id AS invoice, SUM(r.amount)::text AS amount FROM account_partial_reconcile r
                                  JOIN account_move_line cl ON cl.id = r.credit_move_id JOIN account_move_line dl ON dl.id = r.debit_move_id
                                  JOIN account_move n ON n.id = cl.move_id AND n.move_type = 'out_refund' AND n.company_id = %(company)s GROUP BY cl.move_id, dl.move_id"""):
            applied[row.note, row.invoice] += D(row.amount)
        out = []
        for note in self.invoices:
            origin = links.get(note.id)
            if note.refund and origin and note.date <= until and note.total:
                rest = D(1) - min(applied[note.id, origin] / abs(note.total), D(1))
                if rest > 0:
                    out.append((note, origin, abs(note.net) * rest))
        return out
