"""Dokumen, data, hubungan, dan tombol yang dikenal ClickERP Insights. Semuanya dibaca dari model yang sudah ada; tidak ada salinan data bisnis."""
from statistics import median

from odoo import fields

from odoo.addons.clickerp_insights.lib.registry import add_fact, add_subject, add_workflow

COST_GROUP = ('clickerp_pi_core.group_pi_cost',)
SIMILAR = 20        # pekerjaan serupa minimum sebelum menyebut peluang terlambat


def today():
    return fields.Date.today()


def days_since(moment):
    if not moment:
        return None
    return (today() - fields.Date.to_date(moment)).days


def each(fn):
    """fn(satu dokumen) → fakta untuk banyak dokumen."""
    return lambda records: {rec.id: fn(rec) for rec in records}


def approvers(request):
    return request.approver_ids.filtered(lambda a: a.status == 'pending').user_id


def link(env, model, domain, **kw):
    return env[model].sudo().search(domain, **kw)


# ---------------------------------------------------------------------- hubungan yang dipakai ulang
def discoveries(record):
    """Pencarian produk yang berasal dari inquiry ini atau barisnya."""
    lines = record.line_ids.ids
    origins = link(record.env, 'pi.discovery.origin', ['|', '&', ('res_model', '=', 'pi.inquiry'), ('res_id', '=', record.id), '&', ('res_model', '=', 'pi.inquiry.line'), ('res_id', 'in', lines)])
    return origins.discovery_id


def discovery_inquiries(record):
    out = record.env['pi.inquiry'].sudo()
    for origin in record.sudo().origin_ids:
        source = record.env[origin.res_model].sudo().browse(origin.res_id).exists() if origin.res_model in ('pi.inquiry', 'pi.inquiry.line') else None
        if source:
            out |= source if source._name == 'pi.inquiry' else source.inquiry_id
    return out


def order_inquiries(record):
    return link(record.env, 'pi.inquiry.line', [('sale_line_id', 'in', record.order_line.ids)]).inquiry_id


def open_overrides(record):
    return link(record.env, 'pi.price.override', [('inquiry_id', '=', record.id), ('state', '=', 'pending')])


def linked_requests(record):
    return link(record.env, 'clickerp.approval.request', [('res_model', '=', record._name), ('res_id', '=', record.id), ('state', '=', 'pending')])


def demand(record):
    """Inquiry terbuka yang membutuhkan produk ini."""
    return link(record.env, 'pi.inquiry.line', [('product_tmpl_id', '=', record.id), ('inquiry_id.state', 'in', ('new', 'analyzing', 'matched', 'sourcing'))]).inquiry_id


def overdue_invoices(partner):
    company = partner.env.company
    return link(partner.env, 'account.move', [('commercial_partner_id', '=', partner.commercial_partner_id.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('company_id', '=', company.id),
                                              ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', today())]) if partner else partner.env['account.move']


def of_company(record):
    return record.partner_id.with_company(record.company_id).with_context(allowed_company_ids=record.company_id.ids) if record.company_id else record.partner_id


def confirmed_orders(partner):
    return link(partner.env, 'sale.order', [('partner_id', 'child_of', partner.commercial_partner_id.id), ('state', '=', 'sale')], order='date_order desc', limit=24)


def open_anomalies(record):
    return link(record.env, 'clickerp.anomaly', [('res_model', '=', record._name), ('res_id', '=', record.id), ('state', '=', 'open')])


def waiting_reply(record):
    """Balasan WhatsApp terbaru yang belum disusul pesan lagi dari kita."""
    logs = link(record.env, 'clickerp.wa.dispatch.log', [('res_model', '=', record._name), ('res_id', '=', record.id), ('sent_at', '!=', False)], order='sent_at desc', limit=20)
    replied = logs.filtered('replied_at').sorted('replied_at', reverse=True)[:1]
    return replied if replied and not logs.filtered(lambda l: l.sent_at > replied.replied_at) else logs.browse()


def contacts(record, model=None, ids=None, since=None):
    """Waktu tiap kontak nyata dengan pelanggan pada satu dokumen: WhatsApp dan email yang benar-benar keluar, serta balasannya. Yang gagal atau uji coba tidak dihitung."""
    model, ids = model or record._name, ids or record.ids
    logs = link(record.env, 'clickerp.wa.dispatch.log', [('res_model', '=', model), ('res_id', 'in', ids), ('state', 'in', ('sent', 'delivered', 'read')), ('sent_at', '!=', False)], order='sent_at desc', limit=20)
    base = [('model', '=', model), ('res_id', 'in', ids)]
    sent = link(record.env, 'mail.message', [*base, ('notification_ids', 'any', [('notification_type', '=', 'email'), ('notification_status', '=', 'sent'), ('res_partner_id.partner_share', '=', True)])], order='date desc', limit=1)
    received = link(record.env, 'mail.message', [*base, ('message_type', '=', 'email')], order='date desc', limit=1)
    out = [*logs.mapped('sent_at'), *logs.filtered('replied_at').mapped('replied_at'), *(sent | received).mapped('date')]
    return [moment for moment in out if not since or fields.Date.to_date(moment) >= since]


def silent_days(order):
    """Hari tanpa kabar sejak penawaran dikirim atau kontak terakhir. Kosong bila belum terkirim, atau bila pelanggannya justru menunggu jawaban kita.

    Penawaran yang terkirim sebelum ada riwayat revisi tidak punya tanggal kirim, jadi memakai kontak terakhir, lalu tanggal penawarannya."""
    sent = order.sudo().version_ids.filtered('sent_at').mapped('sent_at')
    if order.state != 'sent' or waiting_reply(order):
        return None
    dates = [*sent, *contacts(order)] or [order.date_order]
    return days_since(max(dates)) if dates[0] else None


def days_left(order):
    return (order.validity_date - today()).days if order.validity_date else None


def reminder_days(move):
    """Hari sejak pelanggan terakhir diingatkan sesudah jatuh tempo, dari fakturnya, dari kartu kontaknya, atau oleh pengingat otomatis."""
    due = move.invoice_date_due
    if not due:
        return None
    partner = move.partner_id | move.commercial_partner_id
    automatic = [moment for moment in partner.sudo().with_company(move.company_id).mapped(lambda p: p._followup_reminder()) if moment and fields.Date.to_date(moment) >= due]
    dates = [*contacts(move, since=due), *contacts(move, 'res.partner', partner.ids, since=due), *automatic]
    return days_since(max(dates)) if dates else None


# ---------------------------------------------------------------------- inquiry
add_subject('pi.inquiry', label='Inquiry', domain='sales', base=[('state', 'in', ('new', 'analyzing', 'matched', 'sourcing', 'quoted'))], amount='budget', people={
    'owner': lambda r: r.owner_id, 'requester': lambda r: r.requester_id, 'counterpart': lambda r: discoveries(r).filtered(lambda d: d.state in ('new', 'searching', 'candidates_found', 'verifying')).owner_id})
add_fact('pi.inquiry', 'origin', 'Asal', 'selection', path='origin')
add_fact('pi.inquiry', 'priority', 'Prioritas pelanggan', 'selection', path='priority')
add_fact('pi.inquiry', 'budget', 'Anggaran pelanggan', 'money', path='budget')
add_fact('pi.inquiry', 'customer', 'Pelanggan', 'text', path='partner_id.name')
add_fact('pi.inquiry', 'deadline', 'Tenggat', 'date', path='deadline')
add_fact('pi.inquiry', 'age', 'Umur inquiry (hari)', 'days', compute=each(lambda r: days_since(r.create_date)))
add_fact('pi.inquiry', 'lines', 'Jumlah kebutuhan', 'number', compute=each(lambda r: len(r.line_ids)), reads=(lambda r: r.line_ids,))
add_fact('pi.inquiry', 'ready', 'Kebutuhan siap ditawarkan', 'number', compute=each(lambda r: len(r.line_ids.filtered(lambda l: l.match_status == 'ready' and not l.sale_line_id))), reads=(lambda r: r.line_ids,),
         help='Produknya sudah lolos kelayakan dan belum masuk penawaran.')
add_fact('pi.inquiry', 'unmatched', 'Kebutuhan tanpa produk', 'number', compute=each(lambda r: len(r.line_ids.filtered(lambda l: l.match_status == 'unmatched'))), reads=(lambda r: r.line_ids,))
add_fact('pi.inquiry', 'expired_lines', 'Kebutuhan dengan data komersial kedaluwarsa', 'number', compute=each(lambda r: len(r.line_ids.filtered(lambda l: l.match_status == 'expired'))), reads=(lambda r: r.line_ids,))

# ---------------------------------------------------------------------- sourcing
add_subject('pi.discovery.request', label='Pencarian Produk', domain='sourcing', base=[('state', 'in', ('new', 'searching', 'candidates_found', 'verifying'))], people={
    'owner': lambda r: r.owner_id, 'requester': lambda r: discovery_inquiries(r).owner_id})
add_fact('pi.discovery.request', 'due', 'Tenggat', 'date', path='due_date')
add_fact('pi.discovery.request', 'priority', 'Prioritas', 'selection', path='priority')
add_fact('pi.discovery.request', 'has_owner', 'Sudah ada penanggung jawab', 'boolean', compute=each(lambda r: bool(r.owner_id)))
add_fact('pi.discovery.request', 'candidates', 'Jumlah kandidat', 'number', compute=each(lambda r: len(r.option_ids)), reads=(lambda r: r.option_ids,))
add_fact('pi.discovery.request', 'waiting_inquiries', 'Inquiry yang menunggu', 'number', compute=each(lambda r: len(discovery_inquiries(r).filtered(lambda i: i.state == 'sourcing'))), reads=(discovery_inquiries,))

# ---------------------------------------------------------------------- pemasok
add_subject('pi.supplier.profile', label='Pemasok', domain='sourcing', base=[('state', 'in', ('draft', 'under_review', 'suspended'))], people={
    'owner': lambda r: r.submitter_id if 'submitter_id' in r._fields and r.submitter_id else r.create_uid, 'approver': lambda r: approvers(linked_requests(r))})
add_fact('pi.supplier.profile', 'verification', 'Hasil verifikasi terakhir', 'selection', path='latest_verification_result')
add_fact('pi.supplier.profile', 'risk', 'Tingkat risiko', 'selection', path='risk_level')
add_fact('pi.supplier.profile', 'quotations', 'Kutipan yang masih berlaku', 'number', reads=(lambda r: valid_quotations(r),), compute=each(lambda r: len(valid_quotations(r))))


def valid_quotations(record):
    return link(record.env, 'pi.supplier.quotation', [('partner_id', '=', record.partner_id.id), ('company_id', '=', record.company_id.id), ('state', 'in', ('received', 'verified', 'valid', 'expiring'))])


# ---------------------------------------------------------------------- produk
add_subject('product.template', label='Produk', domain='product', base=[('pi_state', 'in', ('candidate', 'under_review', 'approved', 'active'))], people={
    'owner': lambda r: r.responsible_id, 'counterpart': lambda r: demand(r).owner_id})
add_fact('product.template', 'eligibility', 'Kelayakan penawaran', 'selection', path='pi_eligibility_status')
add_fact('product.template', 'demand', 'Inquiry terbuka yang membutuhkan', 'number', compute=each(lambda r: len(demand(r))), reads=(demand,))
add_fact('product.template', 'verified', 'Lulus verifikasi teknis', 'boolean', models=('pi.verification',), compute=lambda records: technical(records))


def technical(records):
    rows = link(records.env, 'pi.verification', [('product_tmpl_id', 'in', records.ids), ('kind', '=', 'technical'), ('result', 'in', ('passed', 'passed_with_conditions'))])
    passed = rows.filtered(lambda v: not v.valid_until_date or v.valid_until_date >= today()).product_tmpl_id
    return {rec.id: rec in passed for rec in records}


# ---------------------------------------------------------------------- penawaran komersial
add_subject('pi.offer.version', label='Harga dan Penawaran Produk', domain='pricing', base=[('state', 'in', ('draft', 'in_review', 'approved', 'active'))], amount='price', people={
    'owner': lambda r: r.submitter_id or r.create_uid, 'approver': lambda r: approvers(r.approval_request_id)})
add_fact('pi.offer.version', 'price', 'Harga jual', 'money', path='selling_price')
add_fact('pi.offer.version', 'valid_until', 'Berlaku sampai', 'date', path='valid_until_date')
add_fact('pi.offer.version', 'margin', 'Margin', 'percent', path='margin_pct', cost=True, groups=COST_GROUP)
add_fact('pi.offer.version', 'demand', 'Inquiry terbuka yang membutuhkan', 'number', compute=each(lambda r: len(demand(r.product_tmpl_id))), reads=(lambda r: demand(r.product_tmpl_id),))
add_fact('pi.offer.version', 'renewal', 'Sudah ada versi pengganti', 'boolean', reads=(lambda r: r.offer_id,),
         compute=each(lambda r: bool(link(r.env, 'pi.offer.version', [('offer_id', '=', r.offer_id.id), ('version_no', '>', r.version_no), ('state', 'in', ('draft', 'in_review', 'approved', 'active'))], limit=1))))

# ---------------------------------------------------------------------- pengecualian harga dan persetujuan
add_subject('pi.price.override', label='Pengecualian Harga', domain='pricing', base=[('state', '=', 'pending')], amount='requested', people={
    'owner': lambda r: r.submitter_id, 'approver': lambda r: approvers(r.approval_request_id) if 'approval_request_id' in r._fields else approvers(linked_requests(r))})
add_fact('pi.price.override', 'requested', 'Harga diminta', 'money', path='requested_price')
add_fact('pi.price.override', 'floor', 'Batas bawah harga', 'money', path='floor_price')
add_fact('pi.price.override', 'gap', 'Di bawah batas', 'percent', path='gap_pct')
add_fact('pi.price.override', 'margin', 'Proyeksi margin', 'percent', path='projected_margin_pct', cost=True, groups=COST_GROUP, kind='prediction')
add_fact('pi.price.override', 'reason', 'Alasan pemohon', 'selection', path='reason_code')
add_fact('pi.price.override', 'customer_orders', 'Pesanan pelanggan sebelumnya', 'number', compute=each(lambda r: len(confirmed_orders(r.partner_id)) if r.partner_id else None),
         reads=(lambda r: confirmed_orders(r.partner_id) if r.partner_id else r.env['sale.order'],), detail=lambda r: 'paling banyak 24 pesanan terakhir')

add_subject('clickerp.approval.request', label='Persetujuan', domain='pricing', base=[('state', '=', 'pending')], amount='amount', people={
    'owner': lambda r: r.request_owner_id, 'requester': lambda r: r.request_owner_id, 'approver': approvers})
add_fact('clickerp.approval.request', 'amount', 'Nominal', 'money', path='amount')
add_fact('clickerp.approval.request', 'category', 'Jenis persetujuan', 'text', path='category_id.name')
add_fact('clickerp.approval.request', 'waiting_for', 'Menunggu keputusan', 'text', compute=each(lambda r: ', '.join(approvers(r).mapped('name'))))
add_fact('clickerp.approval.request', 'approver_away', 'Penyetuju sedang cuti', 'boolean', compute=each(lambda r: bool(approvers(r)) and all(r.env['clickerp.insight.engine']._away(u) for u in approvers(r))),
         help='Hanya menyebut sedang cuti atau tidak, tanpa jenis cutinya.')

# ---------------------------------------------------------------------- pembelian
add_subject('purchase.order', label='Pesanan Pembelian', domain='purchase', amount='total', base=['|', ('state', 'in', ('draft', 'sent', 'to approve')), '&', ('state', '=', 'purchase'), ('receipt_status', 'in', ('pending', 'partial'))],
            people={'owner': lambda r: r.user_id, 'approver': lambda r: approvers(linked_requests(r))})
add_fact('purchase.order', 'total', 'Nilai pesanan', 'money', path='amount_total')
add_fact('purchase.order', 'supplier', 'Pemasok', 'text', path='partner_id.name')
add_fact('purchase.order', 'planned', 'Rencana datang', 'date', path='date_planned')
add_fact('purchase.order', 'receipt', 'Penerimaan barang', 'selection', path='receipt_status')
add_fact('purchase.order', 'anomaly', 'Temuan harga janggal', 'number', compute=each(lambda r: len(open_anomalies(r))), reads=(open_anomalies,), source=lambda r: open_anomalies(r)[:1],
         detail=lambda r: (open_anomalies(r)[:1].explanation or '')[:200])
add_fact('purchase.order', 'supplier_status', 'Status persetujuan pemasok', 'selection', selection=[('draft', 'Draf'), ('under_review', 'Ditinjau'), ('approved', 'Disetujui'), ('suspended', 'Ditangguhkan'), ('rejected', 'Ditolak')],
         compute=each(lambda r: supplier_profile(r).state), reads=(lambda r: supplier_profile(r),), source=lambda r: supplier_profile(r))


def supplier_profile(record):
    return link(record.env, 'pi.supplier.profile', [('partner_id', '=', record.partner_id.commercial_partner_id.id), ('company_id', '=', record.company_id.id)], limit=1)


# ---------------------------------------------------------------------- penjualan
def missing_options(record):
    """Produk pelengkap dari Product Master yang belum ada di penawaran."""
    products = record.order_line.product_template_id
    return products.optional_product_ids.filtered('sale_ok') - products


add_subject('sale.order', label='Penawaran Penjualan', domain='sales', amount='total', base=[('state', 'in', ('draft', 'sent'))], people={'owner': lambda r: r.user_id})
add_fact('sale.order', 'total', 'Nilai penawaran', 'money', path='amount_total')
add_fact('sale.order', 'customer', 'Pelanggan', 'text', path='partner_id.name')
add_fact('sale.order', 'expires', 'Berlaku sampai', 'date', path='validity_date')
add_fact('sale.order', 'days_left', 'Sisa masa berlaku (hari)', 'number', compute=each(days_left), help='Kosong bila penawarannya tanpa batas waktu.')
add_fact('sale.order', 'silent_days', 'Hari tanpa kabar pelanggan', 'days', compute=each(silent_days),
         help='Dihitung dari pengiriman penawaran atau kontak WhatsApp dan email terakhir pada penawaran itu. Kontak lewat telepon tidak terbaca.')
add_fact('sale.order', 'overdue_amount', 'Tunggakan pelanggan', 'money', compute=each(lambda r: sum(overdue_invoices(of_company(r)).mapped('amount_residual_signed'))),
         reads=(lambda r: overdue_invoices(of_company(r)),), source=lambda r: overdue_invoices(of_company(r))[:1])
add_fact('sale.order', 'options', 'Produk pelengkap yang belum ditawarkan', 'number', compute=each(lambda r: len(missing_options(r))), reads=(missing_options,),
         detail=lambda r: ', '.join(missing_options(r)[:5].mapped('name')))
add_fact('sale.order', 'reply_days', 'Balasan WhatsApp menunggu (hari)', 'days', compute=each(lambda r: days_since(waiting_reply(r).replied_at)), reads=(waiting_reply,), source=lambda r: waiting_reply(r),
         detail=lambda r: waiting_reply(r).reply_summary or '')
add_fact('sale.order', 'anomaly', 'Temuan diskon janggal', 'number', compute=each(lambda r: len(open_anomalies(r))), reads=(open_anomalies,), source=lambda r: open_anomalies(r)[:1],
         detail=lambda r: (open_anomalies(r)[:1].explanation or '')[:200])

# ---------------------------------------------------------------------- pelanggan
def order_gaps(partner):
    dates = sorted({fields.Date.to_date(d) for d in confirmed_orders(partner).mapped('date_order')})
    return [(b - a).days for a, b in zip(dates, dates[1:])]


def usual_gap(partner):
    gaps = order_gaps(partner)
    return round(median(gaps)) if len(gaps) >= 3 else None


add_subject('res.partner', label='Pelanggan', domain='sales', base=[('customer_rank', '>', 0), ('parent_id', '=', False)], people={'owner': lambda r: r.user_id})
add_fact('res.partner', 'last_order', 'Hari sejak pesanan terakhir', 'days', compute=each(lambda r: days_since(confirmed_orders(r)[:1].date_order)), reads=(confirmed_orders,), source=lambda r: confirmed_orders(r)[:1])
add_fact('res.partner', 'usual_gap', 'Jarak pesanan biasanya (hari)', 'days', kind='inference', compute=each(usual_gap), reads=(confirmed_orders,),
         detail=lambda r: 'nilai tengah dari %s jarak pesanan' % len(order_gaps(r)), help='Kosong bila pesanannya kurang dari empat.')
add_fact('res.partner', 'open_quotes', 'Penawaran berjalan', 'number', compute=each(lambda r: len(open_quotes(r))), reads=(lambda r: open_quotes(r),))
add_fact('res.partner', 'overdue_amount', 'Tunggakan', 'money', compute=each(lambda r: sum(overdue_invoices(r).mapped('amount_residual_signed'))), reads=(overdue_invoices,))


def open_quotes(partner):
    return link(partner.env, 'sale.order', [('partner_id', 'child_of', partner.id), ('state', 'in', ('draft', 'sent'))])


# ---------------------------------------------------------------------- keuangan
def late_history(record):
    """Faktur lunas pelanggan ini setahun terakhir: (yang dibayar terlambat, semuanya)."""
    paid = link(record.env, 'account.move', [('commercial_partner_id', '=', record.commercial_partner_id.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', '=', 'paid'),
                                             ('company_id', '=', record.company_id.id), ('invoice_date', '>=', fields.Date.subtract(today(), years=1))], limit=100)
    late = 0
    for move in paid:
        dates = move._get_reconciled_payments().mapped('date')
        late += bool(dates and move.invoice_date_due and max(dates) > move.invoice_date_due)
    return late, paid


def late_share(record):
    late, paid = late_history(record)
    return 100 * late / len(paid) if len(paid) >= 5 else None


add_subject('account.move', label='Faktur Pelanggan', domain='finance', amount='residual', base=[('move_type', '=', 'out_invoice'), '|', ('state', '=', 'draft'), '&', ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))],
            people={'owner': lambda r: r.invoice_user_id, 'requester': lambda r: r.create_uid, 'approver': lambda r: approvers(linked_requests(r))})
add_fact('account.move', 'residual', 'Sisa tagihan', 'money', path='amount_residual_signed')
add_fact('account.move', 'customer', 'Pelanggan', 'text', path='partner_id.name')
add_fact('account.move', 'due', 'Jatuh tempo', 'date', path='invoice_date_due')
add_fact('account.move', 'reminder_days', 'Hari sejak pengingat terakhir', 'days', compute=each(reminder_days),
         help='WhatsApp atau email ke pelanggan sesudah jatuh tempo, termasuk pengingat otomatis. Kosong bila belum pernah diingatkan.')
add_fact('account.move', 'late_share', 'Kebiasaan bayar terlambat', 'percent', kind='prediction', compute=each(late_share), reads=(lambda r: late_history(r)[1],),
         detail=lambda r: '%s dari %s faktur setahun terakhir' % (late_history(r)[0], len(late_history(r)[1])), help='Kosong bila faktur lunasnya kurang dari lima.')
add_fact('account.move', 'reply_days', 'Balasan WhatsApp menunggu (hari)', 'days', compute=each(lambda r: days_since(waiting_reply(r).replied_at)), reads=(waiting_reply,), source=lambda r: waiting_reply(r),
         detail=lambda r: waiting_reply(r).reply_summary or '')

# ---------------------------------------------------------------------- markom dan penerbitan
add_subject('pi.creative.request', label='Permintaan Materi', domain='marketing', base=[('state', 'in', ('new', 'brief_ready', 'in_production', 'review', 'revision'))], people={
    'owner': lambda r: r.assignee_id, 'requester': lambda r: r.requester_id, 'approver': lambda r: approvers(r.approval_request_id)})
add_fact('pi.creative.request', 'due', 'Tenggat', 'date', path='due_date')
add_fact('pi.creative.request', 'revisions', 'Putaran revisi', 'number', path='revision_count')
add_fact('pi.creative.request', 'blocked', 'Ada penghalang', 'boolean', compute=each(lambda r: bool(r.blocker)), detail=lambda r: (r.blocker or '')[:200])
add_subject('pi.content', label='Konten', domain='marketing', base=[('state', 'in', ('planned', 'drafting', 'review', 'approved', 'scheduled', 'update_needed'))], people={
    'owner': lambda r: r.owner_id, 'approver': lambda r: approvers(r.version_ids.approval_request_id)})
add_fact('pi.content', 'due', 'Tenggat tulisan', 'date', path='due_date')
add_fact('pi.content', 'planned', 'Rencana terbit', 'date', path='planned_date')
add_subject('pi.publication', label='Publikasi', domain='marketing', base=[('state', 'in', ('scheduled', 'published', 'stale', 'broken', 'unpublish_requested'))], people={
    'owner': lambda r: r.website_id.owner_id, 'requester': lambda r: r.content_id.owner_id})
add_fact('pi.publication', 'planned', 'Rencana terbit', 'date', path='planned_date')

# ---------------------------------------------------------------------- SDM. Jenis cuti dan alasannya sengaja tidak didaftarkan.
add_subject('hr.leave', label='Pengajuan Cuti', domain='people', name=lambda r: 'Cuti ' + (r.sudo().employee_id.name or ''), base=[('state', 'in', ('confirm', 'validate1'))], people={
    'owner': lambda r: r.employee_id.user_id, 'approver': lambda r: r._get_responsible_for_approval()})
add_fact('hr.leave', 'starts', 'Mulai cuti', 'date', path='request_date_from')
add_fact('hr.leave', 'length', 'Lama cuti (hari)', 'days', path='number_of_days')
add_subject('hr.expense', label='Pengeluaran Karyawan', domain='people', base=[('state', 'in', ('draft', 'submitted', 'approved'))], amount='total', people={
    'owner': lambda r: r.employee_id.user_id, 'approver': lambda r: r.manager_id})
add_fact('hr.expense', 'total', 'Nilai', 'money', path='total_amount')

# ---------------------------------------------------------------------- pekerjaan terukur (SLA)
def similar_jobs(records):
    """{proses: [(jam berjalan, terlambat)]} dari pekerjaan selesai setahun terakhir."""
    out = {}
    for process in records.process_id:
        done = link(records.env, 'clickerp.sla.instance', [('process_id', '=', process.id), ('is_open', '=', False), ('eligible', '=', True), ('done_at', '>=', fields.Datetime.subtract(fields.Datetime.now(), years=1))], limit=2000, order='done_at desc')
        out[process] = [(d.active_seconds, d.breached) for d in done]
    return out


def late_chance(records):
    """Dari pekerjaan sejenis yang dulu berjalan selama ini juga, berapa persen yang akhirnya terlambat."""
    history, out = similar_jobs(records), {}
    for rec in records:
        peers = [late for seconds, late in history[rec.process_id] if seconds >= rec.active_seconds]
        out[rec.id] = 100 * sum(peers) / len(peers) if len(peers) >= SIMILAR and not rec.breached else None
    return out


def late_detail(record):
    peers = [late for seconds, late in similar_jobs(record)[record.process_id] if seconds >= record.active_seconds]
    return '%s dari %s pekerjaan serupa yang sudah berjalan selama ini' % (sum(peers), len(peers))


add_subject('clickerp.sla.instance', label='Pekerjaan', domain='system', base=[('is_open', '=', True), ('eligible', '=', True)], people={'owner': lambda r: r.owner_id})
add_fact('clickerp.sla.instance', 'document', 'Dokumen', 'text', path='res_name')
add_fact('clickerp.sla.instance', 'due', 'Batas waktu', 'date', path='due_at')
add_fact('clickerp.sla.instance', 'used', 'Waktu terpakai', 'percent', path='progress_percent')
add_fact('clickerp.sla.instance', 'breached', 'Sudah melewati target', 'boolean', path='breached')
add_fact('clickerp.sla.instance', 'phase', 'Keadaan', 'selection', path='phase')
add_fact('clickerp.sla.instance', 'late_chance', 'Peluang terlambat', 'percent', kind='prediction', compute=late_chance, detail=late_detail, help='Dihitung dari pekerjaan serupa yang sudah selesai. Kosong bila contohnya kurang dari 20.')

# ---------------------------------------------------------------------- tombol yang boleh dipicu dari rekomendasi
add_workflow('pi.inquiry', 'action_analyze', 'Cocokkan Produk', ready=lambda r: False if r.line_ids else 'Kebutuhan produknya belum diisi.')
add_workflow('pi.inquiry', 'action_quick_quote', 'Buat Penawaran', opens=True, ready=lambda r: False if r.line_ids.filtered(lambda l: l.match_status == 'ready' and not l.sale_line_id) else 'Belum ada kebutuhan yang siap ditawarkan.')
add_workflow('pi.discovery.request', 'action_start_search', 'Mulai Pencarian', ready=lambda r: False if r.state == 'new' else 'Pencariannya sudah dimulai.')
add_workflow('pi.supplier.profile', 'action_start_review', 'Mulai Tinjauan', ready=lambda r: False if r.state in ('draft', 'suspended', 'rejected') else 'Tinjauannya sudah berjalan.')
add_workflow('pi.supplier.profile', 'action_submit_approval', 'Ajukan Persetujuan Pemasok', ready=lambda r: False if r.state == 'under_review' and r.latest_verification_result in ('passed', 'passed_with_conditions') else 'Verifikasi pemasoknya belum lulus.')
add_workflow('sale.order', 'action_quote_revise', 'Buat Revisi', opens=True, ready=lambda r: False if r.state == 'sent' else 'Hanya penawaran terkirim yang bisa direvisi.',
             ask=lambda r: f'{r.name} masih berlaku. Selama revisinya disusun, pelanggan tidak bisa menyetujui versi yang sudah dikirim. Lanjutkan?' if days_left(r) is None or days_left(r) >= 0 else False)
add_workflow('product.template', 'action_pi_submit_review', 'Ajukan Tinjauan Produk', ready=lambda r: False if r.pi_state == 'candidate' else 'Produknya sudah ditinjau.')
add_workflow('pi.offer.version', 'action_request_revalidation', 'Minta Revalidasi Harga')
add_workflow('purchase.order', 'button_confirm', 'Konfirmasi Pesanan', sensitive=True, ready=lambda r: False if r.state in ('draft', 'sent') else 'Pesanannya sudah diproses.')
