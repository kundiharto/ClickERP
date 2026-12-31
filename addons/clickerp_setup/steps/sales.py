"""Penjualan: aturan yang menahan atau meloloskan penawaran."""
from ..registry import DONE, MISSING, REVIEW, names, step

MANAGER = dict(who='Manajer Penjualan', groups=['sales_team.group_sale_manager'])


@step('sales.customers', 'sales', 'Data pelanggan', level='must', why='Penawaran pertama tertahan karena pelanggannya belum ada.', needs=['sale.order'], open='contacts.action_contacts', **MANAGER)
def _(env, company):
    # Mitra baru dianggap perusahaan bila ber-NPWP, jadi yang dihitung semua mitra selain orang dalam
    inside = env['res.company'].search([]).partner_id | env['res.users'].with_context(active_test=False).search([]).partner_id
    if 'hr.employee' in env:
        inside |= env['hr.employee'].with_context(active_test=False).search([]).work_contact_id
    others = env['res.partner'].search_count([('parent_id', '=', False), ('id', 'not in', inside.ids)])
    return (DONE, f'{others} mitra') if others else MISSING


@step('sales.terms', 'sales', 'Termin baku dan penyetujunya', why='Setiap sales bebas memberi tempo, tanpa ada yang menyetujui.', needs=['clickerp.sale.control'], open='clickerp_sale_control.action_control_current', **MANAGER)
def _(env, company):
    control = env['clickerp.sale.control'].search([('company_id', '=', company.id)], limit=1)
    if not control or not control.payment_term_id and not control.approver_ids:
        return MISSING
    if not control.approver_ids:
        return REVIEW, 'Penyetujunya belum ditunjuk.'
    return DONE if control.payment_term_id else (REVIEW, 'Termin standarnya belum dipilih.')


@step('sales.discount', 'sales', 'Penyetuju diskon', why='Harga di bawah batas tertahan, dan tidak ada yang bisa meloloskannya.', needs=['clickerp.quotation.discount'],
      open='base.action_res_users', who='Administrator', groups=['base.group_system'])
def _(env, company):
    group = env.ref('clickerp_pi_pricing.group_discount_approver', raise_if_not_found=False)
    users = env['res.users'].search([('all_group_ids', 'in', group.ids), ('share', '=', False), ('company_ids', 'in', company.ids)]) if group else env['res.users']
    return (DONE, names(users)) if users else MISSING


@step('sales.team', 'sales', 'Ketua tim penjualan', why='Permintaan dari website dan pengingat sales tidak punya penerima.', needs=['crm.team'], open='sales_team.crm_team_action_config', **MANAGER)
def _(env, company):
    teams = env['crm.team'].search([('company_id', 'in', (False, company.id))])
    if not teams:
        return MISSING, 'Belum ada tim.'
    headless = teams.filtered(lambda team: not team.user_id)
    return (REVIEW, 'Belum punya ketua: %s.' % names(headless)) if headless else (DONE, names(teams))
