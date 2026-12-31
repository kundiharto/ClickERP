from . import action_info, lib, models, wizard


def post_init_hook(env):
    """Aturan gaji baru memakai akun yang sama dengan aturan Lembur, supaya jurnal gajinya tetap seimbang. Yang sudah diisi tidak disentuh."""
    source = env.ref('clickerp_payroll_id.rule_id_lembur', raise_if_not_found=False)
    if not source:
        return
    for company in env['res.company'].sudo().search([]):
        origin = source.with_company(company)
        for name in ('rule_daily', 'rule_late', 'rule_absence'):
            rule = env.ref(f'clickerp_payroll_policy.{name}').with_company(company)
            for field in ('account_debit_id', 'account_credit_id'):
                if origin[field] and not rule[field]:
                    rule[field] = origin[field]
