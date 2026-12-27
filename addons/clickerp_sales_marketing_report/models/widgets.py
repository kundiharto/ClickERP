"""Kartu untuk Ringkasan. Angkanya diambil dari laporan yang sama dengan layar Laporan Penjualan, termasuk hak lihatnya."""
from odoo.addons.clickerp_dashboard.models.registry import widget

from ..lib.numbers import D
from ..lib.periods import Period


def _allowed(env):
    access = env['clickerp.sales.report.access']
    return access._has('self') or access._has('org')


@widget('sales_target', [], 'Target Tahun Ini',
        'Laporan Penjualan: penjualan bersih tahun ini dibanding targetnya. Cakupannya mengikuti hak Anda: perusahaan, tim yang dipimpin, atau diri sendiri.', icon='target', fixed=True, when=_allowed)
def sales_target(env, ctx):
    access, page = env['clickerp.sales.report.access'], env['clickerp.sales.report.page']
    if access._has('org'):
        scope, key = 'org', False
    else:
        team = access._teams()[:1]
        scope, key = ('team', team.id) if team else ('user', env.uid)
    period = Period('year', ctx.today.year, 1)
    ready = env['clickerp.sales.report.ready']._of(period, scope, key)
    report = page._open(period, scope, key, {}, ready)[0]
    line = next((li for li in report['target']['lines'] if li['key'] == 'net_sales' and D(li['target'] or 0)), None)
    params = {'page': 'user' if scope == 'user' else 'team', 'kind': 'year', 'year': period.year, 'number': 1, 'scope': f'{scope}:{key or 0}'}
    action = {'type': 'ir.actions.client', 'tag': 'clickerp_sales_report', 'name': 'Laporan Penjualan', 'params': params}
    if not line:
        return {'empty': True, 'empty_text': f'Target penjualan {period.year} belum diisi di Laporan Penjualan.', 'action': action}
    value, target = float(D(line['actual'] or 0)), float(D(line['target']))
    return {'kind': 'money', 'value': value, 'target': target, 'percent': round(value * 100 / target, 1), 'left': max(target - value, 0.0), 'year': period.year,
            'elapsed': round(100 * ctx.today.timetuple().tm_yday / (366 if period.year % 4 == 0 else 365)),
            'scope': {'org': 'Seluruh perusahaan', 'team': report['scope']['name'], 'user': 'Penjualan Anda'}[scope], 'action': action}
