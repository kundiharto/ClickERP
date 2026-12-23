"""Saran di Ringkasan. Berjalan dengan hak pengguna sendiri."""
from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('work_sla_breached', ['clickerp.sla.instance'])
def work_sla_breached(env):
    domain = [('is_open', '=', True), ('phase', '=', 'active'), ('breached', '=', True), ('eligible', '=', True)]
    found = env['clickerp.sla.instance'].search(domain)
    if not found:
        return None
    idle = len(found.filtered(lambda i: not i.credited_user_id))
    return _result(f'{len(found)} pekerjaan sudah melewati target waktunya', 'Mulai dari yang paling lama.' + (f' {idle} di antaranya belum punya pelaksana.' if idle else ''), 'warning',
                   'clickerp.sla.instance', domain, len(found), None, 'Ringkas pekerjaan yang melewati target SLA: proses, penyebab, dan mana yang sebaiknya didahulukan.')


@rule('work_overload', ['clickerp.workload.snapshot'])
def work_overload(env):
    Snapshot = env['clickerp.workload.snapshot']
    last = Snapshot.search([], limit=1)
    domain = [('date', '=', last.date), ('overloaded', '=', True)] if last else []
    found = Snapshot.search(domain) if last else last
    if not found:
        return None
    return _result(f'{len(found)} orang memegang pekerjaan melebihi kapasitasnya', 'Buka Beban Kerja untuk melihat siapa yang masih longgar.', 'warning', 'clickerp.workload.snapshot', domain, len(found), None,
                   'Ringkas siapa yang bebannya melebihi kapasitas dan siapa yang masih longgar.')
