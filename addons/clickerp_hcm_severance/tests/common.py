"""Bahan bersama tes hak akhir: karyawan yang keluar, atasan yang memutuskan, dan akun pembukuannya."""
from datetime import date

from odoo.tests import new_test_user

from odoo.addons.clickerp_hcm_payroll.tests.common import PayCase

LAST = date(2026, 6, 30)


class SeveranceCase(PayCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.hr_user = new_test_user(cls.env, 'sdm_hak', groups='hr.group_hr_manager,clickerp_payroll.group_payroll_manager')
        cls.hr_boss_user = new_test_user(cls.env, 'pimpinan_hak', groups='base.group_user')
        cls.hr_boss = cls._employee('Pimpinan SDM', user_id=cls.hr_boss_user.id)
        cls.hr_staff = cls._employee('Petugas SDM', user_id=cls.hr_user.id, parent_id=cls.hr_boss.id)
        cls.accountant = new_test_user(cls.env, 'akuntan_hak', groups='base.group_user,account.group_account_user,account.group_account_invoice')
        account = lambda code, name, kind, **vals: cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind, **vals})
        cls.cost, cls.tax_owed = account('697001', 'Beban Hak Akhir Uji', 'expense'), account('297001', 'Utang PPh Hak Akhir Uji', 'liability_current')
        cls.rules.write({'severance_account_id': cls.cost.id, 'severance_tax_account_id': cls.tax_owed.id, 'severance_user_id': cls.accountant.id})
        cls.rules.annual_type_id = cls.env['hr.work.entry.type'].create({'name': 'Cuti Tahunan Uji', 'code': 'CTU', 'count_as': 'absence', 'requires_allocation': True, 'request_unit': 'day'})
        cls.permanent, cls.contract = cls.env.ref('clickerp_hcm.employee_type_pkwtt'), cls.env.ref('clickerp_hcm.employee_type_pkwt')
        cls.set = cls.env['hcm.severance.rule'].search([('company_id', 'in', (False, cls.company.id))], order='date_from desc', limit=1)

    def reason(self, article, rules=None):
        return (rules or self.set).reason_ids.filtered(lambda r: r.article == article)

    def leave(self, wage=8000000, start=date(2019, 4, 1), last=LAST, kind=None, article='43 (2)', **vals):
        """Karyawan dengan Keluar Kerja, lalu Hak Akhirnya."""
        person = self._employee('Rini Hakuji', wage=wage, start=start, employee_type_id=(kind or self.permanent).id)
        going = self.env['hcm.offboarding'].with_user(self.hr_user).create({'employee_id': person.id, 'last_day': last, 'notice_date': min(last, date(2026, 6, 1)), 'reason_id': self.env.ref('hr.departure_fired').id})
        right = self.env['hcm.severance'].with_user(self.hr_user).browse(going.action_severance()['res_id'])
        right.write({'leave_days': 0, **({'reason_id': self.reason(article).id} if right.kind == 'permanent' else {}), **vals})
        return right

    def approve(self, right):
        right.action_submit()
        right.sudo().approval_request_id.with_user(self.hr_boss_user).action_approve()
        return right
