"""Kartu untuk administrator bila datanya tidak aman. Hanya mereka yang boleh membaca pengaturan pencadangan, jadi orang lain tidak menerimanya."""
from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('backup_attention', ['clickerp.backup.policy'])
def backup_attention(env):
    policy = env['clickerp.backup.policy'].search([], limit=1)
    if not policy or policy.health == 'ok':
        return None
    titles = {'warning': env._('Pencadangan perlu diperhatikan'), 'never': env._('Data belum pernah dicadangkan'), 'late': env._('Pencadangan data terlambat'),
              'service': env._('Pencadangan data tidak berjalan'), 'off': env._('Pencadangan data dimatikan')}
    return _result(titles[policy.health], policy.health_note, 'warning' if policy.health == 'warning' else 'critical', 'clickerp.backup.policy', [], 1, None, '')
