"""Kartu daftar: produk, pelanggan, pemasok, tenggat, stok, dan sebagainya.
Setiap butir membawa model dan id sehingga dapat dibuka langsung."""
from odoo import fields

from .period import change, tgl
from .registry import act_list, can_read, report_by, widget
from .widgets_kpi import UNPAID, companies, purchase_domain, sales_domain

LIMIT = 5


def _top(env, ctx, model, domain, fname, group, measure, extra=None, limit=LIMIT):
    """Peringkat teratas periode ini beserta perubahan terhadap periode sebelumnya."""
    current = [*domain, *ctx.current(model, fname), (group, '!=', False)]
    rows = env[model]._read_group(current, [group], [measure, *(extra or [])], order=f'{measure} desc', limit=limit)
    rows = [r for r in rows if (r[1] or 0) > 0]
    ids = [r[0].id for r in rows]
    before = dict(env[model]._read_group([*domain, *ctx.previous(model, fname), (group, 'in', ids)], [group], [measure])) if ids else {}
    return [(r, change(r[1], before.get(r[0]) or 0.0)) for r in rows]


def _item(rec, value, delta=None, sub='', kind='money', image=None, **more):
    return {'model': rec._name, 'id': rec.id, 'name': rec.display_name, 'value': value, 'change': delta, 'sub': sub, 'kind': kind,
            'image': f'/web/image/{rec._name}/{rec.id}/{image}' if image else None, **more}


def _readable(rec):
    return rec.has_access('read')


@widget('top_products', ['sale.report', 'product.template'], 'Produk Teratas',
        'Laporan Analisis Penjualan: nilai sebelum pajak pesanan terkonfirmasi per produk pada rentang waktu yang dipilih.', icon='package')
def top_products(env, ctx):
    rows = _top(env, ctx, 'sale.report', sales_domain(env), 'date', 'product_tmpl_id', 'price_subtotal:sum', ['product_uom_qty:sum'])
    items = [_item(r[0], r[1], delta, f'{r[2]:g} terjual', image='image_128' if r[0].image_128 else None) for r, delta in rows if _readable(r[0])]
    return {'items': items, 'icon': 'package', 'action': act_list('Penjualan per produk', 'sale.report', [*sales_domain(env), *ctx.current('sale.report', 'date')],
                                                                  ('pivot', 'graph'), report_by('product_tmpl_id', 'price_subtotal'))}


@widget('top_customers', ['sale.report', 'res.partner'], 'Pelanggan Teratas',
        'Laporan Analisis Penjualan: nilai sebelum pajak pesanan terkonfirmasi per pelanggan pada rentang waktu yang dipilih.', icon='building-2')
def top_customers(env, ctx):
    rows = _top(env, ctx, 'sale.report', sales_domain(env), 'date', 'commercial_partner_id', 'price_subtotal:sum', ['name:count_distinct'])
    items = [_item(r[0], r[1], delta, f'{r[2]} pesanan', initials=True) for r, delta in rows if _readable(r[0])]
    return {'items': items, 'icon': 'building-2', 'action': act_list('Penjualan per pelanggan', 'sale.report', [*sales_domain(env), *ctx.current('sale.report', 'date')],
                                                                     ('pivot', 'graph'), report_by('commercial_partner_id', 'price_subtotal'))}


@widget('top_vendors', ['purchase.report', 'res.partner'], 'Pemasok Teratas',
        'Laporan Analisis Pembelian: nilai sebelum pajak pesanan terkonfirmasi per pemasok pada rentang waktu yang dipilih.', icon='truck')
def top_vendors(env, ctx):
    rows = _top(env, ctx, 'purchase.report', purchase_domain(env), 'date_order', 'commercial_partner_id', 'untaxed_total:sum', ['order_id:count_distinct'])
    items = [_item(r[0], r[1], delta, f'{r[2]} pesanan', initials=True, neutral=True) for r, delta in rows if _readable(r[0])]
    return {'items': items, 'icon': 'truck', 'action': act_list('Pembelian per pemasok', 'purchase.report', [*purchase_domain(env), *ctx.current('purchase.report', 'date_order')],
                                                                ('pivot', 'graph'), report_by('commercial_partner_id', 'untaxed_total'))}


@widget('top_purchased', ['purchase.report', 'product.template'], 'Produk Paling Banyak Dibeli',
        'Laporan Analisis Pembelian: nilai sebelum pajak pesanan terkonfirmasi per produk pada rentang waktu yang dipilih.', icon='package-open')
def top_purchased(env, ctx):
    rows = _top(env, ctx, 'purchase.report', purchase_domain(env), 'date_order', 'product_tmpl_id', 'untaxed_total:sum', ['qty_ordered:sum'])
    items = [_item(r[0], r[1], delta, f'{r[2]:g} dipesan', image='image_128' if r[0].image_128 else None, neutral=True) for r, delta in rows if _readable(r[0])]
    return {'items': items, 'icon': 'package-open', 'action': act_list('Pembelian per produk', 'purchase.report', [*purchase_domain(env), *ctx.current('purchase.report', 'date_order')],
                                                                       ('pivot', 'graph'), report_by('product_tmpl_id', 'untaxed_total'))}


def _open_balance(env, ctx, types, title, icon):
    domain = [*UNPAID, ('move_type', 'in', types), *companies(env)]
    today = fields.Date.to_string(ctx.today)
    sign = -1 if 'in_invoice' in types else 1
    groups = env['account.move']._read_group(domain, ['commercial_partner_id'], ['amount_residual_signed:sum', '__count'])
    late = dict(env['account.move']._read_group([*domain, ('invoice_date_due', '<', today)], ['commercial_partner_id'], ['__count']))
    rows = sorted(((p, sign * (total or 0), n) for p, total, n in groups if p and sign * (total or 0) > 0), key=lambda r: -r[1])[:LIMIT]
    items = [_item(p, total, sub=f'{n} dokumen', initials=True, badge=f'{late[p]} terlambat' if late.get(p) else '', badge_bad=True)
             for p, total, n in rows if _readable(p)]
    return {'items': items, 'icon': icon, 'action': act_list(title, 'account.move', domain)}


@widget('debtors', ['account.move', 'account.invoice.report'], 'Piutang Terbesar', 'Sisa tagihan faktur pelanggan yang belum lunas saat ini, per pelanggan.', icon='receipt')
def debtors(env, ctx):
    return _open_balance(env, ctx, ('out_invoice', 'out_refund'), 'Piutang belum dibayar', 'receipt')


@widget('creditors', ['account.move', 'purchase.order'], 'Utang Terbesar', 'Sisa tagihan pemasok yang belum lunas saat ini, per pemasok.', icon='banknote')
def creditors(env, ctx):
    return _open_balance(env, ctx, ('in_invoice', 'in_refund'), 'Utang belum dibayar', 'banknote')


@widget('low_stock', ['stock.warehouse.orderpoint'], 'Stok Menipis', 'Aturan pengisian ulang yang perlu dipesan; jumlahnya dihitung modul Inventaris.', icon='package-open')
def low_stock(env, ctx):
    domain = [('qty_to_order', '>', 0), *companies(env)]
    points = env['stock.warehouse.orderpoint'].search(domain, limit=LIMIT)
    items = [_item(p.product_id, p.qty_to_order, sub=f'Stok {p.qty_on_hand:g} · minimum {p.product_min_qty:g} {p.uom_id.name}', kind='qty', prefix='Pesan')
             for p in points if _readable(p.product_id)]
    return {'items': items, 'icon': 'package-open', 'empty_text': 'Semua stok berada di atas batas minimum.',
            'action': act_list('Stok perlu diisi', 'stock.warehouse.orderpoint', domain, ('list',))}


@widget('late_transfers', ['stock.picking'], 'Transfer Mendesak', 'Transfer gudang terbuka, diurutkan dari jadwal paling awal.', icon='truck')
def late_transfers(env, ctx):
    domain = [('state', 'in', ('confirmed', 'waiting', 'assigned')), *companies(env)]
    items = []
    for p in env['stock.picking'].search(domain, order='scheduled_date, id', limit=LIMIT):
        day = fields.Datetime.context_timestamp(env.user, p.scheduled_date).date()
        items.append(_item(p, None, sub=p.partner_id.sudo().display_name or p.picking_type_id.sudo().name or '', badge=due_label(day, ctx.today), badge_bad=day < ctx.today))
    return {'items': items, 'icon': 'truck', 'empty_text': 'Tidak ada transfer yang terbuka.', 'action': act_list('Transfer terbuka', 'stock.picking', domain)}


@widget('upcoming_leaves', ['hr.leave', 'hr.employee'], 'Cuti Mendatang', 'Cuti yang disetujui dan belum berakhir, dari yang paling dekat.', icon='calendar-days')
def upcoming_leaves(env, ctx):
    domain = [('state', '=', 'validate'), ('request_date_to', '>=', fields.Date.to_string(ctx.today)), *companies(env)]
    items = [_item(l, None, sub=f'{tgl(l.request_date_from)} – {tgl(l.request_date_to)}', badge='Sedang cuti' if l.request_date_from <= ctx.today else '',
                   title=l.employee_id.display_name) for l in env['hr.leave'].search(domain, order='request_date_from', limit=LIMIT)]
    return {'items': items, 'icon': 'calendar-days', 'empty_text': 'Belum ada cuti yang dijadwalkan.', 'action': act_list('Cuti mendatang', 'hr.leave', domain)}


@widget('leave_requests', ['hr.leave', 'hr.employee'], 'Cuti Menunggu Keputusan', 'Pengajuan cuti yang belum diputuskan, dari yang paling lama.', icon='calendar-clock')
def leave_requests(env, ctx):
    domain = [('state', 'in', ('confirm', 'validate1')), *companies(env)]
    items = [_item(l, None, sub=f'{tgl(l.request_date_from)} – {tgl(l.request_date_to)}', title=l.employee_id.display_name)
             for l in env['hr.leave'].search(domain, order='create_date', limit=LIMIT)]
    return {'items': items, 'icon': 'calendar-clock', 'empty_text': 'Tidak ada pengajuan yang menunggu.', 'action': act_list('Cuti menunggu persetujuan', 'hr.leave', domain)}


def due_label(day, today):
    gap = (day - today).days
    if gap < 0:
        return f'Terlambat {-gap} hari'
    return {0: 'Hari ini', 1: 'Besok'}.get(gap, tgl(day))


@widget('deadlines', ['mail.activity'], 'Tenggat Terdekat', 'Aktivitas terjadwal milik Anda di semua modul, dari tenggat paling awal.', icon='calendar-clock')
def deadlines(env, ctx):
    domain = [('user_id', '=', env.uid)]
    items = []
    for a in env['mail.activity'].search(domain, order='date_deadline, id', limit=LIMIT):
        model = a.res_model if a.res_model in env else False
        rec = env[model].browse(a.res_id).exists() if model and a.res_id else None
        if rec is not None and not (rec and can_read(env, model) and _readable(rec)):
            rec = None
        items.append({'model': rec._name if rec else 'mail.activity', 'id': rec.id if rec else a.id, 'kind': 'text', 'value': None, 'change': None,
                      'name': a.summary or a.activity_type_id.sudo().name or 'Aktivitas', 'sub': rec.display_name if rec else '',
                      'badge': due_label(a.date_deadline, ctx.today), 'badge_bad': a.date_deadline < ctx.today})
    return {'items': items, 'icon': 'calendar-clock', 'empty_text': 'Tidak ada tenggat. Jadwalkan aktivitas dari dokumen mana pun lewat ikon jam.',
            'action': act_list('Tugas saya', 'mail.activity', domain, ('list',))}


@widget('project_tasks', ['project.task'], 'Tugas Proyek Saya', 'Tugas proyek yang ditugaskan kepada Anda dan belum selesai, dari tenggat paling awal.', icon='folder-kanban')
def project_tasks(env, ctx):
    domain = [('user_ids', 'in', env.uid), ('is_closed', '=', False)]
    items = []
    for t in env['project.task'].search(domain, order='date_deadline, priority desc, id', limit=LIMIT):
        day = fields.Datetime.context_timestamp(env.user, fields.Datetime.to_datetime(t.date_deadline)).date() if t.date_deadline else None
        items.append(_item(t, None, sub=t.project_id.sudo().display_name or 'Tugas pribadi', badge=due_label(day, ctx.today) if day else '', badge_bad=bool(day and day < ctx.today)))
    return {'items': items, 'icon': 'folder-kanban', 'empty_text': 'Tidak ada tugas proyek yang terbuka.', 'action': act_list('Tugas proyek saya', 'project.task', domain, ('list', 'kanban', 'form'))}


@widget('approvals', ['clickerp.approval.request'], 'Menunggu Persetujuan Saya', 'Permintaan di modul Persetujuan yang menunggu keputusan Anda.', icon='stamp')
def approvals(env, ctx):
    domain = [('state', '=', 'pending'), ('approver_ids', 'any', [('user_id', '=', env.uid), ('status', '=', 'pending')])]
    items = [_item(r, None, sub=f'{r.request_owner_id.sudo().name} · {r.category_id.sudo().name}')
             for r in env['clickerp.approval.request'].search(domain, order='create_date', limit=LIMIT)]
    return {'items': items, 'icon': 'stamp', 'empty_text': 'Tidak ada yang menunggu keputusan Anda.', 'action': act_list('Menunggu persetujuan saya', 'clickerp.approval.request', domain)}


@widget('attention', ['clickerp.insight'], 'Perlu Perhatian', 'Rekomendasi proaktif ClickERP (sama dengan ikon lampu di bilah atas), dihitung dengan hak akses Anda.', icon='lightbulb')
def attention(env, ctx):
    feed = env['clickerp.insight'].get_feed()['items']
    items = [{'model': i['res_model'], 'id': 0, 'insight': i['id'], 'name': i['title'], 'sub': i['body'], 'kind': 'text', 'value': None, 'change': None,
              'severity': i['severity'], 'action': act_list(i['title'], i['res_model'], i['domain'])} for i in feed[:LIMIT]]
    return {'items': items, 'icon': 'lightbulb', 'count': len(feed), 'empty_text': 'Semua aman. Tidak ada yang perlu ditindaklanjuti sekarang.'}
