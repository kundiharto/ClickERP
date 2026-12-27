"""Kartu untuk Ringkasan. Hasilnya sudah dihitung modul ini; di sini hanya dibaca dengan hak pengguna (aturan akses), tanpa sudo."""
from odoo.addons.clickerp_dashboard.models.registry import widget

AXES = [('Kecepatan', 'speed'), ('Produktivitas', 'throughput'), ('Kualitas', 'quality'), ('Tepat batas waktu', None), ('Nilai gabungan', 'composite')]


def _values(snapshot):
    late = 100 * (1 - snapshot.late_count / snapshot.done_count) if snapshot.done_count else None
    return [round(value, 1) if value is not None else None for value in (snapshot._value(name) if name else late for _label, name in AXES)]


@widget('team_scores', ['clickerp.kpi.snapshot'], 'Nilai Tim',
        'Kinerja Kerja: hasil periode terakhir yang sudah dihitung, skala 0 sampai 100, dibanding periode sebelumnya. '
        'Pimpinan melihat seluruh perusahaan; kepala departemen melihat departemennya.', icon='trophy', fixed=True,
        when=lambda env: env.user.has_group('clickerp_performance.group_kpi_org') or env.user.has_group('clickerp_performance.group_kpi_team'))
def team_scores(env, ctx):
    Snapshot = env['clickerp.kpi.snapshot']
    found = Snapshot.browse()
    for scope in ('company', 'department'):
        found = Snapshot._latest([('scope', '=', scope), ('company_id', '=', env.company.id), ('sample', '>', 0)])
        if found:
            break
    if not found:
        return None
    now = found[0]
    before = found.filtered(lambda s: s.period_id != now.period_id and s.department_id == now.department_id)[:1]
    current, previous = _values(now), _values(before) if before else []
    shown = [i for i, value in enumerate(current) if value is not None]
    if len(shown) < 3:
        return None     # bidangnya baru terbentuk dari tiga ukuran
    return {'name': now.department_id.sudo().name or 'Seluruh perusahaan', 'axes': [AXES[i][0] for i in shown], 'current': [current[i] for i in shown],
            'previous': [previous[i] for i in shown] if previous and all(previous[i] is not None for i in shown) else [], 'labels': [now.period_id.sudo().name, before.period_id.sudo().name or ''],
            'action': {'type': 'ir.actions.client', 'tag': 'clickerp_performance', 'name': 'Kinerja Kerja', 'params': {'page': 'overview' if now.scope == 'company' else 'team'}}}
