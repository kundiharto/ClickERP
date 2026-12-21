from datetime import timedelta

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_quotation_expiring', ['pi.supplier.quotation'])
def pi_quotation_expiring(env):
    now = env.cr.now()
    domain = [('state', 'in', ('verified', 'valid', 'expiring')), ('valid_until', '>', now), ('valid_until', '<=', now + timedelta(days=14))]
    records = env['pi.supplier.quotation'].search(domain)
    if not records:
        return None
    critical = records.filtered(lambda r: r.valid_until <= now + timedelta(days=7))
    return _result(f'{len(records)} kutipan pemasok berakhir dalam 14 hari', 'Minta kutipan terbaru sebelum harga beli tidak dapat dipegang.',
                   'critical' if critical else 'warning', 'pi.supplier.quotation', domain, len(records))


@rule('pi_discovery_overdue', ['pi.discovery.request'])
def pi_discovery_overdue(env):
    domain = env['pi.discovery.request']._overdue_domain()
    records = env['pi.discovery.request'].search(domain)
    if not records:
        return None
    return _result(f'{len(records)} permintaan discovery melewati tenggat', 'Buka Bangku Kerja Sourcing dan selesaikan atau jadwalkan ulang.',
                   'warning', 'pi.discovery.request', domain, len(records))


@rule('pi_cost_basis_changed', ['pi.cost.analysis'])
def pi_cost_basis_changed(env):
    domain = [('state', '=', 'approved'), ('basis_changed', '=', True)]
    records = env['pi.cost.analysis'].search(domain)
    if not records:
        return None
    return _result(f'{len(records)} analisis biaya perlu dibuat ulang (harga kutipan/kurs berubah)', 'Buat analisis baru, setujui, lalu perbarui versi penawaran terkait.',
                   'warning', 'pi.cost.analysis', domain, len(records))


@rule('pi_quotation_unapproved_supplier', ['pi.supplier.quotation'])
def pi_quotation_unapproved_supplier(env):
    records = env['pi.supplier.quotation'].search([('state', 'in', ('verified', 'valid', 'expiring'))]).filtered(lambda r: r.supplier_state != 'approved')
    if not records:
        return None
    domain = [('id', 'in', records.ids)]
    return _result(f'{len(records)} kutipan berasal dari pemasok yang belum disetujui', 'Selesaikan verifikasi dan persetujuan pemasok.',
                   'info', 'pi.supplier.quotation', domain, len(records))
