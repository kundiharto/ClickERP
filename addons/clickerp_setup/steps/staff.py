"""Karyawan dan penggajian. Boleh menyusul setelah penjualan dan keuangan berjalan."""
from datetime import date

from odoo import fields

from ..registry import DONE, MISSING, REVIEW, step
from .people import staff

MANAGER = dict(who='Manajer SDM', groups=['hr.group_hr_manager'])


@step('staff.employees', 'staff', 'Data karyawan', why='Cuti, absensi, dan persetujuan atasan tidak berjalan.', needs=['hr.employee'], open='hr.open_view_employee_list_my', **MANAGER)
def _(env, company):
    users, linked = staff(env, company), env['hr.employee'].search([('company_id', '=', company.id)]).user_id
    lost = users - linked
    if not linked:
        return MISSING
    return (REVIEW, f'{len(lost)} pengguna belum punya data karyawan.') if lost else DONE


@step('staff.policy', 'staff', 'Kebijakan SDM ditinjau', why='Yang berlaku pilihan bawaan, yang belum tentu cocok dengan perusahaan.', needs=['hcm.policy'], open='clickerp_hcm.action_policy_setup', **MANAGER)
def _(env, company):
    return DONE if env['hcm.policy'].search([('company_id', '=', company.id)], limit=1).setup_done else MISSING


@step('staff.holidays', 'staff', 'Hari libur tahun ini', why='Hari libur terhitung sebagai hari kerja dan alpa.', needs=['resource.calendar.leaves', 'hcm.policy'], open='clickerp_payroll.action_company_holidays', **MANAGER)
def _(env, company):
    year = fields.Date.context_today(env.user).year
    count = env['resource.calendar.leaves'].search_count([('resource_id', '=', False), ('company_id', 'in', (False, company.id)), ('date_from', '>=', date(year, 1, 1)), ('date_from', '<=', date(year, 12, 31))])
    return (DONE, f'{count} hari') if count else (MISSING, f'Tahun {year} belum diisi.')


@step('staff.payroll', 'staff', 'Kebijakan penggajian', why='Lembur, keterlambatan, dan potongan tidak dihitung.', needs=['hr.payroll.policy'], open='clickerp_payroll_policy.action_policy', **MANAGER)
def _(env, company):
    return DONE if env['hr.payroll.policy'].search_count([('company_id', '=', company.id), ('state', '=', 'active')], limit=1) else MISSING
