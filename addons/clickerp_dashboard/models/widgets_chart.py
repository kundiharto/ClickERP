"""Grafik utama dan grafik distribusi (donat)."""
from odoo.fields import Domain

from .period import change
from .registry import act_list, by_date, can_read, report_by, widget
from .widgets_kpi import companies, payment_domain, purchase_domain, revenue_domain, sales_domain

# kode: (label, model, domain, field tanggal, ukuran, jenis, modul lain yang wajib terbaca)
SERIES = {
    'revenue': ('Pendapatan', 'account.invoice.report', revenue_domain, 'invoice_date', 'price_subtotal:sum_currency', 'money'),
    'sales': ('Penjualan', 'sale.report', sales_domain, 'date', 'price_subtotal:sum', 'money'),
    'purchase': ('Pembelian', 'purchase.report', purchase_domain, 'date_order', 'untaxed_total:sum', 'money'),
    'payment': ('Arus Pembayaran', 'account.payment', payment_domain, 'date', 'amount_company_currency_signed:sum', 'money'),
    'transfer': ('Transfer Selesai', 'stock.picking', lambda env: [('state', '=', 'done'), *companies(env)], 'date_done', '__count', 'int'),
    'leave': ('Cuti Disetujui', 'hr.leave', lambda env: [('state', '=', 'validate'), *companies(env)], 'request_date_from', '__count', 'int'),
    'activity': ('Tugas Dijadwalkan', 'mail.activity', lambda env: [('user_id', '=', env.uid), ('active', 'in', (True, False))], 'create_date', '__count', 'int'),
}
SERIES_SOURCE = {
    'revenue': 'Laporan Analisis Faktur, sebelum pajak, sudah dikurangi nota kredit',
    'sales': 'Laporan Analisis Penjualan, pesanan terkonfirmasi, sebelum pajak',
    'purchase': 'Laporan Analisis Pembelian, pesanan terkonfirmasi, sebelum pajak',
    'payment': 'Pembayaran masuk dikurangi keluar yang sudah dibayar',
    'transfer': 'Transfer gudang menurut tanggal selesai',
    'leave': 'Cuti disetujui menurut tanggal mulai',
    'activity': 'Aktivitas milik Anda menurut tanggal dibuat',
}


@widget('trend', [], 'Kinerja Bisnis', 'Sumber mengikuti pilihan di atas grafik.')
def trend(env, ctx, series='revenue'):
    if series not in SERIES or not can_read(env, SERIES[series][1]):
        return None
    label, model, domain_fn, fname, measure, kind = SERIES[series]
    domain = domain_fn(env)
    cur, prev, total, prev_total = ctx.series(model, domain, fname, measure)
    report = model.endswith('.report')
    return {'series': series, 'label': label, 'kind': kind, 'points': cur, 'prev_points': prev, 'labels': ctx.labels(), 'total': total,
            'prev_total': prev_total, 'change': change(total, prev_total), 'source': SERIES_SOURCE[series], 'empty': not any(cur) and not any(prev),
            'action': act_list(label, model, [*domain, *ctx.current(model, fname)], ('graph', 'pivot') if report else ('list', 'form'), by_date(ctx, fname, measure))}


# kode: (label pilihan, model, domain, field tanggal/None, kelompok, ukuran, jenis, nama untuk kelompok kosong)
SPLITS = {
    'team': ('Tim penjualan', 'sale.report', sales_domain, 'date', 'team_id', 'price_subtotal:sum', 'money', 'Tanpa tim'),
    'category': ('Kategori produk', 'sale.report', sales_domain, 'date', 'categ_id', 'price_subtotal:sum', 'money', 'Tanpa kategori'),
    'source': ('Sumber pelanggan', 'sale.report', sales_domain, 'date', 'source_id', 'price_subtotal:sum', 'money', 'Tidak dicatat'),
    'revenue_category': ('Pendapatan per kategori', 'account.invoice.report', revenue_domain, 'invoice_date', 'product_categ_id', 'price_subtotal:sum_currency', 'money', 'Tanpa kategori'),
    'purchase_category': ('Kategori pembelian', 'purchase.report', purchase_domain, 'date_order', 'category_id', 'untaxed_total:sum', 'money', 'Tanpa kategori'),
    'operation_type': ('Transfer terbuka per jenis', 'stock.picking', lambda env: [('state', 'in', ('confirmed', 'waiting', 'assigned')), *companies(env)], None, 'picking_type_id', '__count', 'int', 'Tanpa jenis'),
    'department': ('Karyawan per departemen', 'hr.employee', lambda env: [('company_id', 'in', [*env.companies.ids, False])], None, 'department_id', '__count', 'int', 'Tanpa departemen'),
    'project': ('Tugas proyek saya', 'project.task', lambda env: [('user_ids', 'in', env.uid), ('is_closed', '=', False)], None, 'project_id', '__count', 'int', 'Tugas pribadi'),
    'activity_type': ('Tugas saya per jenis', 'mail.activity', lambda env: [('user_id', '=', env.uid)], None, 'activity_type_id', '__count', 'int', 'Lainnya'),
}
MAX_SLICES = 5      # sesudah itu digabung sebagai Lainnya: warnanya hanya lima dan yang lebih kecil tidak terbaca
DOMINANT = .7       # satu cabang di atas ini berarti pembagiannya belum bercerita apa-apa
SPLIT_SOURCES = {
    'sale.report': 'Nilai pesanan penjualan terkonfirmasi sebelum pajak, dari laporan penjualan',
    'account.invoice.report': 'Nilai faktur pelanggan terbit sebelum pajak (Keuangan & Akuntansi ▸ Laporan ▸ Analisis Faktur)',
    'purchase.report': 'Nilai pesanan pembelian terkonfirmasi sebelum pajak, dari laporan pembelian',
}


def roll_up(rows):
    """[(kelompok, nilai)] → [(kelompok, nilai, id asal)]. Kategori yang terlalu banyak dinaikkan ke induknya: tingkat teratas,
    atau satu tingkat di bawahnya bila hampir semuanya berada di satu cabang."""
    plain = [(rec, value, rec.ids) for rec, value in rows]
    if len(rows) <= MAX_SLICES or 'parent_path' not in rows[0][0]._fields:
        return plain
    total = sum(v for _r, v in rows if v > 0)
    merged = plain
    for depth in (1, 2):
        found = {}
        for rec, value in rows:
            path = [int(i) for i in (rec.sudo().parent_path or '').split('/') if i]
            top = path[min(depth, len(path)) - 1] if path else False
            before = found.get(top, (0, []))
            found[top] = (before[0] + value, [*before[1], *rec.ids])
        merged = [(rows[0][0].browse(top or []), value, ids) for top, (value, ids) in found.items()]
        if max(v for _r, v, _i in merged) <= DOMINANT * total:
            break
    return merged


@widget('split', [], 'Distribusi Bisnis', 'Bagian tiap kelompok terhadap total pada rentang waktu yang dipilih.')
def split(env, ctx, by='team'):
    if by not in SPLITS or not can_read(env, SPLITS[by][1]):
        return None
    label, model, domain_fn, fname, group, measure, kind, blank = SPLITS[by]
    domain = [*domain_fn(env), *(ctx.current(model, fname) if fname else [])]
    rows = [(rec, value or 0) for rec, value in env[model]._read_group(domain, [group], [measure])]
    rows = roll_up(rows) if rows else []
    positive = sorted((r for r in rows if r[1] > 0), key=lambda r: -r[1])
    negative = [r for r in rows if r[1] < 0]
    total = sum(r[1] for r in positive)
    views = ('graph', 'pivot') if model.endswith('.report') else ('list', 'form')
    report = views[0] == 'graph'
    one = by_date(ctx, fname, measure) if report else None      # satu kelompok: perkembangannya per tanggal
    every = report_by(group, measure, 'pie') if report else None  # semua kelompok: pembagian yang sama seperti kartunya
    shown = positive[:MAX_SLICES]
    # nama kelompok (tim, kategori, dsb.) boleh dilihat lewat dokumen yang memang terbaca pengguna, sama seperti tampilan pivot Odoo
    items = []
    for rec, value, ids in shown:
        name = (rec.sudo().name if 'parent_path' in rec._fields else rec.sudo().display_name) or blank
        items.append({'id': rec.id or 0, 'label': name, 'value': value, 'share': round(value * 100.0 / total, 1),
                      'action': act_list(name, model, [*domain, (group, 'in', ids) if ids else (group, '=', False)], views, one)})
    rest = positive[len(shown):]
    if rest:
        value = sum(r[1] for r in rest)
        ids = [i for r in rest for i in r[2] or [False]]
        items.append({'id': -1, 'label': f'Lainnya ({len(rest)})', 'value': value, 'share': round(value * 100.0 / total, 1), 'other': True,
                      'action': act_list('Lainnya', model, list(Domain(domain) & Domain(group, 'in', ids)), views, every)})
    return {'by': by, 'label': label, 'kind': kind, 'total': total, 'items': items, 'empty': not items, 'current': fname is None,
            'source': SPLIT_SOURCES[model] + ' pada rentang waktu yang dipilih.' if model in SPLIT_SOURCES else 'Keadaan saat ini, tidak mengikuti rentang waktu.',
            'note': f'{len(negative)} kelompok bernilai negatif tidak digambar.' if negative else '',
            'action': act_list(label, model, domain, views, every)}
