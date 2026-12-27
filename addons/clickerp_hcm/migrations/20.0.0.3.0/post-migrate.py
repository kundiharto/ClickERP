from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Kebijakan yang sudah ada mendapat langkah Siapkan Penggajian tepat sesudah Isi Kontrak. Susunan yang sudah diubah tidak disentuh."""
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'id_ID'})
    vals = next(row for row in env['hcm.onboarding.step']._defaults() if row['code'] == 'payroll')
    for policy in env['hcm.policy'].search([]):
        contract = policy.onboarding_step_ids.filtered(lambda s: s.code == 'contract')[:1]
        if contract and not policy.onboarding_step_ids.filtered(lambda s: s.code == 'payroll'):
            env['hcm.onboarding.step'].create({**vals, 'policy_id': policy.id, 'sequence': contract.sequence + 5})
