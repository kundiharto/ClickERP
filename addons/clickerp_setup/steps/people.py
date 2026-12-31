"""Siapa yang masuk, dan apa yang boleh mereka kerjakan."""
from ..registry import DONE, MISSING, REVIEW, names, step

ADMIN = dict(who='Administrator', groups=['base.group_system'], open='base.action_res_users')
# Pekerjaan yang harus ada orangnya sejak hari pertama: {bagian: peran yang mengerjakannya}
JOBS = {
    'Penjualan': ('role_sales', 'role_sales_admin', 'role_sales_manager'), 'Pembelian': ('role_supply', 'role_supply_manager'),
    'Gudang': ('role_warehouse', 'role_supply_manager'), 'Keuangan': ('role_accountant', 'role_finance_manager'),
}


def staff(env, company):
    return env['res.users'].search([('share', '=', False), ('company_ids', 'in', company.ids)])


def role_groups(env):
    data = env['ir.model.data'].search([('module', '=', 'clickerp_roles'), ('model', '=', 'res.groups'), ('name', '=like', 'role\\_%')])
    return {row.name: row.res_id for row in data}


@step('people.admins', 'people', 'Dua administrator', level='must', why='Bila satu-satunya administrator lupa sandi atau berhenti, tidak ada yang bisa membuka pengaturan.', **ADMIN)
def _(env, company):
    admins = staff(env, company).filtered(lambda user: user.has_group('base.group_system'))
    return (DONE, names(admins)) if len(admins) > 1 else (MISSING, 'Baru satu: %s.' % names(admins))


@step('people.default_password', 'people', 'Sandi administrator awal diganti', level='must', why='Siapa pun yang membaca petunjuk pemasangan bisa masuk sebagai administrator.', who='Administrator',
      groups=['base.group_system'], needs=['clickerp.login.policy'], open='clickerp_login_security.action_login_policy')
def _(env, company):
    return MISSING if env['clickerp.login.policy']._default_admin_password() else DONE


@step('people.roles', 'people', 'Setiap pengguna punya peran', level='must', why='Tanpa peran, orangnya masuk tetapi tidak menemukan pekerjaannya.', **ADMIN)
def _(env, company):
    roles = set(role_groups(env).values())
    if not roles:
        return DONE
    users = staff(env, company)
    lost = users.filtered(lambda user: not roles & set(user.all_group_ids.ids))
    if len(users) < 2:
        return MISSING, 'Baru ada satu pengguna.'
    return (REVIEW, 'Belum punya: %s.' % names(lost)) if lost else (DONE, f'{len(users)} pengguna')


@step('people.jobs', 'people', 'Setiap pekerjaan ada orangnya', why='Dokumennya berhenti di bagian yang tidak punya orang.', **ADMIN)
def _(env, company):
    roles, users = role_groups(env), staff(env, company)
    if not roles:
        return DONE
    held = set(users.group_ids.ids)
    vacant = [job for job, keys in JOBS.items() if not held & {roles[key] for key in keys if key in roles}]
    return (REVIEW, 'Belum ada: %s.' % ', '.join(vacant)) if vacant else DONE
