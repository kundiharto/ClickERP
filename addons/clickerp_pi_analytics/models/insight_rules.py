from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('pi_repeated_unmet_demand', ['pi.inquiry.line'])
def pi_repeated_unmet_demand(env):
    service = env['pi.analytics']
    if not service._can_area('demand'):
        return None
    least = service._min_requests()
    groups = [g for g in service._unmet_groups(service._ctx(90)) if len(g['lines']) >= least and not g['lines'].discovery_task_id]
    if not groups:
        return None
    lines = env['pi.inquiry.line'].union(*[g['lines'] for g in groups])
    return _result(f'{len(groups)} produk diminta berulang tetapi belum ada',
                   f'Terbanyak: "{groups[0]["name"]}", {len(groups[0]["lines"])} kali dalam 90 hari. Buka lalu klik "Minta Discovery".',
                   'warning', 'pi.inquiry.line', [('id', 'in', lines.ids)], len(lines))
