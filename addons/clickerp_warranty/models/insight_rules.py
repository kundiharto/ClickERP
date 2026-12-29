from odoo.tools import format_date

from odoo.addons.clickerp_insights.models.insight_rules import MAX_IDS, _result, _scope, rule


@rule('warranty_ending', ['clickerp.customer.unit'])
def warranty_ending(env):
    if not env['clickerp.warranty.policy']._for(env.company).remind:
        return None
    Unit = env['clickerp.customer.unit']
    units = Unit.search([*Unit._ending_domain(), *_scope(env, 'warranty_ending')], order='warranty_end, id')
    if not units:
        return None
    title = env._('Garansi %(n)g barang dari %(p)s pelanggan segera habis', n=sum(units.mapped('qty')), p=len(units.partner_id))
    body = env._('Paling awal: %(p)s, %(d)s. Buka barangnya, lalu klik “Tawarkan Perpanjangan”.', p=units[0].partner_id.sudo().name, d=format_date(env, units[0].warranty_end))
    return _result(title, body, 'info', Unit._name, [('id', 'in', units.ids[:MAX_IDS])], len(units))
