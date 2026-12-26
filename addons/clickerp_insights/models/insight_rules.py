"""Aturan pendeteksi rekomendasi. Setiap aturan:
- berjalan dengan env PENGGUNA (hanya melihat data yang boleh dilihatnya; tanpa sudo);
- dilewati bila modul/model belum terpasang atau pengguna tak berhak membaca modelnya;
- dilewati bila `clickerp.insight.rule._summary_scope(code)` menyatakan peran pengguna bukan penerimanya. Boleh membaca dokumen belum berarti perlu menerima ringkasan seluruh perusahaan;
- mengembalikan None bila tak ada yang perlu dilaporkan.
Menambah aturan: tulis fungsi dan daftarkan dengan @rule(code, requires=[...])."""
from datetime import timedelta

from odoo import fields
from odoo.tools.misc import format_amount

RULES = []
MAX_IDS = 200


def rule(code, requires):
    def deco(fn):
        RULES.append({'code': code, 'requires': requires, 'fn': fn})
        return fn
    return deco


def _usable(env, models):
    return all(m in env and env[m].has_access('read') for m in models)


def _scope(env, code):
    """Syarat tambahan untuk ringkasan yang dipersempit ke dokumen milik pengguna."""
    return env['clickerp.insight.rule']._summary_scope(code) or []


def _sum_company(records, field, date_field=None):
    """Jumlah dalam mata uang perusahaan pengguna (mata uang campuran dikonversi)."""
    env = records.env
    company, total = env.company, 0.0
    for r in records[:500]:
        cur = r.currency_id or company.currency_id
        day = (r[date_field] if date_field and r[date_field] else company._clickerp_local_day())
        total += cur._convert(r[field], company.currency_id, company, day)
    return total


def _money(env, amount):
    return format_amount(env, amount, env.company.currency_id)


def _result(title, body, severity, model, domain, count, amount=None, prompt=''):
    return {'title': title, 'body': body, 'severity': severity, 'res_model': model,
            'domain': domain, 'count': count, 'amount': amount or 0.0, 'prompt': prompt}


@rule('purchase_approval', ['purchase.order'])
def purchase_approval(env):
    domain = [('state', '=', 'to approve')]
    pos = env['purchase.order'].search(domain)
    if not pos:
        return None
    total = _sum_company(pos, 'amount_total', 'date_order')
    return _result(
        f'{len(pos)} permintaan pembelian menunggu approval',
        f'Tinjau sekarang agar pengadaan tidak tertahan. Nilai total {_money(env, total)}.',
        'warning', 'purchase.order', domain, len(pos), total,
        'Tampilkan pesanan pembelian yang menunggu approval beserta pemasok dan nilainya, lalu beri rekomendasi mana yang perlu diprioritaskan.')


@rule('invoices_overdue', ['account.move'])
def invoices_overdue(env):
    today = env.company._clickerp_local_day()
    domain = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
              ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', today)]
    moves = env['account.move'].search(domain)
    if not moves:
        return None
    total = sum(moves[:500].mapped('amount_residual_signed'))
    oldest = (today - min(moves.mapped('invoice_date_due'))).days
    return _result(
        f'{len(moves)} invoice melewati jatuh tempo ({_money(env, total)})',
        f'Follow up pelanggan untuk menghindari gangguan arus kas. Yang tertua sudah terlambat {oldest} hari.',
        'critical' if oldest > 30 else 'warning', 'account.move', domain, len(moves), total,
        'Tampilkan invoice pelanggan yang melewati jatuh tempo, kelompokkan per pelanggan, dan sarankan urutan penagihan.')


@rule('bills_due_soon', ['account.move'])
def bills_due_soon(env):
    today = env.company._clickerp_local_day()
    domain = [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
              ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<=', today + timedelta(days=7))]
    moves = env['account.move'].search(domain)
    if not moves:
        return None
    total = -sum(moves[:500].mapped('amount_residual_signed'))
    late = len(moves.filtered(lambda m: m.invoice_date_due < today))
    return _result(
        f'{len(moves)} tagihan vendor jatuh tempo dalam 7 hari ({_money(env, abs(total))})',
        'Jadwalkan pembayaran agar tidak kena denda' + (f'; {late} di antaranya sudah lewat.' if late else '.'),
        'critical' if late else 'info', 'account.move', domain, len(moves), abs(total),
        'Tampilkan tagihan vendor yang jatuh tempo dalam 7 hari ke depan dan usulkan jadwal pembayaran berdasarkan jatuh tempo.')


@rule('slow_stock', ['product.product', 'stock.move'])
def slow_stock(env):
    cutoff = fields.Datetime.now() - timedelta(days=30)
    sold = {g[0].id for g in env['stock.move']._read_group(
        [('state', '=', 'done'), ('date', '>=', cutoff), ('location_dest_usage', '=', 'customer')], ['product_id'])}
    prods = env['product.product'].search([('is_storable', '=', True), ('qty_available', '>', 0), ('id', 'not in', list(sold))],
                                          limit=2000)
    if not prods:
        return None
    # Harga beli hanya untuk yang berhak; peran lain tetap mendapat daftarnya tanpa nilai rupiah.
    sees_cost = prods.has_field_access(prods._fields['standard_price'], 'read')
    value = sum(p.qty_available * p.standard_price for p in prods) if sees_cost else None
    return _result(
        f'{len(prods)} produk belum terjual dalam 30 hari terakhir',
        'Bundel atau beri diskon untuk mengosongkan ruang gudang.' + (f' Nilai stok tertahan sekitar {_money(env, value)}.' if sees_cost else ''),
        'info', 'product.product', [('id', 'in', prods.ids[:MAX_IDS])], len(prods), value,
        'Tampilkan produk yang tidak terjual 30 hari terakhir berikut stok dan nilainya, lalu usulkan bundel atau diskon.')


@rule('stale_quotations', ['sale.order'])
def stale_quotations(env):
    cutoff = fields.Datetime.now() - timedelta(days=14)
    domain = [('state', 'in', ('draft', 'sent')), ('date_order', '<', cutoff), *_scope(env, 'stale_quotations')]
    orders = env['sale.order'].search(domain)
    if not orders:
        return None
    total = _sum_company(orders, 'amount_total', 'date_order')
    return _result(
        f'{len(orders)} penawaran belum ditindaklanjuti lebih dari 14 hari',
        f'Nilai total {_money(env, total)} berisiko hangus. Hubungi pelanggan atau tutup penawaran yang tak relevan.',
        'warning' if total else 'info', 'sale.order', domain, len(orders), total,
        'Tampilkan penawaran penjualan yang sudah lebih dari 14 hari belum ditindaklanjuti dan sarankan tindak lanjut untuk tiap pelanggan.')


@rule('stale_leads', ['crm.lead'])
def stale_leads(env):
    cutoff = fields.Datetime.now() - timedelta(days=14)
    domain = [('type', '=', 'opportunity'), ('probability', '<', 100), ('date_last_stage_update', '<', cutoff), *_scope(env, 'stale_leads')]
    leads = env['crm.lead'].search(domain)
    if not leads:
        return None
    return _result(
        f'{len(leads)} peluang tidak bergerak lebih dari 14 hari',
        'Peluang yang diam cenderung hilang. Jadwalkan aktivitas atau geser tahapnya.',
        'info', 'crm.lead', domain, len(leads), sum(leads[:500].mapped('expected_revenue')),
        'Tampilkan peluang CRM yang tidak berpindah tahap lebih dari 14 hari dan sarankan langkah berikutnya.')
