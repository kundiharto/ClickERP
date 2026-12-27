from odoo.tools import format_date

from odoo.addons.clickerp_insights.models.insight_rules import MAX_IDS, _result, _scope, rule


@rule('recal_due', ['clickerp.customer.unit'])
def recal_due(env):
    """Sales melihat pelanggannya sendiri. Pengelola penjualan melihat semuanya, termasuk pelanggan yang belum punya sales."""
    if not env['clickerp.recal.policy']._for(env.company).remind:
        return None
    Unit = env['clickerp.customer.unit']
    units = Unit.search([*Unit._offer_domain(), *_scope(env, 'recal_due')], order='due_date, id')
    if not units:
        return None
    late, orphan = units.filtered(lambda u: u.step == 'late'), units.filtered(lambda u: not u.user_id)
    body = f'Paling awal: {units[0].partner_id.sudo().name}, {format_date(env, units[0].due_date)}. Buka alatnya, lalu klik “Buat Penawaran Kalibrasi”.'
    if orphan:
        body += f' {len(orphan.partner_id)} pelanggan belum punya sales.'
    total = f'{sum(units.mapped("qty")):g} alat dari {len(units.partner_id)} pelanggan perlu dikalibrasi ulang'
    return _result(f'{total}, {sum(late.mapped("qty")):g} sudah lewat' if late else total, body, 'critical' if late else 'warning', Unit._name, [('id', 'in', units.ids[:MAX_IDS])], len(units))
