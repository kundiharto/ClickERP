"""Pembaca dokumen: mengubah sebuah dokumen menjadi penerima, variabel, keadaan, dan hal yang menghalangi pengiriman.

Modul lain menambah dukungan dengan `@wa_adapter('nama.model')` pada fungsi `(env, record, data)` yang melengkapi `data`.
Dokumen tanpa adaptor tetap berjalan lewat pembacaan umum (partner_id / telepon)."""
from odoo import api, models
from odoo.tools import format_date, formatLang

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164

ADAPTERS = {}
PHONE_FIELDS = ('phone', 'partner_phone', 'mobile')
NAME_FIELDS = ('partner_name', 'customer_name', 'contact_name')


def wa_adapter(model):
    def deco(fn):
        ADAPTERS[model] = fn
        return fn
    return deco


def money(env, amount, currency):
    return formatLang(env, amount, currency_obj=currency).replace('\xa0', ' ')


def day(env, value):
    return format_date(env, value, lang_code='id_ID', date_format='d MMMM y') if value else ''


class WaAdapter(models.AbstractModel):
    _name = 'clickerp.wa.adapter'
    _description = 'Pembaca Dokumen untuk WhatsApp'

    @api.model
    def _read(self, record):
        """Data pesan untuk satu dokumen. Dibaca dengan hak pemanggil (`record.env`), jadi periksa akses dulu."""
        record.ensure_one()
        env, names = record.env, record._fields
        partner = record if record._name == 'res.partner' else record.partner_id if 'partner_id' in names else env['res.partner']
        name = partner.name or next((record[f] for f in NAME_FIELDS if f in names and record[f]), '')
        raw = (partner and partner._wa_phone()) or next((record[f] for f in PHONE_FIELDS if f in names and names[f].type == 'char' and record[f]), '')
        company = record.company_id if 'company_id' in names and record.company_id else env.company
        data = {
            'partner': partner, 'name': name, 'phone_raw': raw or '', 'phone': normalize_phone_e164(raw) or '', 'company': company,
            'variables': {'nama': name, 'dokumen': record.display_name, 'perusahaan': company.name, 'pengirim': env.user.name},
            'facts': {'role': 'any', 'intent': env.context.get('wa_intent') or 'offer'}, 'blockers': [], 'report': False, 'portal': 'access_token' in names and hasattr(record, 'get_portal_url'),
        }
        if partner:
            data['facts']['role'] = 'vendor' if 'supplier_rank' in partner._fields and partner.supplier_rank and not partner.customer_rank else 'customer'
        if record._name in ADAPTERS:
            ADAPTERS[record._name](env, record, data)
        return data

    @api.model
    def _on_sent(self, record):
        """Dipanggil sistem setelah pesan benar-benar terkirim. Penawaran draf ditandai Terkirim, sama seperti saat dikirim lewat email."""
        if record._name == 'sale.order' and record.state == 'draft':
            record.action_quotation_sent()


def stock_status(order):
    """'ready' bila semua barang stok cukup, 'indent' bila ada yang kurang, 'unknown' bila tidak dapat dipastikan."""
    lines = order.order_line.filtered(lambda l: l.product_id and not l.display_type)
    if not lines:
        return 'unknown'
    if 'free_qty' not in lines.product_id._fields:
        return 'unknown'
    needed = {}
    for line in lines.filtered(lambda l: l.product_id.is_storable):
        qty = line.product_uom_id._compute_quantity(line.product_uom_qty, line.product_id.uom_id) if line.product_uom_id else line.product_uom_qty
        needed[line.product_id] = needed.get(line.product_id, 0.0) + qty
    if not needed:
        return 'unknown'
    context = {'sale_ready_only': True}      # hanya lokasi siap jual (clickerp_quotation); tanpa modul itu tidak berpengaruh
    if 'warehouse_id' in order._fields and order.warehouse_id:
        context['warehouse_id'] = order.warehouse_id.id
    return 'ready' if all(p.sudo().with_company(order.company_id).with_context(**context).free_qty >= qty for p, qty in needed.items()) else 'indent'


def quote_validity(order, soon=3):
    """'open' (belum mendesak atau tanpa batas), 'expiring' (tiga hari terakhir), atau 'expired'."""
    if not order.validity_date:
        return 'open'
    left = (order.validity_date - order.company_id._clickerp_local_day()).days
    return 'expired' if left < 0 else 'expiring' if left <= soon else 'open'


@wa_adapter('sale.order')
def _sale_order(env, order, data):
    items = order.order_line.filtered(lambda l: l.product_id and not l.display_type)
    summary = items[:1].product_id.name or ''
    if len(items) > 1:
        summary = f'{summary} dan {len(items) - 1} barang lain'
    data['variables'].update(nomor=order.name, total=money(env, order.amount_total, order.currency_id), berlaku_sampai=day(env, order.validity_date),
                             barang=summary)
    stage = {'draft': 'quotation', 'sent': 'quotation', 'sale': 'order'}.get(order.state, 'cancelled')
    data['facts'].update(role='customer', stage=stage, stock=stock_status(order.sudo()), validity=quote_validity(order))
    data['report'] = 'sale.action_report_saleorder'
    if stage == 'cancelled':
        data['blockers'].append(env._('Penawaran ini sudah dibatalkan.'))


@wa_adapter('account.move')
def _account_move(env, move, data):
    today = move.company_id._clickerp_local_day()
    due = move.invoice_date_due
    paid = move.payment_state in ('paid', 'in_payment', 'reversed')
    phase = 'paid' if paid else 'unknown' if not due else 'before' if due > today else 'today' if due == today else 'overdue'
    data['variables'].update(nomor=move.name, total=money(env, move.amount_total, move.currency_id), sisa=money(env, move.amount_residual, move.currency_id),
                             jatuh_tempo=day(env, due), hari_terlambat=str((today - due).days) if phase == 'overdue' else '')
    data['facts'].update(role='customer', stage='invoice', due=phase)
    data['report'] = 'account.account_invoices'
    if move.move_type != 'out_invoice':
        data['blockers'].append(env._('Hanya faktur pelanggan yang dapat dikirim lewat WhatsApp.'))
    elif move.state != 'posted':
        data['blockers'].append(env._('Faktur belum dikonfirmasi. Klik “Konfirmasi” dulu, lalu kirim.'))
    elif 'bad_debt_state' in move._fields and move.bad_debt_state == 'posted':
        data['blockers'].append(env._('Piutang faktur ini sudah dihapus karena tidak tertagih, jadi tidak ditagih atau dikabarkan lunas ke pelanggan.'))


@wa_adapter('pi.supplier.quotation')
def _supplier_quotation(env, quotation, data):
    """Hanya data milik pemasok itu sendiri. Harga, biaya, margin, dan pemasok lain sengaja tidak pernah menjadi variabel."""
    today = quotation.company_id._clickerp_local_day()
    data['variables'].update(nomor=quotation.supplier_reference or '', dokumen=quotation.supplier_reference or '', berlaku_sampai=day(env, quotation.valid_until_date),
                             barang=', '.join(quotation.line_ids.product_tmpl_id.mapped('name')[:3]))
    data['facts'].update(role='vendor', stage='supplier_quotation', validity='expired' if quotation.valid_until_date and quotation.valid_until_date < today else 'valid')
    if quotation.state in ('withdrawn', 'superseded'):
        data['blockers'].append(env._('Penawaran pemasok ini sudah ditarik atau diganti revisi baru.'))


@wa_adapter('hr.applicant')
def _applicant(env, applicant, data):
    data['facts']['role'] = 'applicant'
