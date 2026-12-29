"""Alat bisnis: menjawab pertanyaan kerja sehari-hari dalam satu panggilan. Terdaftar di mesin alat yang sama, jadi chat ClickERP ikut memakainya.
Semua berjalan dengan hak pengguna; bagian yang tidak boleh ia lihat dihilangkan dan disebutkan, bukan digagalkan seluruhnya."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import fields

from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _dump, _guard_domain, _propose, can_see_cost, register_tool

MAX_LINES = 30
MAX_PENDING = 20


# ------------------------------------------------------------------ pembantu
def _areas(ctx):
    """Bidang yang dibuka koneksi; None = tanpa batas (dipanggil dari chat ClickERP)."""
    connection = ctx['conversation'].sudo().connection_id
    return connection._areas() if connection else None


def _open(ctx, area):
    areas = _areas(ctx)
    return areas is None or area in areas


def _can_read(env, model):
    return model in env and env[model].has_access('read')


def _need(env, model, message):
    if not _can_read(env, model):
        raise ToolError(message)


def _date(value, name, default):
    if not value:
        return default
    try:
        return fields.Date.to_date(str(value))
    except ValueError:
        raise ToolError(f'{name} harus berupa tanggal, mis. 2026-01-31.') from None


def _utc(env, day):
    """Awal hari menurut zona waktu pengguna, dalam UTC tanpa zona (bentuk penyimpanan database)."""
    zone = ZoneInfo(env.context.get('tz') or env.user.tz or 'Asia/Jakarta')
    return datetime.combine(day, time.min, zone).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or not 0 < value <= 1_000_000:
        raise ToolError(f'{name} harus berupa angka lebih dari 0.')
    return value


def _pick(env, model, value, what, domain=(), limit=6):
    """Temukan satu rekaman dari ID atau nama. Bila ragu, kembalikan pilihannya; AI tidak boleh menebak."""
    Model = env[model]
    domain = [*domain, *_guard_domain(env, model)]
    if isinstance(value, int) and not isinstance(value, bool):
        found = Model.search([('id', '=', value), *domain], limit=1)
        if not found:
            raise ToolError(f'{what} dengan ID {value} tidak ditemukan atau tidak boleh Anda lihat.')
        return found
    text = str(value or '').strip()
    if len(text) < 2:
        raise ToolError(f'Isi {what.lower()} dengan nama (minimal 2 huruf) atau ID.')
    ids = [i for i, _name in Model.name_search(text, list(domain), limit=limit)]
    found = Model.browse(ids)
    exact = found.filtered(lambda r: (r.name or '').strip().lower() == text.lower())
    if len(exact) == 1:
        return exact
    if len(found) == 1:
        return found
    if not found:
        raise ToolError(f'{what} “{text}” tidak ditemukan.')
    options = '; '.join(f'{r.display_name} (ID {r.id})' for r in found)
    raise ToolError(f'Ada beberapa {what.lower()} yang cocok: {options}. Tanyakan kepada pengguna mana yang dimaksud, lalu panggil lagi dengan ID-nya.')


# ------------------------------------------------------------------ penjualan & pelanggan
def tool_customer_summary(env, args, ctx):
    _need(env, 'res.partner', 'Anda tidak punya izin membaca pelanggan.')
    partner = _pick(env, 'res.partner', args.get('pelanggan'), 'Pelanggan').commercial_partner_id
    today = fields.Date.context_today(env['res.partner'])
    out = {'pelanggan': {'id': partner.id, 'nama': partner.display_name, 'telepon': partner.phone or '', 'email': partner.email or '', 'kota': partner.city or ''}}
    hidden = []
    if _open(ctx, 'sales') and _can_read(env, 'sale.order'):
        Order = env['sale.order']
        base = [('partner_id', 'child_of', partner.id)]
        since = _utc(env, today - timedelta(days=365))
        out['penjualan_12_bulan'] = [
            {'mata_uang': currency.name, 'jumlah_pesanan': count, 'total': round(total, 2)}
            for currency, count, total in Order._read_group([*base, ('state', '=', 'sale'), ('date_order', '>=', since)], ['currency_id'], ['__count', 'amount_total:sum'])]
        out['pesanan_terbaru'] = [
            {'id': o.id, 'nomor': o.name, 'tanggal': str(fields.Datetime.context_timestamp(o, o.date_order).date()), 'total': o.amount_total, 'mata_uang': o.currency_id.name}
            for o in Order.search([*base, ('state', '=', 'sale')], order='date_order desc', limit=5)]
        out['penawaran_terbuka'] = [
            {'id': o.id, 'nomor': o.name, 'total': o.amount_total, 'mata_uang': o.currency_id.name, 'berlaku_sampai': str(o.validity_date or '')}
            for o in Order.search([*base, ('state', 'in', ('draft', 'sent'))], order='id desc', limit=5)]
    else:
        hidden.append('penjualan')
    if _open(ctx, 'sales') and _can_read(env, 'crm.lead'):
        out['peluang_terbuka'] = [
            {'nama': lead.name, 'tahap': lead.stage_id.name, 'perkiraan_nilai': lead.expected_revenue}
            for lead in env['crm.lead'].search([('partner_id', 'child_of', partner.id), ('type', '=', 'opportunity'), ('stage_id.is_won', '=', False)], limit=5)]
    if _open(ctx, 'finance') and _can_read(env, 'account.move'):
        out['piutang'] = _receivable(env, today, partner)
    else:
        hidden.append('piutang')
    if _open(ctx, 'service') and _can_read(env, 'clickerp.helpdesk.ticket'):
        out['tiket_terbuka'] = env['clickerp.helpdesk.ticket'].search_count([('partner_id', 'child_of', partner.id), ('closed', '=', False)])
    if hidden:
        out['tidak_ditampilkan'] = f'Bagian {", ".join(hidden)} di luar izin atau cakupan koneksi ini. Jangan menyebutnya kosong atau nol.'
    return _dump(out)


def tool_sales_summary(env, args, ctx):
    _need(env, 'sale.order', 'Anda tidak punya izin membaca penjualan.')
    Order = env['sale.order']
    today = fields.Date.context_today(Order)
    start = _date(args.get('dari'), 'dari', today.replace(day=1))
    end = _date(args.get('sampai'), 'sampai', today)
    if end < start or (end - start).days > 1100:
        raise ToolError('Periode tidak sah: “sampai” harus setelah “dari”, paling lama 3 tahun.')
    length = (end - start).days + 1

    def period(first, last):
        domain = [('state', '=', 'sale'), ('date_order', '>=', _utc(env, first)), ('date_order', '<', _utc(env, last + timedelta(days=1)))]
        return domain, [{'mata_uang': currency.name, 'jumlah_pesanan': count, 'total': round(total, 2)}
                        for currency, count, total in Order._read_group(domain, ['currency_id'], ['__count', 'amount_total:sum'])]

    domain, current = period(start, end)
    _previous_domain, previous = period(start - timedelta(days=length), start - timedelta(days=1))

    def top(field, label):
        rows = Order._read_group(domain, [field, 'currency_id'], ['__count', 'amount_total:sum'], order='amount_total:sum desc', limit=5)
        return [{label: record.display_name or '(kosong)', 'mata_uang': currency.name, 'jumlah_pesanan': count, 'total': round(total, 2)}
                for record, currency, count, total in rows]
    return _dump({'periode': {'dari': str(start), 'sampai': str(end)}, 'penjualan': current, 'periode_sebelumnya': previous,
                  'pelanggan_teratas': top('partner_id', 'pelanggan'), 'salesperson_teratas': top('user_id', 'salesperson'),
                  'penawaran_terbuka': Order.search_count([('state', 'in', ('draft', 'sent'))]),
                  'keterangan': 'Pesanan yang sudah dikonfirmasi, termasuk pajak, sebatas dokumen yang boleh Anda lihat. Mata uang tidak dijumlahkan satu sama lain.'})


# ------------------------------------------------------------------ keuangan
def _receivable(env, today, partner=None):
    """Piutang terbuka dalam mata uang perusahaan, dikelompokkan menurut keterlambatan."""
    domain = [('move_type', 'in', ('out_invoice', 'out_refund')), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
              ('company_id', '=', env.company.id)]
    if partner:
        domain.append(('commercial_partner_id', '=', partner.id))
    Move = env['account.move']

    def total(extra):
        return round(Move._read_group(domain + extra, [], ['amount_residual_signed:sum'])[0][0] or 0.0, 2)
    late30, late60, late90 = (today - timedelta(days=d) for d in (30, 60, 90))
    due = 'invoice_date_due'
    return {'mata_uang': env.company.currency_id.name, 'total': total([]),
            'belum_jatuh_tempo': total(['|', (due, '=', False), (due, '>=', today)]),
            'telat_1_30_hari': total([(due, '<', today), (due, '>=', late30)]),
            'telat_31_60_hari': total([(due, '<', late30), (due, '>=', late60)]),
            'telat_61_90_hari': total([(due, '<', late60), (due, '>=', late90)]),
            'telat_lebih_90_hari': total([(due, '<', late90)])}


def tool_overdue(env, args, ctx):
    _need(env, 'account.move', 'Anda tidak punya izin membaca faktur.')
    Move = env['account.move']
    today = fields.Date.context_today(Move)
    limit = max(1, min(int(args.get('maksimal') or 20), MAX_LINES))
    domain = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
              ('invoice_date_due', '<', today), ('company_id', '=', env.company.id)]
    invoices = Move.search(domain, order='invoice_date_due, id', limit=limit)
    count = Move.search_count(domain)
    return _dump({'ringkasan': _receivable(env, today), 'jumlah_faktur_telat': count, 'ditampilkan': len(invoices),
                  'faktur': [{'nomor': m.name, 'pelanggan': m.commercial_partner_id.display_name, 'pelanggan_id': m.commercial_partner_id.id,
                              'jatuh_tempo': str(m.invoice_date_due), 'telat_hari': (today - m.invoice_date_due).days, 'sisa': m.amount_residual,
                              'mata_uang': m.currency_id.name} for m in invoices],
                  'keterangan': 'Diurutkan dari yang paling lama terlambat. Ringkasan dalam mata uang perusahaan dan sudah dikurangi nota kredit.'})


# ------------------------------------------------------------------ stok
def tool_stock_check(env, args, ctx):
    if 'stock.quant' not in env:
        raise ToolError('Aplikasi Stok belum terpasang.')
    _need(env, 'product.product', 'Anda tidak punya izin membaca produk.')
    _need(env, 'stock.quant', 'Anda tidak punya izin membaca stok.')
    text = str(args.get('produk') or '').strip()
    if len(text) < 2:
        raise ToolError('Isi produk dengan nama, kode, atau barcode (minimal 2 huruf).')
    products = env['product.product'].browse([i for i, _n in env['product.product'].name_search(text, [], limit=10)])
    if not products:
        raise ToolError(f'Produk “{text}” tidak ditemukan.')
    return _dump({'produk': [
        {'id': p.id, 'nama': p.display_name, 'satuan': p.uom_id.name,
         **({'di_tangan': p.qty_available, 'bebas_dijual': p.with_context(sale_ready_only=True).free_qty, 'akan_datang': p.incoming_qty, 'akan_keluar': p.outgoing_qty} if p.is_storable
            else {'stok': 'tidak dilacak untuk produk ini'})} for p in products],
        'keterangan': '“bebas_dijual” hanya dari lokasi siap jual dan sudah dikurangi pesanan yang memesan stok.'})


# ------------------------------------------------------------------ layanan & pekerjaan hari ini
def tool_open_tickets(env, args, ctx):
    if 'clickerp.helpdesk.ticket' not in env:
        raise ToolError('Aplikasi Helpdesk belum terpasang.')
    _need(env, 'clickerp.helpdesk.ticket', 'Anda tidak punya izin membaca tiket.')
    Ticket = env['clickerp.helpdesk.ticket']
    domain = [('closed', '=', False)] + ([('user_id', '=', env.uid)] if args.get('hanya_milik_saya') else [])
    tickets = Ticket.search(domain, order='sla_deadline, id', limit=20)
    return _dump({'jumlah_terbuka': Ticket.search_count(domain), 'ditampilkan': len(tickets),
                  'tiket': [{'nomor': t.code or str(t.id), 'subjek': t.name, 'pelanggan': t.partner_id.display_name or '', 'tahap': t.stage_id.name,
                             'penanggung_jawab': t.user_id.name or 'belum ada',
                             'tenggat': str(fields.Datetime.context_timestamp(t, t.sla_deadline))[:16] if t.sla_deadline else '',
                             'lewat_tenggat': t.sla_failed} for t in tickets]})


def tool_today(env, args, ctx):
    if 'clickerp.insight' not in env:
        raise ToolError('Modul Insight belum terpasang.')
    items = env['clickerp.insight'].get_feed(wait=True)['items']
    areas = _areas(ctx)
    if areas is not None:
        everything = ctx['conversation'].sudo().connection_id.free_search
        cost = can_see_cost(env)
        items = [i for i in items if i['code'] in OPEN_INSIGHTS and (cost or i['code'] not in COST_INSIGHTS)
                 and (everything or _area_of(i['res_model'] or '') in areas)]
    level = {'critical': 'kritis', 'warning': 'perlu perhatian', 'info': 'info'}
    return _dump({'pekerjaan': [{'judul': i['title'], 'penjelasan': i['body'], 'tingkat': level[i['severity']], 'jumlah': i['count']} for i in items[:20]],
                  'keterangan': 'Daftar dari Insight ClickERP, yang paling mendesak lebih dulu.' + ('' if items else ' Tidak ada yang mendesak dalam cakupan ini.')})


# Rekomendasi yang isinya sudah diperiksa aman untuk aplikasi luar; aturan baru tertutup sampai ditulis di sini.
COST_INSIGHTS = {'slow_stock', 'purchase_approval', 'bills_due_soon', 'anomalies_open'}
OPEN_INSIGHTS = COST_INSIGHTS | {
    'invoices_overdue', 'stale_quotations', 'stale_leads', 'cashflow_risk', 'stockout_risk', 'payment_risk', 'subs_exception', 'subs_churn_risk',
    'helpdesk_sla_failed', 'helpdesk_unassigned', 'fsm_overdue', 'dedupe_pending', 'bank_unreconciled_old', 'tax_vat_period_overdue', 'tax_withholding_draft_old',
    'pi_content_stale', 'pi_publication_broken', 'pi_product_link_broken', 'pi_presence_missing', 'pi_unpublish_pending', 'pi_inquiry_unprocessed',
    'pi_unmatched_demand', 'pi_repeated_unmet_demand', 'pi_validity_expiring', 'pi_products_blocked', 'pi_dossier_incomplete', 'pi_spec_impact_open'}

MODEL_AREAS = [
    ('sales', ('sale.', 'crm.', 'res.partner', 'clickerp.quotation', 'clickerp.subscription')),
    ('stock', ('stock.', 'purchase.', 'mrp.')),
    ('finance', ('account.', 'clickerp.budget', 'clickerp.closing')),
    ('product', ('product.', 'pi.')),
    ('service', ('clickerp.helpdesk', 'clickerp.field.service')),
]


def _area_of(model):
    """Bidang sebuah model; None bila tidak dikenal (tidak ditampilkan ke aplikasi luar)."""
    return next((area for area, prefixes in MODEL_AREAS if model.startswith(prefixes)), None)


# ------------------------------------------------------------------ usulan
def tool_propose_quotation(env, args, ctx):
    if 'sale.order' not in env or not env['sale.order'].has_access('create'):
        raise ToolError('Anda tidak punya izin membuat penawaran.')
    partner = _pick(env, 'res.partner', args.get('pelanggan'), 'Pelanggan')
    lines = args.get('baris')
    if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_LINES or not all(isinstance(l, dict) for l in lines):
        raise ToolError(f'baris harus berisi 1–{MAX_LINES} produk, mis. [{{"produk": "Kursi", "jumlah": 2}}].')
    clean = []
    for line in lines:
        product = _pick(env, 'product.product', line.get('produk'), 'Produk', [('sale_ok', '=', True)])
        clean.append({'product_id': product.id, 'qty': _number(line.get('jumlah'), 'jumlah')})
    values = {'partner_id': partner.id, 'lines': clean}
    pending = env['clickerp.ai.action'].sudo().search([('conversation_id', '=', ctx['conversation'].id), ('state', '=', 'pending')])
    same = pending.filtered(lambda a: a.kind == 'quotation' and a.values == values)[:1]
    if same:
        return same._proposal_message()
    return _propose(env, ctx, 'quotation', 'sale.order', f"Buat draf penawaran untuk {partner.display_name} ({len(clean)} produk)"
                    + (f": {args['alasan']}" if args.get('alasan') else ''), values=values)


def tool_proposal_status(env, args, ctx):
    Action = env['clickerp.ai.action']
    domain = [('conversation_id', '=', ctx['conversation'].id)]
    if args.get('nomor'):
        domain.append(('id', '=', int(args['nomor'])))
    actions = Action.search(domain, limit=10)
    if args.get('nomor') and not actions:
        raise ToolError('Usulan itu tidak ditemukan pada koneksi ini.')
    states = dict(Action._fields['state'].selection)
    return _dump({'usulan': [{'nomor': a.id, 'ringkasan': a.summary, 'status': states[a.state], 'hasil': a.result or ''} for a in actions]})


_O, _S, _N = 'object', {'type': 'string'}, {'type': 'integer'}
_ID_OR_NAME = {'type': ['string', 'integer'], 'description': 'Nama atau ID'}
register_tool('ringkasan_pelanggan', tool_customer_summary,
              'Ringkasan satu pelanggan: penjualan 12 bulan, pesanan dan penawaran terbaru, peluang, piutang, dan tiket. Pakai saat ditanya tentang seorang pelanggan.',
              {'type': _O, 'properties': {'pelanggan': _ID_OR_NAME}, 'required': ['pelanggan']})
register_tool('ringkasan_penjualan', tool_sales_summary,
              'Total penjualan sebuah periode dibanding periode sebelumnya, dengan pelanggan dan salesperson teratas. Tanpa tanggal: bulan berjalan.',
              {'type': _O, 'properties': {'dari': {'type': 'string', 'description': 'YYYY-MM-DD'}, 'sampai': {'type': 'string', 'description': 'YYYY-MM-DD'}}})
register_tool('piutang_jatuh_tempo', tool_overdue,
              'Faktur pelanggan yang lewat jatuh tempo dan ringkasan umur piutang. Pakai untuk pertanyaan penagihan.',
              {'type': _O, 'properties': {'maksimal': {'type': 'integer', 'description': 'Jumlah faktur, paling banyak 30'}}})
register_tool('cek_stok', tool_stock_check, 'Stok sebuah produk: di tangan, bebas dijual, akan datang, dan akan keluar. Cari dengan nama, kode, atau barcode.',
              {'type': _O, 'properties': {'produk': _S}, 'required': ['produk']})
register_tool('tiket_terbuka', tool_open_tickets, 'Tiket pelanggan yang belum selesai, yang tenggatnya paling dekat lebih dulu.',
              {'type': _O, 'properties': {'hanya_milik_saya': {'type': 'boolean'}}})
register_tool('pekerjaan_hari_ini', tool_today, 'Hal yang perlu dikerjakan pengguna sekarang, menurut Insight ClickERP. Pakai untuk “apa yang harus saya kerjakan?”.',
              {'type': _O, 'properties': {}})
register_tool('usulkan_penawaran', tool_propose_quotation,
              'USULKAN draf penawaran baru. Tidak langsung dibuat: pengguna menyetujuinya di ClickERP. Harga dihitung ClickERP; jangan menyebut harga sendiri.',
              {'type': _O, 'properties': {'pelanggan': _ID_OR_NAME, 'baris': {'type': 'array', 'items': {
                  'type': _O, 'properties': {'produk': _ID_OR_NAME, 'jumlah': {'type': 'number'}}, 'required': ['produk', 'jumlah']}}, 'alasan': _S},
               'required': ['pelanggan', 'baris']}, proposes=True)
register_tool('status_usulan', tool_proposal_status, 'Status usulan yang pernah diajukan lewat percakapan ini: menunggu, terlaksana, atau ditolak.',
              {'type': _O, 'properties': {'nomor': _N}})
