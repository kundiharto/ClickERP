"""Penawaran untuk Dikejar: penawaran terkirim yang bisa menutup sisa target bulan berjalan, di Scorecard Sales.

Dibaca langsung saat layar dibuka dengan hak pengguna sendiri, bukan disimpan di rekapan siap pakai: isinya selalu segar, dan tidak ada penawaran
yang tampil kepada orang yang tidak boleh membukanya. Laporan terkunci dan ekspor tidak memuatnya.

Urutannya tetap dan disebutkan di layar: kemendesakan menurut tabel Rekomendasi (dari masa berlakunya), kesiapan barang, lalu nilai dan umurnya.
Yang masa berlakunya sudah lewat ditaruh paling belakang karena harus diperpanjang dulu."""
from odoo import api, models

from ..lib import present
from ..lib.metrics import M
from ..lib.numbers import D, group, rupiah
from ..lib.periods import local_date, show_date

SHOWN = 10
POOL = 60       # stok hanya dihitung untuk yang teratas menurut kemendesakan dan nilai, supaya layarnya tetap ringan
SCAN = 500
BEFORE_TAX = ('so_value', 'net_sales', 'invoice_value', 'invoice_paid_value')     # satuannya sama dengan nilai penawaran


class SalesReportPage(models.AbstractModel):
    _inherit = 'clickerp.sales.report.page'

    # ------------------------------------------------------------------ sisa target
    @api.model
    def _left_cell(self, line):
        """Sisa dalam satuan metriknya. Untuk metrik yang makin kecil makin baik, yang ditulis kelebihannya."""
        if line['actual'] is None or line['target'] is None:
            return present.EMPTY
        spec = M[line['key']]
        gap = (D(line['target']) - D(line['actual'])) * (1 if spec.higher else -1)
        text = f"{group(abs(gap) * 100 if gap > 0 else 0, 1).removesuffix(',0')} poin" if spec.unit == 'percent' else present.show(line['key'], max(gap, D(0)))
        return text if spec.higher or gap <= 0 else {'text': f'Lebih {text}', 'tone': 'rose'}

    @api.model
    def _money_gap(self, report):
        """(metrik, sisa) target uang yang belum tercapai pada bulan berjalan. Kosong bila tidak ada lagi yang perlu dikejar."""
        if report['locked'] or report['period']['kind'] != 'month' or not report['period']['running']:
            return None
        gaps = {li['key']: D(li['target']) - D(li['actual']) for li in report['target']['lines']
                if M[li['key']].unit == 'money' and M[li['key']].higher and li['actual'] is not None and li['target'] is not None and D(li['target']) > D(li['actual'])}
        key = next((k for k in BEFORE_TAX if k in gaps), next(iter(gaps), None))
        return (key, gaps[key]) if key else None

    # ------------------------------------------------------------------ daftar
    @api.model
    def _chase_section(self, report):
        goal, person = self._money_gap(report), report['scope']['id']
        Order = self.env['sale.order']
        if not goal or not Order.has_access('read'):
            return []
        today = self.env['clickerp.sales.report.facts']._today()
        orders = Order.search([('company_id', '=', self.env.company.id), ('state', '=', 'sent'), ('user_id', '=', person)], order='date_order desc, id desc', limit=SCAN)
        if not orders and person != self.env.uid:       # daftar kosong di sini bisa berarti tidak berhak, jadi tidak dikatakan “tidak ada”
            return []
        rows = sorted((self._chase_row(order, today) for order in orders), key=lambda r: (r['expired'], r['rank'], -r['value']))[:POOL]
        for row in rows:
            row['stock'], row['stock_text'] = self._chase_stock(row['order'])
        rows.sort(key=lambda r: (r['expired'], r['rank'], r['stock'], -r['value'], -r['age']))
        key, gap = goal
        more = f' Menampilkan {SHOWN} dari {len(orders)} penawaran terkirim.' if len(orders) > SHOWN else ''
        return [{'type': 'table', 'title': 'Penawaran untuk Dikejar',
                 'hint': f'Sisa target {M[key].label} {rupiah(gap)}. Urut dari yang masa berlakunya hampir habis, lalu yang barangnya siap, lalu yang nilainya terbesar.{more}',
                 'empty': 'Tidak ada penawaran terkirim yang menunggu jawaban. Kirim penawaran baru untuk menutup sisanya.',
                 'columns': ['Penawaran', 'Pelanggan', 'Nilai', 'Berlaku sampai', 'Keterangan', 'Tindak lanjut'],
                 'rows': [[{'text': row['order'].name, 'action': {'window': {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': row['order'].id, 'views': [[False, 'form']]}}},
                           row['order'].partner_id.sudo().commercial_partner_id.name or present.EMPTY, rupiah(row['value']).replace(' ', '\N{NO-BREAK SPACE}'),
                           show_date(row['order'].validity_date) if row['order'].validity_date else 'Tanpa batas',
                           self._chase_why(row, gap if key in BEFORE_TAX else None), self._chase_next(row['order'], person, today)] for row in rows[:SHOWN]]}]

    @api.model
    def _chase_row(self, order, today):
        until = order.validity_date
        sent = max(order.sudo().version_ids.filtered('sent_at').mapped('sent_at'), default=order.date_order)
        return {'order': order, 'value': D(order.amount_untaxed) / D(order.currency_rate or 1), 'left': (until - today).days if until else None, 'expired': bool(until) and until < today,
                'age': max((today - local_date(sent)).days, 0), 'rank': self.env['clickerp.insight.engine']._weigh('info', until and until.isoformat(), today)[2]}

    @api.model
    def _chase_stock(self, order):
        """→ (urutan, kalimat) dari stok bebas saat ini. Jasa dan barang yang stoknya tidak dihitung tidak menahan apa pun."""
        lines = order.order_line.filtered(lambda l: l._quote_has_stock_status() and l.product_id.is_storable and l.product_uom_qty > 0)
        if not lines:
            return 0, ''
        found = [(line._quote_ready_qty(), line.product_uom_qty) for line in lines]
        if all(ready >= asked for ready, asked in found):
            return 0, 'Barang siap.'
        if any(ready > 0 for ready, _asked in found):
            return 1, 'Sebagian barang siap.'
        days = max(line._quote_indent_days() for line in lines)
        return 2, f'Barang indent {days} hari.' if days else 'Barang indent.'

    @api.model
    def _chase_why(self, row, gap):
        left, parts = row['left'], []
        if row['expired']:
            parts.append(f'Masa berlakunya lewat {-left} hari, perpanjang dulu.')
        elif left is not None and left <= 7:
            parts.append(f'Masa berlakunya habis {left} hari lagi.' if left else 'Masa berlakunya habis hari ini.')
        parts += [row['stock_text'], f"Terkirim {row['age']} hari lalu." if row['age'] else 'Terkirim hari ini.']
        if gap and row['value'] >= gap:
            parts.append('Cukup untuk menutup sisa target.')
        return ' '.join(filter(None, parts))

    @api.model
    def _chase_next(self, order, person, today):
        """Tanggal tindak lanjut yang sudah ada, atau tombol untuk menjadwalkannya di penawaran itu."""
        activity = order.activity_ids.sorted('date_deadline')[:1]
        if activity:
            late = activity.date_deadline < today
            return {'text': f"{'Terlewat' if late else 'Dijadwalkan'} {show_date(activity.date_deadline)}", 'tone': 'rose' if late else 'mint'}
        return {'text': 'Jadwalkan Tindak Lanjut', 'action': {'window': {
            'type': 'ir.actions.act_window', 'name': 'Jadwalkan Tindak Lanjut', 'res_model': 'mail.activity.schedule', 'views': [[False, 'form']], 'target': 'new',
            'context': {'active_model': 'sale.order', 'active_id': order.id, 'active_ids': order.ids, 'default_activity_user_id': person}}}}
