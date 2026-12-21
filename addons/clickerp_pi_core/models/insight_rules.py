from datetime import timedelta

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_validity_expiring', ['pi.validity'])
def pi_validity_expiring(env):
    now = env.cr.now()
    domain = [('is_current', '=', True), ('revoked_at', '=', False), ('valid_until', '>', now),
              ('valid_until', '<=', now + timedelta(days=14))]
    records = env['pi.validity'].search(domain)
    if not records:
        return None
    critical = records.filtered(lambda r: r.valid_until <= now + timedelta(days=7))
    return _result(f'{len(records)} masa berlaku komersial berakhir dalam 14 hari',
                   'Perbarui sebelum produk tidak bisa ditawarkan.', 'critical' if critical else 'warning',
                   'pi.validity', [('id', 'in', records.ids)], len(records))


@rule('pi_products_blocked', ['pi.eligibility.log'])
def pi_products_blocked(env):
    domain = [('pi_state', '=', 'active'), ('pi_eligibility_status', '=', 'blocked')]
    products = env['product.template'].search(domain)
    if not products:
        return None
    return _result(f'{len(products)} produk aktif tidak boleh ditawarkan',
                   'Buka tiap produk untuk melihat alasan dan langkah berikutnya.', 'critical', 'product.template', domain,
                   len(products))


@rule('pi_event_dead', ['clickerp.domain.event'])
def pi_event_dead(env):
    domain = [('state', '=', 'dead')]
    events = env['clickerp.domain.event'].search(domain)
    if not events:
        return None
    return _result(f'{len(events)} peristiwa Product Intelligence gagal permanen',
                   'Sebagian tugas/pengingat mungkin belum dibuat. Periksa galatnya lalu coba lagi.', 'critical',
                   'clickerp.domain.event', domain, len(events))
