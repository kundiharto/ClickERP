"""Kartu bergambar: perkiraan pendapatan, corong Inquiry, peta pengiriman, kalender dan jam pesanan, alur barang.

Aturannya sama dengan widget lain: hanya membaca, memakai hak pengguna, dan tidak punya rumus bisnis tandingan. Nama provinsi, negara, dan
gudang dibaca lewat dokumen yang memang boleh dilihat pengguna."""
from collections import defaultdict
from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields

from .forecast import MIN_MONTHS, project
from .period import BULAN
from .provinces import PROVINCES, province_of
from .registry import act_list, can_read, report_by, widget
from .widgets_kpi import companies, revenue_domain, sales_domain

HISTORY, AHEAD = 12, 6
OUTSIDE, UNKNOWN = 'Luar negeri', 'Alamat belum lengkap'


def _day(value):
    return value.date() if isinstance(value, datetime) else value


def _month(first):
    return {'label': BULAN[first.month - 1], 'title': f'{BULAN[first.month - 1]} {first.year}'}


# ---------------------------------------------------------------- pendapatan
@widget('forecast', ['account.invoice.report'], 'Perkiraan Pendapatan',
        'Nyata: Laporan Analisis Faktur per bulan, sebelum pajak, dikurangi nota kredit. Perkiraan: kelanjutan kecenderungan bulan-bulan itu, '
        'tanpa memperhitungkan musim atau pesanan yang sedang berjalan. Arsiran: rentang yang wajar menurut naik-turunnya selama ini.', icon='chart-spline', fixed=True)
def forecast(env, ctx):
    this = ctx.today.replace(day=1)
    start = this - relativedelta(months=HISTORY)
    domain = [*revenue_domain(env), ('invoice_date', '>=', fields.Date.to_string(start)), ('invoice_date', '<=', fields.Date.to_string(ctx.today))]
    rows = {_day(m): v or 0.0 for m, v in env['account.invoice.report']._read_group(domain, ['invoice_date:month'], ['price_subtotal:sum_currency'])}
    if not any(rows.values()):
        return None
    first = min(m for m, v in rows.items() if v)
    months = [m for m in (start + relativedelta(months=i) for i in range(HISTORY)) if m >= first]  # bulan sebelum data pertama bukan nol, tetapi belum ada
    values = [rows.get(m, 0.0) for m in months]
    now = rows.get(this, 0.0)
    future = [{**_month(this + relativedelta(months=i)), 'value': v, 'low': lo, 'high': hi} for i, (v, lo, hi) in enumerate(project(values, AHEAD + 1))]
    if future and now > future[0]['value']:     # bulan ini sudah melampaui perkiraannya
        future[0].update(value=now, low=now, high=max(now, future[0]['high']))
    return {'kind': 'money', 'actual': [{**_month(m), 'value': v} for m, v in zip(months, values)], 'now': {**_month(this), 'value': now}, 'future': future,
            'note': '' if future else f'Perkiraan muncul setelah ada {MIN_MONTHS} bulan penuh berisi faktur.',
            'action': act_list('Pendapatan per bulan', 'account.invoice.report', domain, ('graph', 'pivot'), report_by('invoice_date:month', 'price_subtotal'))}


# ---------------------------------------------------------------- Inquiry sampai lunas
@widget('funnel', ['pi.inquiry'], 'Inquiry sampai Lunas',
        'Inquiry pelanggan yang masuk pada rentang waktu yang dipilih, diikuti sampai sekarang: produknya dipastikan, dibuatkan penawaran, menjadi pesanan, '
        'dan fakturnya lunas. Inquiry yang baru masuk wajar belum sampai ke tahap akhir.', icon='target')
def funnel(env, ctx):
    Inquiry = env['pi.inquiry']
    domain = [('origin', '=', 'customer'), *companies(env), *ctx.current('pi.inquiry', 'create_date')]
    stages = [('Inquiry masuk', []), ('Produk dipastikan', [('line_ids.match_status', '=', 'ready')])]
    if can_read(env, 'sale.order'):
        line = 'line_ids.sale_line_id'
        stages += [('Penawaran dibuat', [(line, '!=', False)]), ('Jadi pesanan', [(f'{line}.order_id.state', 'in', env['sale.report']._get_done_states())])]
        if can_read(env, 'account.move'):
            stages.append(('Lunas', [(f'{line}.invoice_lines.move_id', 'any', [('state', '=', 'posted'), ('move_type', '=', 'out_invoice'), ('payment_state', 'in', ('paid', 'in_payment'))])]))
    steps = []
    for label, extra in stages:
        domain = [*domain, *extra]  # bertingkat: tahap berikutnya selalu bagian dari tahap sebelumnya
        steps.append({'label': label, 'value': Inquiry.search_count(domain), 'action': act_list(label, 'pi.inquiry', domain)})
    return {'steps': steps, 'empty': not steps[0]['value'], 'action': steps[0]['action']}


# ---------------------------------------------------------------- kapan pesanan datang
@widget('order_calendar', ['sale.order', 'sale.report'], 'Pesanan Setahun',
        'Jumlah pesanan penjualan terkonfirmasi per tanggal pesanan, 12 bulan terakhir. Tidak mengikuti rentang waktu yang dipilih.', icon='calendar-days', fixed=True)
def order_calendar(env, ctx):
    month = ctx.today.replace(day=1) - relativedelta(months=11)
    start = min(ctx.today - timedelta(days=ctx.today.weekday() + 51 * 7), month)
    monday = start - timedelta(days=start.weekday())
    domain = [*sales_domain(env), *ctx.between('sale.order', 'date_order', monday, ctx.today)]
    found = {_day(d): n for d, n in env['sale.order'].with_context(tz=ctx.tz.key)._read_group(domain, ['date_order:day'], ['__count'])}
    if not found:
        return None
    days = [found.get(monday + timedelta(days=i), 0) for i in range((ctx.today - monday).days + 1)]
    months = []
    for i in range(12):
        first = month + relativedelta(months=i)
        months.append({**_month(first), 'value': sum(n for d, n in found.items() if (d.year, d.month) == (first.year, first.month))})
    since = max(min(found), month)
    work = sum(1 for i in range((ctx.today - since).days + 1) if (since + timedelta(days=i)).weekday() < 5)
    weekday = sum(n for d, n in found.items() if d >= since and d.weekday() < 5)
    return {'start': fields.Date.to_string(monday), 'days': days, 'months': months, 'total': sum(m['value'] for m in months), 'busiest': max(days),
            'average': round(weekday / work, 1) if work else 0, 'domain': sales_domain(env), 'action': act_list('Pesanan setahun', 'sale.order', domain)}


@widget('order_hours', ['sale.order', 'sale.report'], 'Jam Ramai Pesanan',
        'Jumlah pesanan penjualan terkonfirmasi menurut jam pesanannya, pada rentang waktu yang dipilih dan menurut zona waktu Anda.', icon='clock')
def order_hours(env, ctx):
    domain = [*sales_domain(env), *ctx.current('sale.order', 'date_order')]
    hours = [0] * 24
    for hour, n in env['sale.order'].with_context(tz=ctx.tz.key)._read_group(domain, ['date_order:hour_number'], ['__count']):
        hours[int(hour)] += n
    return {'hours': hours, 'peak': hours.index(max(hours)), 'total': sum(hours), 'empty': not any(hours), 'action': act_list('Pesanan penjualan', 'sale.order', domain)}


# ---------------------------------------------------------------- barang
@widget('provinces', ['stock.picking', 'stock.warehouse'], 'Pengiriman per Provinsi',
        'Jumlah pengiriman ke pelanggan yang selesai pada rentang waktu yang dipilih, menurut provinsi di alamat tujuannya. Garis berawal dari provinsi gudang utama.', icon='map-pin')
def provinces(env, ctx):
    domain = [('state', '=', 'done'), ('picking_type_id.code', '=', 'outgoing'), *companies(env), *ctx.current('stock.picking', 'date_done')]
    count, states, other = defaultdict(int), defaultdict(list), 0
    for state, n in env['stock.picking']._read_group(domain, ['partner_id.state_id'], ['__count']):
        name = province_of(state.sudo())
        if name:
            count[name] += n
            states[name].append(state.id)
        else:
            other += n
    if not count and not other:
        return {'items': [], 'empty': True}
    total = sum(count.values()) + other
    items = [{'name': name, 'lon': PROVINCES[name][0], 'lat': PROVINCES[name][1], 'value': n, 'share': round(n * 100.0 / total, 1),
              'action': act_list(f'Pengiriman ke {name}', 'stock.picking', [*domain, ('partner_id.state_id', 'in', states[name])])} for name, n in sorted(count.items(), key=lambda kv: -kv[1])]
    home = province_of(env['stock.warehouse'].search(companies(env), limit=1).sudo().partner_id.state_id)
    return {'items': items, 'origin': {'name': home, 'lon': PROVINCES[home][0], 'lat': PROVINCES[home][1]} if home else None, 'total': total, 'other': other,
            'note': f'{other} pengiriman tanpa provinsi Indonesia di alamatnya.' if other else '', 'action': act_list('Pengiriman ke pelanggan', 'stock.picking', domain)}


def _capped(totals, limit):
    """Nama menurut jumlahnya; sisanya digabung sebagai Lainnya."""
    names = sorted(totals, key=lambda k: -totals[k])
    return names if len(names) <= limit else [*names[:limit - 1], 'Lainnya']


@widget('goods_flow', ['stock.picking', 'stock.warehouse'], 'Alur Barang',
        'Jumlah transfer gudang yang selesai pada rentang waktu yang dipilih: dari asalnya, lewat gudang, sampai ke tujuannya. '
        'Yang dihitung dokumennya, bukan unitnya, karena satuan barang berbeda-beda. Produksi: perintah produksi yang selesai.', icon='boxes')
def goods_flow(env, ctx):
    domain = [('state', '=', 'done'), *companies(env), *ctx.current('stock.picking', 'date_done')]
    home, into, out = env.company.sudo().country_id, defaultdict(int), defaultdict(int)
    groups = ['picking_type_id.warehouse_id', 'location_id.usage', 'location_dest_id.usage', 'partner_id.country_id', 'partner_id.state_id']
    for warehouse, source, target, country, state, n in env['stock.picking']._read_group(domain, groups, ['__count']):
        if source not in ('supplier', 'customer') and target not in ('supplier', 'customer'):
            continue    # pindah di dalam gudang sendiri
        hub = 'Kirim langsung' if source == 'supplier' and target == 'customer' else warehouse.sudo().name or 'Gudang'
        if source == 'supplier':
            into['Pemasok tanpa negara' if not country else 'Pemasok lokal' if country == home else 'Impor', hub] += n
        elif source == 'customer':
            into['Retur pelanggan', hub] += n
        if target == 'customer':
            name = province_of(state.sudo())
            out[hub, PROVINCES[name][2] if name else OUTSIDE if country and country != home else UNKNOWN] += n
        elif target == 'supplier':
            out[hub, 'Retur ke pemasok'] += n
    if can_read(env, 'mrp.production'):
        made = [('state', '=', 'done'), *companies(env), *ctx.current('mrp.production', 'date_finished')]
        for warehouse, n in env['mrp.production']._read_group(made, ['picking_type_id.warehouse_id'], ['__count']):
            into['Produksi sendiri', warehouse.sudo().name or 'Gudang'] += n
    if not into and not out:
        return {'left': [], 'empty': True}
    sources, hubs, targets = defaultdict(int), defaultdict(int), defaultdict(int)
    for (a, hub), n in into.items():
        sources[a] += n
        hubs[hub] += n
    for (hub, b), n in out.items():
        targets[b] += n
        hubs[hub] += n
    left, mid, right = _capped(sources, 5), _capped(hubs, 4), _capped(targets, 7)
    at = lambda names, name: names.index(name if name in names else 'Lainnya')  # noqa: E731
    first, second = [[0] * len(mid) for _ in left], [[0] * len(right) for _ in mid]
    for (a, hub), n in into.items():
        first[at(left, a)][at(mid, hub)] += n
    for (hub, b), n in out.items():
        second[at(mid, hub)][at(right, b)] += n
    return {'left': left, 'mid': mid, 'right': right, 'into': first, 'out': second, 'action': act_list('Transfer selesai', 'stock.picking', domain)}

