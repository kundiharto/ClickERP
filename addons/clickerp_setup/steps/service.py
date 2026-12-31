"""Layanan sesudah penjualan."""
from ..registry import DONE, MISSING, REVIEW, names, step

MANAGER = dict(who='Manajer Layanan', groups=['clickerp_helpdesk.group_helpdesk_manager'])


@step('service.team', 'service', 'Petugas yang menerima tiket', why='Tiket pelanggan masuk tanpa ada yang mengerjakan.', needs=['clickerp.helpdesk.team'], open='clickerp_helpdesk.action_team', **MANAGER)
def _(env, company):
    teams = env['clickerp.helpdesk.team'].search([('company_id', 'in', (False, company.id))])
    empty = teams.filtered(lambda team: not team.member_ids)
    if not teams:
        return MISSING
    return (REVIEW, 'Belum ada anggota: %s.' % names(empty)) if empty else (DONE, names(teams))


@step('service.warranty', 'service', 'Ketentuan garansi', why='Pelanggan dan petugas menafsirkan garansi masing-masing.', needs=['clickerp.warranty.policy'], open='clickerp_warranty.action_policy', **MANAGER)
def _(env, company):
    policy = env['clickerp.warranty.policy'].search([('company_id', '=', company.id)], limit=1)
    return DONE if policy and policy.covered_text else MISSING
