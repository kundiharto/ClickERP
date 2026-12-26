"""Aktivitas perusahaan terbaru, lintas modul dan kronologis.

Sumber utama adalah peristiwa yang sudah dicatat Odoo sendiri di chatter (mail.message dengan subtipe peristiwa), sehingga
waktunya adalah waktu kejadian sebenarnya. Dokumen yang tidak mencatat peristiwa pembuatan memakai tanggal dibuat.
Pencarian mail.message dan dokumen memakai hak pengguna: peristiwa atas dokumen yang tidak boleh dibaca tidak ikut."""
from odoo import fields
from odoo.tools.misc import format_amount

from .registry import can_read, widget
from .widgets_kpi import companies

# subtipe: (judul, ikon, warna)
EVENTS = {
    'sale.mt_order_sent': ('Penawaran dikirim', 'mail', 'blue'),
    'sale.mt_order_confirmed': ('Pesanan penjualan dikonfirmasi', 'shopping-bag', 'violet'),
    'purchase.mt_rfq_confirmed': ('Pembelian menunggu persetujuan', 'hourglass', 'amber'),
    'purchase.mt_rfq_approved': ('Pesanan pembelian dikonfirmasi', 'shopping-cart', 'violet'),
    'purchase.mt_rfq_sent': ('Permintaan harga dikirim', 'mail', 'blue'),
    'account.mt_invoice_validated': ('Faktur diterbitkan', 'receipt', 'coral'),
    'account.mt_invoice_paid': ('Faktur dibayar', 'banknote', 'mint'),
    'stock.mt_picking_state': ('Transfer gudang diperbarui', 'boxes', 'blue'),
    'crm.mt_lead_create': ('Peluang baru', 'target', 'blue'),
    'crm.mt_lead_won': ('Peluang dimenangkan', 'trophy', 'mint'),
    'crm.mt_lead_lost': ('Peluang hilang', 'circle-x', 'rose'),
    'project.mt_task_new': ('Tugas proyek dibuat', 'folder-kanban', 'violet'),
    'project.mt_task_done': ('Tugas proyek selesai', 'circle-check', 'mint'),
    'mrp.mt_mo_state': ('Status produksi diperbarui', 'factory', 'amber'),
    'hr_expense.mt_expense_approved': ('Pengeluaran disetujui', 'credit-card', 'mint'),
    'hr_expense.mt_expense_paid': ('Pengeluaran dibayar', 'banknote', 'mint'),
}
MAX_LIMIT = 40


def _creations(env):
    """(model, domain, field waktu, judul, ikon, warna, fungsi keterangan) untuk dokumen tanpa subtipe pembuatan."""
    out = []
    if can_read(env, 'sale.order') and 'customer_rank' in env['res.partner']._fields:
        out.append(('res.partner', [('customer_rank', '>', 0), ('parent_id', '=', False), ('company_id', 'in', [*env.companies.ids, False])],
                    'create_date', 'Pelanggan baru terdaftar', 'user-plus', 'mint'))
    for model, domain, stamp, title, icon, color in (
        ('sale.order', companies(env), 'create_date', 'Penawaran dibuat', 'file-text', 'violet'),
        ('purchase.order', companies(env), 'create_date', 'Permintaan harga dibuat', 'clipboard-list', 'amber'),
        ('stock.picking', [('state', '=', 'done'), *companies(env)], 'date_done', 'Transfer gudang selesai', 'package-check', 'mint'),
        ('account.payment', [('state', 'in', ('paid', 'reconciled')), *companies(env)], 'create_date', 'Pembayaran dicatat', 'banknote', 'mint'),
        ('clickerp.approval.request', [('state', '!=', 'new'), *companies(env)], 'create_date', 'Permintaan persetujuan diajukan', 'stamp', 'violet'),
        ('clickerp.helpdesk.ticket', companies(env), 'create_date', 'Tiket layanan masuk', 'life-buoy', 'coral'),
        ('hr.leave', companies(env), 'create_date', 'Cuti diajukan', 'calendar-days', 'blue'),
        ('pi.inquiry', companies(env), 'create_date', 'Permintaan produk masuk', 'inbox', 'blue'),
    ):
        if can_read(env, model) and 'company_id' in env[model]._fields:
            out.append((model, domain, stamp, title, icon, color))
    return out


def _amount(env, rec):
    """Nilai dokumen dalam mata uangnya sendiri, bila ada dan boleh dibaca. Gudang membuka order pembelian tanpa harganya."""
    for fname in ('amount_total', 'amount'):
        field = rec._fields.get(fname)
        if field and field.type == 'monetary' and rec.has_field_access(field, 'read') and rec[fname]:
            return format_amount(env, rec[fname], rec[rec._fields[fname].get_currency_field(rec)] or env.company.currency_id)
    return ''


def _entry(env, rec, stamp, title, icon, color):
    party = rec.partner_id.sudo().display_name if 'partner_id' in rec._fields and rec.partner_id and rec._name != 'res.partner' else ''
    detail = ' · '.join(p for p in (rec.display_name, party, _amount(env, rec)) if p)
    return {'model': rec._name, 'id': rec.id, 'at': fields.Datetime.to_string(stamp), 'title': title, 'detail': detail, 'icon': icon, 'color': color}


@widget('activity', ['mail.message'], 'Aktivitas Terbaru',
        'Peristiwa yang dicatat sistem pada dokumen (pesanan dikonfirmasi, faktur terbit, pembayaran, dan lainnya) yang boleh Anda baca.')
def activity(env, ctx, limit=6):
    limit = min(max(int(limit), 1), MAX_LIMIT)
    now = fields.Datetime.now()
    subtypes = {}
    for xmlid, look in EVENTS.items():
        subtype = env.ref(xmlid, raise_if_not_found=False)
        if subtype and can_read(env, subtype.sudo().res_model or ''):
            subtypes[subtype.id] = (subtype.sudo().res_model, look)
    entries = []
    if subtypes:
        # lebih banyak dari batas, karena sebagian pesan bisa tersaring atau berasal dari dokumen yang sudah dihapus
        messages = env['mail.message'].search(
            [('subtype_id', 'in', list(subtypes)), ('model', 'in', list({m for m, _l in subtypes.values()})), ('date', '<=', now)],
            order='date desc, id desc', limit=limit * 3)
        by_model = {}
        for msg in messages:
            by_model.setdefault(msg.model, set()).add(msg.res_id)
        alive = {m: {r.id: r for r in env[m].browse(ids).exists()._filtered_access('read')} for m, ids in by_model.items()}
        for msg in messages:
            rec = alive[msg.model].get(msg.res_id)
            if not rec or ('company_id' in rec._fields and rec.sudo().company_id and rec.sudo().company_id not in env.companies):
                continue
            title, icon, color = subtypes[msg.subtype_id.id][1]
            if msg.model == 'account.move' and rec.move_type in ('in_invoice', 'in_refund'):
                title = title.replace('Faktur', 'Tagihan pemasok')
            if msg.model == 'stock.picking' and rec.state == 'done':
                continue    # sudah diwakili "Transfer gudang selesai"
            entries.append(_entry(env, rec, msg.date, title, icon, color))
    for model, domain, stamp, title, icon, color in _creations(env):
        for rec in env[model].search([*domain, (stamp, '!=', False), (stamp, '<=', fields.Datetime.to_string(now))], order=f'{stamp} desc, id desc', limit=limit):
            entries.append(_entry(env, rec, rec[stamp], title, icon, color))
    entries.sort(key=lambda e: e['at'], reverse=True)
    seen, unique = set(), []
    for e in entries:   # satu peristiwa yang sama tidak tampil dua kali
        key = (e['model'], e['id'], e['title'])
        if key not in seen:
            seen.add(key)
            unique.append(e)
    if limit < MAX_LIMIT:
        # tampilan ringkas: peristiwa beruntun yang sejenis (mis. 20 transfer sekaligus) paling banyak dua, agar modul lain terlihat
        shown = []
        for e in unique:
            if len(shown) >= 2 and shown[-1]['title'] == shown[-2]['title'] == e['title']:
                continue
            shown.append(e)
        return {'items': shown[:limit], 'more': len(unique) > limit}
    return {'items': unique[:limit], 'more': False}
