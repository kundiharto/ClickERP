from datetime import timedelta

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('vendor_claims_waiting', ['clickerp.quality.alert', 'purchase.order'])
def vendor_claims_waiting(env):
    if not env.user.has_group('purchase.group_purchase_user'):
        return None
    company = env.company
    limit = company._clickerp_local_day() - timedelta(days=max(company.sudo().vendor_claim_days, 0))
    domain = [('claim_state', '=', 'sent'), ('claim_sent_on', '<=', limit), ('company_id', 'in', (False, company.id))]
    claims = env['clickerp.quality.alert'].search(domain)
    if not claims:
        return None
    vendors = ', '.join(claims.sudo().vendor_id.mapped('name')[:3])
    return _result(f'{len(claims)} klaim pemasok belum dijawab lebih dari {company.sudo().vendor_claim_days} hari',
                   f'Hubungi {vendors}, lalu catat jawabannya di panel Klaim.', 'warning', 'clickerp.quality.alert', domain, len(claims))
