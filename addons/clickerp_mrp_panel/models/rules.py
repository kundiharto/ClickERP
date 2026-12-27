"""Aturan rekomendasi proaktif khusus manufaktur (didaftarkan ke clickerp_insights)."""
from odoo import fields

from odoo.addons.clickerp_insights.models.insight_rules import rule, _result

MRP_RULES = []


def mrp_rule(code, requires):
    def deco(fn):
        MRP_RULES.append((code, fn))
        return rule(code, requires)(fn)
    return deco


@mrp_rule('mrp_orders_late', ['mrp.production'])
def mrp_orders_late(env):
    domain = [('state', 'in', ('confirmed', 'progress', 'to_close')), ('date_deadline', '<', fields.Datetime.now())]
    orders = env['mrp.production'].search(domain)
    if not orders:
        return None
    worst = (fields.Datetime.now() - min(orders.mapped('date_deadline'))).days
    return _result(
        f'{len(orders)} pesanan produksi melewati tenggat',
        f'Yang paling terlambat sudah {worst} hari. Tinjau kapasitas, bahan, dan prioritas.',
        'critical' if worst > 3 else 'warning', 'mrp.production', domain, len(orders), None,
        'Analisis pesanan produksi yang melewati tenggat: penyebab (bahan, kapasitas, work order terblokir) dan urutan penanganan yang disarankan.')


@mrp_rule('mrp_material_shortage', ['mrp.production'])
def mrp_material_shortage(env):
    domain = [('state', '=', 'confirmed'), ('reservation_state', '=', 'confirmed')]
    orders = env['mrp.production'].search(domain)
    if not orders:
        return None
    return _result(
        f'{len(orders)} pesanan produksi menunggu bahan',
        'Bahan baku belum tersedia penuh. Buat pembelian atau pindahkan stok agar produksi tidak berhenti.',
        'warning', 'mrp.production', domain, len(orders), None,
        'Tampilkan komponen yang kurang untuk pesanan produksi yang menunggu bahan, dan sarankan pembelian atau pemindahan stok.')


@mrp_rule('mrp_workcenter_blocked', ['mrp.workcenter'])
def mrp_workcenter_blocked(env):
    domain = [('working_state', '=', 'blocked')]
    wcs = env['mrp.workcenter'].search(domain)
    if not wcs:
        return None
    return _result(
        f'{len(wcs)} work center sedang terhambat',
        'Mesin: ' + ', '.join(wcs.mapped('name')[:5]) + '. Tindak lanjuti agar jadwal tidak mundur.',
        'critical', 'mrp.workcenter', domain, len(wcs), None,
        'Jelaskan work center yang terhambat, alasan hambatan terakhir, dan dampaknya ke jadwal produksi.')


@mrp_rule('mrp_low_oee', ['mrp.workcenter', 'mrp.workcenter.productivity'])     # OEE dihitung dari catatan waktu mesin
def mrp_low_oee(env):
    wcs = env['mrp.workcenter'].search([]).filtered(lambda w: w.oee and w.oee < 60)
    if not wcs:
        return None
    return _result(
        f'{len(wcs)} work center dengan OEE di bawah 60%',
        'OEE rendah menandakan banyak waktu henti atau performa turun: ' + ', '.join(wcs.mapped('name')[:5]) + '.',
        'warning', 'mrp.workcenter', [('id', 'in', wcs.ids)], len(wcs), None,
        'Analisis penyebab OEE rendah pada work center ini berdasarkan waktu henti dan performa, lalu beri langkah perbaikan.')


@mrp_rule('mrp_quality_alerts', ['clickerp.quality.alert'])
def mrp_quality_alerts(env):
    domain = [('stage_id.done', '=', False)]
    alerts = env['clickerp.quality.alert'].search(domain)
    if not alerts:
        return None
    return _result(
        f'{len(alerts)} peringatan mutu belum selesai',
        'Tangani penyebab ketidaksesuaian agar tidak berulang.',
        'warning', 'clickerp.quality.alert', domain, len(alerts), None,
        'Ringkas peringatan mutu yang masih terbuka, kelompokkan menurut penyebab, dan sarankan tindakan korektif.')
