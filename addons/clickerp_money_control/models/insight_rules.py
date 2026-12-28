"""Satu baris perhatian di Ringkasan utama. Berjalan dengan hak pembacanya, dan tidak membawa isi pengajuan ke AI: `prompt` sengaja kosong."""
from odoo import fields

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule

from .refund_request import LIVE_STATES


@rule('money_refund_attention', ['clickerp.refund.request'])
def refund_attention(env):
    domain = ['|', ('outcome', '=', 'mismatch'), '&', ('state', 'in', LIVE_STATES), ('due_date', '<', fields.Date.context_today(env['clickerp.refund.request']))]
    found = env['clickerp.refund.request'].search(domain)
    if not found:
        return None
    wrong = len(found.filtered(lambda request: request.outcome == 'mismatch'))
    parts = [env._('%s berbeda dengan mutasi bank', wrong)] if wrong else []
    if len(found) > wrong:
        parts.append(env._('%s lewat tenggat', len(found) - wrong))
    return _result(env._('%s pengembalian dana perlu diperiksa', len(found)), ', '.join(parts) + '.', 'critical' if wrong else 'warning', 'clickerp.refund.request', domain, len(found), None, '')
