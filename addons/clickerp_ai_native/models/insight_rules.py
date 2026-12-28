"""Aturan Insight berbasis statistik/prakiraan + aturan untuk modul baru (Langganan, Alamat, Dedupe). Berjalan dengan hak pengguna."""
from datetime import timedelta

from odoo import fields

from odoo.addons.clickerp_insights.models.insight_rules import _money, _result, rule


def _has_field(env, model, field):
    return model in env and field in env[model]._fields


@rule('anomalies_open', ['clickerp.anomaly'])
def anomalies_open(env):
    if not env.user.has_group('clickerp_ai_native.group_analyst'):
        return None
    domain = [('state', '=', 'open')]
    rows = env['clickerp.anomaly'].search(domain)
    if not rows:
        return None
    top = max(rows.mapped('score'))
    return _result(f'{len(rows)} anomali menunggu tinjauan',
                   f'Skor tertinggi {top:.1f}. Contoh: {rows[0].name}. Konfirmasi atau tandai bukan anomali agar sistem belajar.',
                   'critical' if top >= 7 else 'warning', 'clickerp.anomaly', domain, len(rows), None,
                   'Rangkum anomali yang terbuka, kelompokkan menurut jenis, dan sarankan mana yang perlu diselidiki lebih dulu.')


@rule('cashflow_risk', ['account.move', 'account.journal'])
def cashflow_risk(env):
    if not env['clickerp.forecast']._sees_cash():
        return None
    res = env['clickerp.forecast'].cashflow(8)
    negative, low, limit = res['minggu_pertama_negatif'], res.get('minggu_pertama_di_bawah_batas'), res.get('batas_aman')
    if negative is None and low is None:
        return None
    wk = negative if negative is not None else low
    title = f'Saldo kas diprakirakan negatif pada minggu ke-{wk + 1}' if negative is not None else f'Saldo kas diprakirakan di bawah batas aman pada minggu ke-{wk + 1}'
    safe = f' Batas amannya {_money(env, limit)}.' if limit else ''
    # Dengan modul Prakiraan Arus Kas, kartunya membuka prakiraannya; tanpa itu, faktur yang belum dibayar.
    screen = ('clickerp.cash.plan', [('company_id', '=', env.company.id)]) if 'clickerp.cash.plan' in env else ('account.move', [('payment_state', 'in', ('not_paid', 'partial')), ('state', '=', 'posted')])
    return _result(title, f'Saldo terendah {_money(env, res["saldo_terendah"])} dalam 8 minggu.{safe} Percepat penagihan atau jadwalkan ulang pembayaran.',
                   'critical' if negative is not None and wk <= 2 else 'warning', *screen, len(res['mingguan']), abs(res['saldo_terendah']),
                   'Analisis prakiraan arus kas 8 minggu ke depan: kapan saldo turun di bawah batas aman, faktur mana yang perlu ditagih, dan tagihan mana yang bisa ditunda.')


@rule('stockout_risk', ['stock.move', 'product.product'])
def stockout_risk(env):
    risky = [r for r in env['clickerp.forecast'].stock_cover(50) if r['berisiko']]
    if not risky:
        return None
    return _result(f'{len(risky)} produk diprakirakan habis sebelum pasokan datang',
                   f'Paling kritis: {risky[0]["produk"]} (cukup {risky[0]["hari_cukup"]} hari, lead time {risky[0]["lead_hari"]} hari).',
                   'warning', 'product.product', [('id', 'in', [r['product_id'] for r in risky])], len(risky), None,
                   'Tampilkan jangkauan stok produk yang berisiko habis dan susun usulan pembelian dengan jumlah yang disarankan.')


@rule('payment_risk', ['account.move'])
def payment_risk(env):
    today = env.company._clickerp_local_day()
    overdue = env['account.move'].search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
                                          ('invoice_date_due', '<', today)])
    if not overdue:
        return None
    profiles, _default = env['clickerp.forecast'].payment_profiles(overdue.commercial_partner_id.ids)
    chronic = overdue.filtered(lambda m: profiles.get(m.commercial_partner_id.id, {}).get('median', 0) >= 14
                               and (today - m.invoice_date_due).days > profiles[m.commercial_partner_id.id]['p80'])
    if not chronic:
        return None
    total = sum(chronic.mapped('amount_residual'))
    return _result(f'{len(chronic)} faktur terlambat melebihi kebiasaan bayar pelanggannya',
                   f'Pelanggan ini biasanya sudah membayar; keterlambatannya kini tak biasa. Nilai {_money(env, total)}.',
                   'warning', 'account.move', [('id', 'in', chronic.ids)], len(chronic), total,
                   'Analisis faktur yang terlambat melebihi kebiasaan bayar pelanggan dan sarankan tindak lanjut penagihan per pelanggan.')


@rule('agent_plans_waiting', ['clickerp.ai.action'])
def agent_plans_waiting(env):
    domain = [('kind', '=', 'plan'), ('state', '=', 'pending'), ('user_id', '=', env.uid)]
    plans = env['clickerp.ai.action'].search(domain)
    if not plans:
        return None
    return _result(f'{len(plans)} paket tindakan agen menunggu persetujuan Anda',
                   f'Contoh: {plans[0].summary}. Setujui sekali untuk menjalankan semua langkah dalam satu transaksi.',
                   'warning', 'clickerp.ai.action', domain, len(plans), None, '')


# ---- modul baru (aturan hanya aktif bila modulnya terpasang)
@rule('subs_exception', ['sale.order'])
def subs_exception(env):
    if not _has_field(env, 'sale.order', 'sub_exception'):
        return None
    domain = [('sub_state', '=', 'progress'), ('sub_exception', '=', True)]
    subs = env['sale.order'].search(domain)
    if not subs:
        return None
    return _result(f'{len(subs)} langganan berhenti ditagih (pengecualian/pembayaran gagal)',
                   'Penagihan otomatis berhenti pada kontrak ini. Selesaikan masalahnya lalu keluarkan dari pengecualian.',
                   'critical', 'sale.order', domain, len(subs), sum(subs.mapped('sub_mrr')),
                   'Analisis langganan yang tertahan penagihannya: penyebab, pelanggan, dan tindakan yang disarankan.')


@rule('subs_churn_risk', ['sale.order'])
def subs_churn_risk(env):
    if not _has_field(env, 'sale.order', 'sub_close_date'):
        return None
    horizon = env.company._clickerp_local_day() + timedelta(days=14)
    domain = [('sub_state', '=', 'progress'), ('sub_close_date', '!=', False), ('sub_close_date', '<=', horizon)]
    subs = env['sale.order'].search(domain)
    if not subs:
        return None
    mrr = sum(subs.mapped('sub_mrr'))
    return _result(f'{len(subs)} langganan dijadwalkan berhenti dalam 14 hari',
                   f'MRR yang akan hilang {_money(env, mrr)}. Hubungi pelanggan dan tawarkan perpanjangan atau retensi.',
                   'warning', 'sale.order', domain, len(subs), mrr,
                   'Analisis langganan yang akan berhenti: alasan penutupan, nilai MRR, dan strategi retensi per pelanggan.')


@rule('address_needs_review', ['clickerp.partner.address'])
def address_needs_review(env):
    if not env.user.has_group('clickerp_ai_native.group_analyst'):
        return None
    domain = [('status', '=', 'needs_review')]
    n = env['clickerp.partner.address'].search_count(domain)
    if not n:
        return None
    return _result(f'{n} alamat perlu ditinjau', 'Alamat yang diisi manual atau tidak cocok dengan master wilayah mempengaruhi pengiriman dan faktur pajak.',
                   'info', 'clickerp.partner.address', domain, n, None, '')


@rule('dedupe_pending', ['partner.duplicate.candidate'])
def dedupe_pending(env):
    if not env.user.has_group('clickerp_ai_native.group_analyst'):
        return None
    domain = [('status', '=', 'pending')]
    n = env['partner.duplicate.candidate'].search_count(domain)
    if not n:
        return None
    return _result(f'{n} pasangan kontak diduga duplikat', 'Gabungkan atau tandai bukan duplikat agar data pelanggan/vendor bersih.',
                   'info', 'partner.duplicate.candidate', domain, n, None, '')
