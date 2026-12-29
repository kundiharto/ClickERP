"""A. Lapisan integrasi: membaca modul sumber menjadi fakta.

Satu-satunya tempat yang mengenal tabel sumber. Tidak menyimpan apa pun dan tidak menghitung metrik.
Kolom `numeric` dibaca sebagai teks lalu menjadi Decimal, karena pembacaan biasa mengubahnya menjadi float.
Hak akses diperiksa pemanggil (`clickerp.sales.report.access`); pembacaan di sini memakai hak sistem dan selalu dibatasi satu perusahaan."""
from collections import defaultdict
from types import SimpleNamespace

from odoo import api, fields, models

from ..lib.numbers import D, ZERO
from ..lib.periods import TZ_NAME, local_date

COGS_SOURCES = {'journal': 'Jurnal HPP', 'stock': 'Nilai stok terkirim', 'purchase': 'Pembelian tertaut', 'none': 'Tanpa biaya (potongan atau koreksi harga)',
                'order': 'Modal di pesanan (estimasi)', 'standard': 'Modal produk saat ini (estimasi)', 'unknown': 'Belum diketahui'}
ESTIMATES = ('order', 'standard')
# Pelanggan = perusahaan induk kontaknya, mengikuti hasil penggabungan kontak ganda.
CUSTOMER = 'COALESCE(cp.merged_into_id, cp.id)'
CUSTOMER_JOIN = 'LEFT JOIN res_partner p ON p.id = {0}.partner_id LEFT JOIN res_partner cp ON cp.id = COALESCE(p.commercial_partner_id, p.id)'


def day(column):
    """Kolom waktu UTC → tanggal Jakarta di SQL."""
    return f"({column} AT TIME ZONE 'UTC' AT TIME ZONE '{TZ_NAME}')::date"


class Facts:
    """Fakta satu perusahaan. `since`: baris rinci (diskon, HPP, produk) hanya dimuat mulai tanggal ini."""

    def __init__(self, env, company, since, today):
        self.env, self.company, self.since, self.today = env, company, since, today
        self.cr = env.cr
        self.args = {'company': company.id, 'since': since}
        env.flush_all()
        self._orders()
        self._invoices()
        self._cash()
        self._links()
        self._deals()
        self._deliveries()
        self._order_lines()
        self._margins()
        self._overrides()
        self._ratings()
        starts = [o.sq_date for o in self.orders if o.sq_date] + [o.so_date for o in self.orders if o.so_date] + [i.date for i in self.invoices]
        self.first_date = min(starts) if starts else None

    def rows(self, query, **extra):
        self.cr.execute(query, {**self.args, **extra})  # noqa: S608 - bagian yang disisipkan berasal dari konstanta berkas ini
        names = [c.name for c in self.cr.description]
        return [SimpleNamespace(**dict(zip(names, row))) for row in self.cr.fetchall()]

    # ------------------------------------------------------------------ penawaran dan pesanan
    def _orders(self):
        history = defaultdict(list)
        for row in self.rows("""SELECT h.res_id, h.previous_owner_id AS old, h.new_owner_id AS new, h.changed_at AS at FROM clickerp_ownership_history h
                                JOIN sale_order so ON so.id = h.res_id AND so.company_id = %(company)s
                                WHERE h.res_model = 'sale.order' AND h.kind = 'owner' ORDER BY h.changed_at, h.id"""):
            history[row.res_id].append(row)
        self.orders = self.rows(f"""
            SELECT so.id, so.name, so.state, so.user_id, so.team_id, so.opportunity_id AS lead_id, so.date_order, so.create_date, so.write_date, so.validity_date, so.delivery_status, so.invoice_status,
                   so.first_confirmed_at, so.cancelled_at, so.amount_untaxed::text AS amount, COALESCE(NULLIF(so.currency_rate, 0), 1)::text AS rate,
                   {CUSTOMER} AS customer, v.sent_at, v.fallback_at, v.versions, last.amount AS sent_amount
              FROM sale_order so {CUSTOMER_JOIN.format('so')}
              LEFT JOIN (SELECT order_id, MIN(sent_at) AS sent_at, MIN(date_order) AS fallback_at, COUNT(*) AS versions FROM clickerp_quotation_version GROUP BY order_id) v ON v.order_id = so.id
              LEFT JOIN LATERAL (SELECT amount_untaxed::text AS amount FROM clickerp_quotation_version WHERE order_id = so.id ORDER BY revision DESC LIMIT 1) last ON TRUE
             WHERE so.company_id = %(company)s ORDER BY so.id""")
        for order in self.orders:
            changes = history.get(order.id, [])
            order.customer = order.customer or 0
            order.rate = D(order.rate)
            final = order.state in ('sent', 'sale')
            order.value = D(order.amount if final or order.sent_amount is None else order.sent_amount) / order.rate
            issued = bool(order.versions) or final
            moment = order.sent_at or order.fallback_at or min(order.create_date, order.date_order or order.create_date)
            # Pesanan yang langsung dikonfirmasi: penawarannya tidak mungkin lebih baru dari konfirmasinya.
            if order.state == 'sale' and order.date_order:
                moment = min(moment, order.date_order)
            order.sq_date = local_date(moment) if issued else None
            order.sq_estimated = issued and not order.sent_at
            order.sq_user = self._owner(changes, moment, order.user_id)
            order.so_date = local_date(order.date_order) if order.state == 'sale' and order.date_order else None
            order.so_user = self._owner(changes, order.date_order, order.user_id) if order.so_date else None
            gone = (order.cancelled_at or order.write_date) if order.state == 'cancel' else None
            order.gone_date = local_date(gone) if gone else None
            order.gone_estimated = bool(gone) and not order.cancelled_at
            order.gone_user = self._owner(changes, gone, order.user_id) if gone else None
        self.order = {o.id: o for o in self.orders}

    @staticmethod
    def _owner(changes, moment, current):
        """Pemilik pada suatu waktu menurut riwayat PJ. Tanpa riwayat: pemilik saat ini."""
        if not changes or not moment:
            return current
        owner = changes[0].old or changes[0].new
        for change in changes:
            if change.at > moment:
                break
            owner = change.new
        return owner

    # ------------------------------------------------------------------ faktur, kas, piutang
    def _invoices(self):
        self.invoices = self.rows(f"""
            SELECT m.id, m.name, m.move_type, m.invoice_date AS date, COALESCE(m.sold_by_user_id, m.invoice_user_id) AS user_id, m.invoice_user_id AS holder_id, m.team_id, m.payment_state,
                   m.amount_untaxed_signed::text AS net, m.amount_total_signed::text AS total, {CUSTOMER} AS customer
              FROM account_move m {CUSTOMER_JOIN.format('m')}
             WHERE m.company_id = %(company)s AND m.state = 'posted' AND m.move_type IN ('out_invoice', 'out_receipt', 'out_refund') AND m.invoice_date IS NOT NULL ORDER BY m.id""")
        for inv in self.invoices:
            inv.net, inv.total, inv.customer = D(inv.net), D(inv.total), inv.customer or 0
            inv.refund = inv.move_type == 'out_refund'
            inv.cash, inv.paid_date = [], None
        self.invoice = {i.id: i for i in self.invoices}

    def _cash(self):
        """Kas = alokasi piutang ke jurnal pembayaran atau mutasi bank, dikalikan porsi akun kas pada jurnalnya.
        Potongan pajak dan selisih yang ikut melunasi faktur bukan kas."""
        allocations = self.rows("""
            SELECT l.move_id, cm.id AS cash_move, cm.date, (CASE WHEN l.id = r.debit_move_id THEN r.amount ELSE -r.amount END)::text AS amount
              FROM account_partial_reconcile r
              JOIN account_move_line l ON l.id IN (r.debit_move_id, r.credit_move_id)
              JOIN account_move m ON m.id = l.move_id AND m.company_id = %(company)s AND m.state = 'posted' AND m.move_type IN ('out_invoice', 'out_receipt', 'out_refund')
              JOIN account_account a ON a.id = l.account_id AND a.account_type = 'asset_receivable'
              JOIN account_move_line cl ON cl.id = CASE WHEN l.id = r.debit_move_id THEN r.credit_move_id ELSE r.debit_move_id END
              JOIN account_move cm ON cm.id = cl.move_id AND (cm.origin_payment_id IS NOT NULL OR cm.statement_line_id IS NOT NULL)
             ORDER BY cm.date, r.id""")
        share = {}
        if allocations:
            for row in self.rows("""
                    SELECT l.move_id, ABS(SUM(l.balance) FILTER (WHERE a.account_type = 'asset_cash' OR l.account_id = pay.outstanding_account_id))::text AS cash,
                           ABS(SUM(l.balance) FILTER (WHERE a.account_type = 'asset_receivable'))::text AS receivable
                      FROM account_move_line l JOIN account_account a ON a.id = l.account_id JOIN account_move m ON m.id = l.move_id
                      LEFT JOIN account_payment pay ON pay.id = m.origin_payment_id
                     WHERE l.move_id = ANY(%(moves)s) GROUP BY l.move_id""", moves=list({a.cash_move for a in allocations})):
                receivable = D(row.receivable)
                share[row.move_id] = min(D(row.cash) / receivable, D(1)) if receivable else ZERO
        for row in allocations:
            inv = self.invoice.get(row.move_id)
            if inv:
                inv.cash.append((row.date, D(row.amount) * share.get(row.cash_move, ZERO)))
        # Pembayaran tanpa jurnal melunasi faktur, tetapi tidak punya nilai alokasi yang bisa dibuktikan.
        unposted = defaultdict(list)
        for row in self.rows("""SELECT rel.invoice_id, pay.date, pay.id FROM account_move__account_payment rel JOIN account_payment pay ON pay.id = rel.payment_id
                                WHERE pay.company_id = %(company)s AND pay.move_id IS NULL AND pay.state IN ('in_process', 'paid') AND pay.payment_type = 'inbound'"""):
            unposted[row.invoice_id].append(row)
        self.unposted_payments = {row.id for rows in unposted.values() for row in rows}
        self.first_paid = {}
        for inv in self.invoices:
            days = [d for d, _amount in inv.cash] + [r.date for r in unposted.get(inv.id, [])]
            if not inv.refund and inv.payment_state in ('paid', 'in_payment') and inv.total and days:
                inv.paid_date = max(max(days), inv.date)
                if inv.customer and inv.paid_date < self.first_paid.get(inv.customer, inv.paid_date.max):
                    self.first_paid[inv.customer] = inv.paid_date

    def receivables(self, cutoff):
        """Saldo piutang per baris jatuh tempo pada tanggal batas, dengan cara yang sama seperti Umur Piutang di Laporan Keuangan.
        → (baris faktur bersaldo, kredit yang belum dialokasikan)."""
        rows = self.rows("""
            SELECT l.move_id, COALESCE(l.date_maturity, l.date) AS due, m.move_type,
                   (l.balance - COALESCE((SELECT SUM(r.amount) FROM account_partial_reconcile r WHERE r.debit_move_id = l.id AND r.max_date <= %(cutoff)s), 0)
                              + COALESCE((SELECT SUM(r.amount) FROM account_partial_reconcile r WHERE r.credit_move_id = l.id AND r.max_date <= %(cutoff)s), 0))::text AS residual
              FROM account_move_line l JOIN account_account a ON a.id = l.account_id AND a.account_type = 'asset_receivable' JOIN account_move m ON m.id = l.move_id
             WHERE l.company_id = %(company)s AND l.parent_state = 'posted' AND l.date <= %(cutoff)s""", cutoff=cutoff)
        open_lines, credit = [], ZERO
        for row in rows:
            residual = D(row.residual)
            inv = self.invoice.get(row.move_id)
            if abs(residual) < D('0.005'):
                continue
            if inv and not inv.refund and residual > 0:
                open_lines.append(SimpleNamespace(invoice=inv, due=row.due, amount=residual))
            elif residual < 0:
                credit -= residual
        return open_lines, credit

    # ------------------------------------------------------------------ relasi pesanan dan faktur
    def _links(self):
        self.order_invoices = defaultdict(set)
        for row in self.rows("""SELECT DISTINCT sol.order_id, l.move_id FROM sale_order_line_invoice_rel rel JOIN sale_order_line sol ON sol.id = rel.order_line_id
                                JOIN sale_order so ON so.id = sol.order_id AND so.company_id = %(company)s JOIN account_move_line l ON l.id = rel.invoice_line_id"""):
            inv = self.invoice.get(row.move_id)
            if inv and not inv.refund:
                self.order_invoices[row.order_id].add(row.move_id)

    # ------------------------------------------------------------------ menang dan kalah
    def _deals(self):
        """Satu kesepakatan = satu peluang CRM, atau satu penawaran bila tanpa peluang."""
        leads = {r.id: r for r in self.rows("""
            SELECT l.id, l.name, l.won_status, l.date_closed, l.write_date, l.user_id, l.team_id, COALESCE(lr.name->>'id_ID', lr.name->>'en_US') AS reason, NULLIF(TRIM(l.lost_competitor), '') AS rival
              FROM crm_lead l LEFT JOIN crm_lost_reason lr ON lr.id = l.lost_reason_id
             WHERE l.id IN (SELECT opportunity_id FROM sale_order WHERE company_id = %(company)s AND opportunity_id IS NOT NULL)""")}
        inquiry = {r.order_id: r.reason for r in self.rows("""
            SELECT DISTINCT ON (sol.order_id) sol.order_id, i.lost_reason AS reason FROM pi_inquiry i JOIN pi_inquiry_line il ON il.inquiry_id = i.id JOIN sale_order_line sol ON sol.id = il.sale_line_id
             WHERE i.company_id = %(company)s AND COALESCE(TRIM(i.lost_reason), '') != '' ORDER BY sol.order_id, i.id DESC""")}
        # Jendela Tutup Peluang menulis alasan dan pesaing di penawarannya juga, untuk penawaran tanpa peluang.
        closed = {r.id: r for r in self.rows("""
            SELECT so.id, COALESCE(lr.name->>'id_ID', lr.name->>'en_US') AS reason, NULLIF(TRIM(so.lost_competitor), '') AS rival
              FROM sale_order so LEFT JOIN crm_lost_reason lr ON lr.id = so.lost_reason_id
             WHERE so.company_id = %(company)s AND so.state = 'cancel' AND (so.lost_reason_id IS NOT NULL OR COALESCE(TRIM(so.lost_competitor), '') != '')""")}
        rivals = defaultdict(list)
        for row in self.rows("""
                SELECT d.order_id, TRIM(d.competitor_ref) AS name FROM clickerp_quotation_discount d WHERE d.company_id = %(company)s AND COALESCE(TRIM(d.competitor_ref), '') != ''
                UNION SELECT sol.order_id, TRIM(o.competitor_ref) FROM pi_price_override o JOIN pi_inquiry_line il ON il.id = o.line_id JOIN sale_order_line sol ON sol.id = il.sale_line_id
                 WHERE o.company_id = %(company)s AND COALESCE(TRIM(o.competitor_ref), '') != '' ORDER BY 1, 2"""):
            rivals[row.order_id].append(row.name)
        groups = defaultdict(list)
        for order in self.orders:
            if order.sq_date:
                groups[('lead', order.lead_id) if order.lead_id else ('order', order.id)].append(order)
        self.deals = []
        for (kind, key), orders in groups.items():
            lead = leads.get(key) if kind == 'lead' else None
            sold = sorted((o for o in orders if o.so_date), key=lambda o: (o.so_date, o.id))
            latest = max(orders, key=lambda o: (o.sq_date, o.id))
            deal = SimpleNamespace(orders=orders, latest=latest, value=latest.value, customer=latest.customer, team_id=latest.team_id, outcome='open', date=None, user=None, reason=None,
                                   estimated=False, rivals=sorted({name for o in orders for name in rivals.get(o.id, [])}))
            if sold:
                deal.outcome, deal.date, deal.user, deal.team_id, deal.latest = 'won', sold[0].so_date, sold[0].so_user, sold[0].team_id, sold[0]
                deal.value = sum((o.value for o in sold), ZERO)
            elif lead and lead.won_status == 'lost':
                deal.outcome, deal.date, deal.user = 'lost', local_date(lead.date_closed or lead.write_date), lead.user_id or latest.user_id
                deal.estimated = not lead.date_closed
            elif all(o.state == 'cancel' for o in orders) and not any(o.first_confirmed_at for o in orders):
                last = max(orders, key=lambda o: (o.gone_date, o.id))
                deal.outcome, deal.date, deal.user, deal.estimated = 'lost', last.gone_date, last.gone_user, last.gone_estimated
            if deal.outcome == 'lost':
                mine = [closed[o.id] for o in sorted(orders, key=lambda o: (o.gone_date or o.sq_date, o.id), reverse=True) if o.id in closed]
                deal.reason = (lead.reason if lead else None) or next((c.reason for c in mine if c.reason), None) or next((inquiry[o.id] for o in orders if inquiry.get(o.id)), None)
                # Pesaing yang dicatat saat ditutup adalah pemenangnya. Sebutan di pengajuan harga hanya dipakai bila itu kosong, supaya satu pesaing tidak terhitung dua kali.
                winner = (lead.rival if lead else None) or next((c.rival for c in mine if c.rival), None)
                deal.rivals = [winner] if winner else deal.rivals
            self.deals.append(deal)

    # ------------------------------------------------------------------ pengiriman
    def _deliveries(self):
        self.deliveries = self.rows(f"""
            SELECT pk.id, pk.name, {day('pk.date_done')} AS date, pk.date_done, pk.sale_id AS order_id, pt.code != 'incoming' AS outgoing,
                   COALESCE(SUM(CASE WHEN sol.product_uom_qty != 0 AND mv.product_id = sol.product_id
                                     THEN mv.quantity * mu.factor / NULLIF(su.factor, 0) * sol.price_subtotal / sol.product_uom_qty END), 0)::text AS amount,
                   BOOL_OR(mv.sale_line_id IS NOT NULL AND mv.product_id != sol.product_id) AS kit
              FROM stock_picking pk JOIN stock_picking_type pt ON pt.id = pk.picking_type_id JOIN stock_move mv ON mv.picking_id = pk.id AND mv.state = 'done'
              JOIN sale_order so ON so.id = pk.sale_id AND so.company_id = %(company)s
              LEFT JOIN sale_order_line sol ON sol.id = mv.sale_line_id LEFT JOIN uom_uom mu ON mu.id = mv.uom_id LEFT JOIN uom_uom su ON su.id = sol.product_uom_id
              JOIN stock_location dest ON dest.id = mv.location_dest_id JOIN stock_location origin ON origin.id = mv.location_id
             WHERE pk.state = 'done' AND (dest.usage = 'customer' OR (origin.usage = 'customer' AND pt.code = 'incoming')) GROUP BY pk.id, pt.code ORDER BY pk.id""")
        self.delivered_orders = set()
        for row in self.deliveries:
            order = self.order[row.order_id]
            row.amount = D(row.amount) / order.rate
            row.user, row.team_id = order.so_user or order.user_id, order.team_id
            if row.outgoing:
                self.delivered_orders.add(row.order_id)

    # ------------------------------------------------------------------ baris pesanan: diskon dan cross-sell
    def _order_lines(self):
        self.order_lines = defaultdict(list)
        for row in self.rows("""
                SELECT sol.order_id, sol.product_id, sol.price_subtotal::text AS net, COALESCE(sol.discount, 0)::text AS discount, (sol.price_unit * sol.product_uom_qty)::text AS gross,
                       sol.reward_id IS NOT NULL OR sol.product_id = c.sale_discount_product_id AS promo, t.categ_id, t.type = 'service' AS service
                  FROM sale_order_line sol JOIN sale_order so ON so.id = sol.order_id JOIN res_company c ON c.id = so.company_id
                  LEFT JOIN product_product pp ON pp.id = sol.product_id LEFT JOIN product_template t ON t.id = pp.product_tmpl_id
                 WHERE so.company_id = %(company)s AND so.state = 'sale' AND so.date_order >= %(since)s::timestamp - interval '1 day'
                   AND sol.display_type IS NULL AND NOT COALESCE(sol.is_downpayment, FALSE) AND sol.product_uom_qty != 0"""):
            rate, percent = self.order[row.order_id].rate, D(row.discount)
            row.net = D(row.net) / rate
            if row.promo or row.net < 0:
                row.cut = max(-row.net, ZERO)
            elif percent >= 100:
                row.cut = D(row.gross) / rate
            else:
                row.cut = row.net * percent / (100 - percent)
            row.goods = bool(row.product_id) and not row.promo and row.net >= 0
            self.order_lines[row.order_id].append(row)

    def _overrides(self):
        """Persetujuan harga di bawah batas: Ajukan Diskon (disetujui atasan) dan override Rincian Harga. Yang berlaku tanpa keputusan tidak dihitung."""
        self.overrides = defaultdict(int)
        for row in self.rows("""
                SELECT order_id, COUNT(*) AS n FROM (
                    SELECT d.order_id, 'd' AS kind, d.id FROM clickerp_quotation_discount d WHERE d.company_id = %(company)s AND d.state = 'approved'
                    UNION SELECT sol.order_id, 'o', o.id FROM pi_price_override o JOIN pi_inquiry_line il ON il.id = o.line_id JOIN sale_order_line sol ON sol.id = il.sale_line_id
                     WHERE o.company_id = %(company)s AND o.state = 'approved' AND o.discount_id IS NULL) x WHERE order_id IS NOT NULL GROUP BY order_id"""):
            self.overrides[row.order_id] = row.n

    # ------------------------------------------------------------------ HPP
    def _margins(self):
        """HPP per baris faktur, dari sumber yang paling nyata: jurnal HPP, nilai stok terkirim, pembelian tertaut, lalu estimasi."""
        self.margins = defaultdict(list)
        rows = self.rows("""
            SELECT l.id, l.move_id, l.product_id, l.quantity::text AS qty, (-l.balance)::text AS net, COALESCE(l.is_downpayment, FALSE) AS downpayment, m.move_type = 'out_refund' AS refund,
                   sl.id AS sale_line, sl.unit_cost AS order_cost, sl.rate, (COALESCE(lu.factor, 1) / COALESCE(NULLIF(su.factor, 0), 1))::text AS to_sale,
                   (COALESCE(lu.factor, 1) / COALESCE(NULLIF(tu.factor, 0), 1))::text AS to_product, (pp.standard_price->>%(company)s::text) AS standard, cogs.amount AS cogs
              FROM account_move_line l JOIN account_move m ON m.id = l.move_id
              LEFT JOIN LATERAL (SELECT sol.id, sol.product_uom_id, sol.purchase_price::text AS unit_cost, COALESCE(NULLIF(so.currency_rate, 0), 1)::text AS rate
                                   FROM sale_order_line_invoice_rel rel JOIN sale_order_line sol ON sol.id = rel.order_line_id JOIN sale_order so ON so.id = sol.order_id
                                  WHERE rel.invoice_line_id = l.id ORDER BY sol.id LIMIT 1) sl ON TRUE
              LEFT JOIN product_product pp ON pp.id = l.product_id LEFT JOIN product_template t ON t.id = pp.product_tmpl_id
              LEFT JOIN uom_uom lu ON lu.id = l.product_uom_id LEFT JOIN uom_uom su ON su.id = sl.product_uom_id LEFT JOIN uom_uom tu ON tu.id = t.uom_id
              LEFT JOIN (SELECT c.cogs_origin_id, SUM(c.balance)::text AS amount FROM account_move_line c JOIN account_account a ON a.id = c.account_id AND a.account_type LIKE 'expense%%'
                          WHERE c.display_type = 'cogs' AND c.company_id = %(company)s GROUP BY c.cogs_origin_id) cogs ON cogs.cogs_origin_id = l.id
             WHERE m.company_id = %(company)s AND m.state = 'posted' AND m.move_type IN ('out_invoice', 'out_receipt', 'out_refund') AND m.invoice_date >= %(since)s AND l.display_type = 'product'""")
        lines = list({r.sale_line for r in rows if r.sale_line})
        stock, returned, bought = {}, set(), {}
        if lines:
            for row in self.rows("""
                    SELECT mv.sale_line_id AS id, SUM(CASE WHEN dest.usage = 'customer' THEN ABS(mv.value) WHEN origin.usage = 'customer' THEN -ABS(mv.value) ELSE 0 END)::text AS value,
                           BOOL_OR(origin.usage = 'customer') AS returned, MAX(sol.qty_delivered)::text AS delivered
                      FROM stock_move mv JOIN sale_order_line sol ON sol.id = mv.sale_line_id JOIN stock_location dest ON dest.id = mv.location_dest_id JOIN stock_location origin ON origin.id = mv.location_id
                     WHERE mv.sale_line_id = ANY(%(lines)s) AND mv.state = 'done' GROUP BY mv.sale_line_id""", lines=lines):
                if row.returned:
                    returned.add(row.id)
                if D(row.delivered) > 0 and D(row.value) > 0:
                    stock[row.id] = D(row.value) / D(row.delivered)
            for row in self.rows("""
                    SELECT pol.sale_line_id AS id, SUM(pol.price_subtotal / COALESCE(NULLIF(po.currency_rate, 0), 1))::text AS value,
                           SUM(pol.product_qty * COALESCE(pu.factor, 1) / COALESCE(NULLIF(su.factor, 0), 1))::text AS qty
                      FROM purchase_order_line pol JOIN purchase_order po ON po.id = pol.order_id AND po.state IN ('purchase', 'done') JOIN sale_order_line sol ON sol.id = pol.sale_line_id
                      LEFT JOIN uom_uom pu ON pu.id = pol.uom_id LEFT JOIN uom_uom su ON su.id = sol.product_uom_id
                     WHERE pol.sale_line_id = ANY(%(lines)s) GROUP BY pol.sale_line_id""", lines=lines):
                if D(row.qty) > 0 and D(row.value) > 0:
                    bought[row.id] = D(row.value) / D(row.qty)
        for row in rows:
            if row.downpayment:
                continue
            net, sign = D(row.net), -1 if row.refund else 1
            qty = D(row.qty) * sign
            in_sale_unit = qty * D(row.to_sale)
            if row.cogs is not None:
                cost, source = D(row.cogs), 'journal'
            elif net * sign <= 0 or (row.refund and row.sale_line and row.sale_line not in returned):
                cost, source = ZERO, 'none'
            elif row.sale_line in stock:
                cost, source = in_sale_unit * stock[row.sale_line], 'stock'
            elif row.sale_line in bought:
                cost, source = in_sale_unit * bought[row.sale_line], 'purchase'
            elif D(row.order_cost) > 0:
                cost, source = in_sale_unit * D(row.order_cost) / D(row.rate), 'order'
            elif D(row.standard) > 0:
                cost, source = qty * D(row.to_product) * D(row.standard), 'standard'
            else:
                cost, source = None, 'unknown'
            self.margins[row.move_id].append((net, cost, source))

    # ------------------------------------------------------------------ kepuasan pelanggan
    def _ratings(self):
        self.ratings = None
        if 'clickerp.helpdesk.ticket' in self.env:
            self.ratings = self.rows(f"""SELECT id, {day('rating_date')} AS date, rating_value AS value FROM clickerp_helpdesk_ticket
                                         WHERE company_id = %(company)s AND rating_date IS NOT NULL AND rating_value > 0""")

    def category_tree(self, ids):
        if not ids:
            return frozenset()
        return frozenset(self.env['product.category'].sudo().with_context(active_test=False).search([('id', 'child_of', ids)]).ids)


class SalesReportFacts(models.AbstractModel):
    _name = 'clickerp.sales.report.facts'
    _description = 'Sumber Data Laporan Penjualan'

    @api.model
    def _today(self):
        return local_date(fields.Datetime.now())

    @api.model
    def _load(self, company, since):
        return Facts(self.sudo().env, company, since, self._today())
