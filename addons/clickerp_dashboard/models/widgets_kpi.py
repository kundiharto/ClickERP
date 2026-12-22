"""Kartu KPI. Angka diambil dari laporan/dokumen milik modulnya; tidak ada rumus bisnis baru di sini."""
from odoo import fields

from .period import change
from .registry import act_list, by_date, can_read, widget

VS = 'vs periode lalu'
OPEN_PICKING = [('state', 'in', ('confirmed', 'waiting', 'assigned'))]
OPEN_MO = [('state', 'in', ('confirmed', 'progress', 'to_close'))]
UNPAID = [('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]


def companies(env):
    return [('company_id', 'in', env.companies.ids)]


def flow(ctx, model, domain, fname, measure, name, kind='money', good='up', views=('graph', 'pivot', 'list')):
    """KPI arus: total periode berjalan dibanding periode sebelumnya."""
    cur, _prev, total, prev_total = ctx.series(model, domain, fname, measure)
    return {'value': total, 'kind': kind, 'change': change(total, prev_total), 'previous': prev_total, 'caption': VS, 'good': good,
            'points': cur, 'action': act_list(name, model, [*domain, *ctx.current(model, fname)], views, by_date(ctx, fname, measure))}


def incoming(ctx, sources):
    """Pertumbuhan dokumen baru untuk KPI posisi (jumlah terbuka saat ini): titik, total, total pembanding."""
    points, total, prev_total = [0.0] * ctx.size, 0.0, 0.0
    for model, domain in sources:
        cur, _prev, t, p = ctx.series(model, domain, 'create_date')
        points = [a + b for a, b in zip(points, cur)]
        total, prev_total = total + t, prev_total + p
    return points, total, prev_total


# ---------------------------------------------------------------- domain resmi yang dipakai KPI, grafik, dan daftar
def revenue_domain(env):
    return [('state', '=', 'posted'), ('move_type', 'in', ('out_invoice', 'out_refund', 'out_receipt')), *companies(env)]


def sales_domain(env):
    return [('state', 'in', env['sale.report']._get_done_states()), *companies(env)]


def purchase_domain(env):
    return [('state', '=', 'purchase'), *companies(env)]


def payment_domain(env):
    return [('state', 'in', ('paid', 'reconciled')), *companies(env)]


# ---------------------------------------------------------------- penjualan & keuangan
@widget('kpi_revenue', ['account.invoice.report'], 'Total Pendapatan',
        'Laporan Analisis Faktur: nilai sebelum pajak faktur pelanggan yang sudah diposting, dikurangi nota kredit, menurut tanggal faktur.',
        icon='wallet', color='violet')
def kpi_revenue(env, ctx):
    return flow(ctx, 'account.invoice.report', revenue_domain(env), 'invoice_date', 'price_subtotal:sum_currency', 'Pendapatan', views=('graph', 'pivot'))


@widget('kpi_sales_value', ['sale.report'], 'Nilai Penjualan',
        'Laporan Analisis Penjualan: nilai sebelum pajak pesanan yang sudah dikonfirmasi, menurut tanggal pesanan.',
        icon='trending-up', color='violet')
def kpi_sales_value(env, ctx):
    return flow(ctx, 'sale.report', sales_domain(env), 'date', 'price_subtotal:sum', 'Nilai penjualan', views=('graph', 'pivot'))


@widget('kpi_sales_orders', ['sale.order', 'sale.report'], 'Pesanan Penjualan',
        'Jumlah pesanan penjualan yang sudah dikonfirmasi, menurut tanggal pesanan.',
        icon='shopping-bag', color='coral')
def kpi_sales_orders(env, ctx):
    return flow(ctx, 'sale.order', sales_domain(env), 'date_order', '__count', 'Pesanan penjualan', 'int', views=('list', 'form'))


@widget('kpi_new_customers', ['res.partner', 'sale.order'], 'Pelanggan Baru',
        'Jumlah kontak utama yang tercatat sebagai pelanggan (pernah difakturkan atau ditandai pelanggan), menurut tanggal dibuat.',
        icon='user-plus', color='mint')
def kpi_new_customers(env, ctx):
    if 'customer_rank' not in env['res.partner']._fields:
        return None
    domain = [('customer_rank', '>', 0), ('parent_id', '=', False), ('company_id', 'in', [*env.companies.ids, False])]
    return flow(ctx, 'res.partner', domain, 'create_date', '__count', 'Pelanggan baru', 'int', views=('list', 'form'))


@widget('kpi_pipeline', ['crm.lead'], 'Nilai Peluang',
        'Jumlah perkiraan pendapatan semua peluang CRM yang masih terbuka saat ini. Persentase membandingkan jumlah peluang baru.',
        icon='target', color='blue')
def kpi_pipeline(env, ctx):
    domain = [('type', '=', 'opportunity'), ('company_id', 'in', [*env.companies.ids, False])]
    open_domain = [*domain, ('probability', '<', 100), ('active', '=', True)]
    count, value = env['crm.lead']._read_group(open_domain, [], ['__count', 'expected_revenue:sum'])[0]
    points, total, prev = incoming(ctx, [('crm.lead', domain)])
    return {'value': value or 0.0, 'kind': 'money', 'note': f'{count} peluang terbuka', 'change': change(total, prev), 'good': 'up',
            'caption': 'peluang baru', 'points': points, 'action': act_list('Peluang terbuka', 'crm.lead', open_domain, ('list', 'kanban', 'form'))}


def _residual(env, ctx, types, name):
    today = fields.Date.to_string(ctx.today)
    domain = [*UNPAID, ('move_type', 'in', types), *companies(env)]
    Move = env['account.move']
    count, total = Move._read_group(domain, [], ['__count', 'amount_residual_signed:sum'])[0]
    late, late_total = Move._read_group([*domain, ('invoice_date_due', '<', today)], [], ['__count', 'amount_residual_signed:sum'])[0]
    points = ctx.series('account.move', domain, 'invoice_date', 'amount_residual_signed:sum')[0]
    return {'value': abs(total or 0.0), 'kind': 'money', 'note': f'{count} dokumen', 'points': [abs(p) for p in points],
            'alert': f'{late} lewat jatuh tempo' if late else 'Tidak ada yang terlambat', 'alert_bad': bool(late),
            'caption_money': abs(late_total) if late else None,
            'action': act_list(name, 'account.move', domain)}


@widget('kpi_receivable', ['account.move', 'account.invoice.report'], 'Piutang Belum Dibayar',
        'Sisa tagihan faktur pelanggan (dikurangi nota kredit) yang sudah diposting dan belum lunas saat ini. Garis: sisa menurut tanggal faktur.',
        icon='receipt', color='coral')
def kpi_receivable(env, ctx):
    return _residual(env, ctx, ('out_invoice', 'out_refund'), 'Piutang belum dibayar')


@widget('kpi_payable', ['account.move', 'purchase.order'], 'Utang Belum Dibayar',
        'Sisa tagihan pemasok (dikurangi nota kredit) yang sudah diposting dan belum lunas saat ini. Garis: sisa menurut tanggal tagihan.',
        icon='banknote', color='amber')
def kpi_payable(env, ctx):
    return _residual(env, ctx, ('in_invoice', 'in_refund'), 'Utang belum dibayar')


@widget('kpi_net_payment', ['account.payment'], 'Arus Pembayaran Bersih',
        'Pembayaran masuk dikurangi pembayaran keluar yang sudah dibayar atau direkonsiliasi, menurut tanggal pembayaran.',
        icon='landmark', color='mint')
def kpi_net_payment(env, ctx):
    return flow(ctx, 'account.payment', payment_domain(env), 'date', 'amount_company_currency_signed:sum', 'Pembayaran', views=('list', 'graph', 'form'))


# ---------------------------------------------------------------- pembelian
@widget('kpi_purchase_value', ['purchase.report'], 'Nilai Pembelian',
        'Laporan Analisis Pembelian: nilai sebelum pajak pesanan pembelian yang sudah dikonfirmasi, menurut tanggal pesanan.',
        icon='shopping-cart', color='violet')
def kpi_purchase_value(env, ctx):
    return flow(ctx, 'purchase.report', purchase_domain(env), 'date_order', 'untaxed_total:sum', 'Nilai pembelian', good=None, views=('graph', 'pivot'))


@widget('kpi_purchase_orders', ['purchase.order'], 'Pesanan Pembelian',
        'Jumlah pesanan pembelian yang sudah dikonfirmasi, menurut tanggal pesanan.',
        icon='clipboard-list', color='blue')
def kpi_purchase_orders(env, ctx):
    return flow(ctx, 'purchase.order', purchase_domain(env), 'date_order', '__count', 'Pesanan pembelian', 'int', good=None, views=('list', 'form'))


@widget('kpi_rfq_open', ['purchase.order'], 'Permintaan Harga Terbuka',
        'Jumlah permintaan harga (RFQ) yang masih draf, terkirim, atau menunggu persetujuan saat ini. Persentase membandingkan pesanan yang baru dibuat.',
        icon='hourglass', color='amber')
def kpi_rfq_open(env, ctx):
    PO = env['purchase.order']
    domain = [('state', 'in', ('draft', 'sent', 'to approve')), *companies(env)]
    waiting = PO.search_count([('state', '=', 'to approve'), *companies(env)])
    points, total, prev = incoming(ctx, [('purchase.order', companies(env))])
    return {'value': PO.search_count(domain), 'kind': 'int', 'note': f'{waiting} menunggu persetujuan' if waiting else '',
            'change': change(total, prev), 'good': None, 'caption': 'dokumen baru', 'points': points,
            'action': act_list('Permintaan harga terbuka', 'purchase.order', domain)}


# ---------------------------------------------------------------- operasi
def operation_sources(env):
    out = []
    if can_read(env, 'stock.picking'):
        out.append(('stock.picking', [*OPEN_PICKING, *companies(env)], companies(env)))
    if can_read(env, 'mrp.production'):
        out.append(('mrp.production', [*OPEN_MO, *companies(env)], companies(env)))
    return out


@widget('kpi_operations', ['stock.picking'], 'Operasi Aktif',
        'Jumlah transfer gudang dan perintah produksi yang belum selesai saat ini. Persentase membandingkan dokumen yang baru dibuat.',
        icon='boxes', color='blue')
def kpi_operations(env, ctx):
    sources = operation_sources(env)
    counts = {model: env[model].search_count(domain) for model, domain, _all in sources}
    points, total, prev = incoming(ctx, [(model, everything) for model, _domain, everything in sources])
    mo = counts.get('mrp.production', 0)
    return {'value': sum(counts.values()), 'kind': 'int', 'note': f"{counts['stock.picking']} transfer · {mo} produksi" if mo else '',
            'change': change(total, prev), 'good': None, 'caption': 'dokumen baru', 'points': points,
            'action': act_list('Transfer terbuka', 'stock.picking', sources[0][1])}


@widget('kpi_operations_done', ['stock.picking'], 'Transfer Selesai',
        'Jumlah transfer gudang yang selesai, menurut tanggal selesai.', icon='package-check', color='mint')
def kpi_operations_done(env, ctx):
    return flow(ctx, 'stock.picking', [('state', '=', 'done'), *companies(env)], 'date_done', '__count', 'Transfer selesai', 'int', views=('list', 'form'))


@widget('kpi_operations_late', ['stock.picking'], 'Transfer Terlambat',
        'Jumlah transfer gudang terbuka yang tanggal jadwalnya sudah lewat. Garis: jumlah menurut tanggal jadwal.', icon='truck', color='coral')
def kpi_operations_late(env, ctx):
    domain = [*OPEN_PICKING, ('scheduled_date', '<', fields.Datetime.to_string(fields.Datetime.now())), *companies(env)]
    value = env['stock.picking'].search_count(domain)
    return {'value': value, 'kind': 'int', 'points': ctx.series('stock.picking', domain, 'scheduled_date')[0],
            'alert': 'Perlu ditindaklanjuti' if value else 'Semua tepat waktu', 'alert_bad': bool(value),
            'action': act_list('Transfer terlambat', 'stock.picking', domain)}


@widget('kpi_low_stock', ['stock.warehouse.orderpoint'], 'Stok Perlu Diisi',
        'Jumlah aturan pengisian ulang yang jumlah untuk dipesannya lebih dari nol, dihitung modul Inventaris.', icon='package-open', color='amber')
def kpi_low_stock(env, ctx):
    Orderpoint = env['stock.warehouse.orderpoint']
    domain = [('qty_to_order', '>', 0), *companies(env)]
    if not Orderpoint.search_count(companies(env), limit=1):
        return None
    value = Orderpoint.search_count(domain)
    return {'value': value, 'kind': 'int', 'points': [], 'alert': 'Perlu dipesan' if value else 'Stok mencukupi', 'alert_bad': bool(value),
            'action': act_list('Stok perlu diisi', 'stock.warehouse.orderpoint', domain, ('list',))}


# ---------------------------------------------------------------- SDM
@widget('kpi_employees', ['hr.employee'], 'Karyawan Aktif',
        'Jumlah karyawan aktif saat ini. Persentase membandingkan data karyawan yang baru dibuat.', icon='users', color='violet')
def kpi_employees(env, ctx):
    domain = [('company_id', 'in', [*env.companies.ids, False])]
    points, total, prev = incoming(ctx, [('hr.employee', domain)])
    return {'value': env['hr.employee'].search_count(domain), 'kind': 'int', 'note': f'{int(total)} baru periode ini', 'change': change(total, prev),
            'good': None, 'caption': 'karyawan baru', 'points': points, 'action': act_list('Karyawan', 'hr.employee', domain, ('list', 'kanban', 'form'))}


@widget('kpi_leave_today', ['hr.leave', 'hr.employee'], 'Cuti Hari Ini',
        'Jumlah cuti yang disetujui dan mencakup hari ini. Garis: cuti disetujui menurut tanggal mulai.', icon='calendar-off', color='coral')
def kpi_leave_today(env, ctx):
    approved = [('state', '=', 'validate'), *companies(env)]
    domain = [*approved, ('request_date_from', '<=', fields.Date.to_string(ctx.today)), ('request_date_to', '>=', fields.Date.to_string(ctx.today))]
    return {'value': env['hr.leave'].search_count(domain), 'kind': 'int', 'points': ctx.series('hr.leave', approved, 'request_date_from')[0],
            'caption': 'sedang tidak masuk', 'action': act_list('Cuti hari ini', 'hr.leave', domain)}


@widget('kpi_leave_requests', ['hr.leave', 'hr.employee'], 'Cuti Menunggu',
        'Jumlah pengajuan cuti yang belum diputuskan. Persentase membandingkan pengajuan baru.', icon='calendar-clock', color='amber')
def kpi_leave_requests(env, ctx):
    domain = [('state', 'in', ('confirm', 'validate1')), *companies(env)]
    points, total, prev = incoming(ctx, [('hr.leave', companies(env))])
    return {'value': env['hr.leave'].search_count(domain), 'kind': 'int', 'change': change(total, prev), 'good': None, 'caption': 'pengajuan',
            'points': points, 'action': act_list('Cuti menunggu persetujuan', 'hr.leave', domain)}


# ---------------------------------------------------------------- semua pengguna
@widget('kpi_tasks', ['mail.activity'], 'Tugas Menunggu',
        'Jumlah aktivitas terjadwal milik Anda di semua modul yang belum diselesaikan. Persentase membandingkan aktivitas yang baru dijadwalkan.',
        icon='list-todo', color='amber')
def kpi_tasks(env, ctx):
    mine = [('user_id', '=', env.uid)]
    late = env['mail.activity'].search_count([*mine, ('date_deadline', '<', fields.Date.to_string(ctx.today))])
    points, total, prev = incoming(ctx, [('mail.activity', [*mine, ('active', 'in', (True, False))])])
    return {'value': env['mail.activity'].search_count(mine), 'kind': 'int', 'note': f'{late} terlambat' if late else '', 'note_bad': bool(late),
            'change': change(total, prev), 'good': None, 'caption': 'jadwal baru', 'points': points,
            'action': act_list('Tugas saya', 'mail.activity', mine, ('list',))}


@widget('kpi_project_tasks', ['project.task'], 'Tugas Proyek Saya',
        'Jumlah tugas proyek yang ditugaskan kepada Anda dan belum selesai. Persentase membandingkan tugas yang baru dibuat.',
        icon='folder-kanban', color='mint')
def kpi_project_tasks(env, ctx):
    mine = [('user_ids', 'in', env.uid)]
    domain = [*mine, ('is_closed', '=', False)]
    points, total, prev = incoming(ctx, [('project.task', mine)])
    return {'value': env['project.task'].search_count(domain), 'kind': 'int', 'change': change(total, prev), 'good': None, 'caption': 'dokumen baru',
            'points': points, 'action': act_list('Tugas proyek saya', 'project.task', domain, ('list', 'kanban', 'form'))}


@widget('kpi_approvals', ['clickerp.approval.request'], 'Persetujuan Menunggu Saya',
        'Jumlah permintaan di modul Persetujuan yang menunggu keputusan Anda.', icon='stamp', color='violet')
def kpi_approvals(env, ctx):
    domain = [('state', '=', 'pending'), ('approver_ids', 'any', [('user_id', '=', env.uid), ('status', '=', 'pending')])]
    value = env['clickerp.approval.request'].search_count(domain)
    return {'value': value, 'kind': 'int', 'points': ctx.series('clickerp.approval.request', domain, 'create_date')[0],
            'alert': 'Perlu keputusan Anda' if value else 'Tidak ada yang tertunda', 'alert_bad': bool(value),
            'action': act_list('Menunggu persetujuan saya', 'clickerp.approval.request', domain)}


@widget('kpi_my_leaves', ['hr.leave'], 'Pengajuan Cuti Saya',
        'Jumlah pengajuan cuti Anda yang belum diputuskan. Garis: pengajuan Anda menurut tanggal dibuat.', icon='calendar-days', color='blue')
def kpi_my_leaves(env, ctx):
    mine = [('employee_id.user_id', '=', env.uid)]
    domain = [*mine, ('state', 'in', ('confirm', 'validate1'))]
    return {'value': env['hr.leave'].search_count(domain), 'kind': 'int', 'points': ctx.series('hr.leave', mine, 'create_date')[0],
            'caption': 'menunggu keputusan', 'action': act_list('Pengajuan cuti saya', 'hr.leave', domain)}
