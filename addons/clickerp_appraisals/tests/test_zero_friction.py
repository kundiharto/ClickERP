from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals', 'zf1')
class TestTemplateChoice(TransactionCase):
    def test_department_template_wins(self):
        dep = self.env['hr.department'].create({'name': 'Dep ZF'})
        T = self.env['hr.appraisal.template']
        base = T.search([], limit=1)
        base.copy({'name': 'Umum ZF', 'department_id': False})
        special = base.copy({'name': 'Khusus ZF', 'department_id': dep.id})
        emp = self.env['hr.employee'].create({'name': 'Pegawai ZF', 'department_id': dep.id})
        self.assertEqual(self.env['hr.appraisal'].create({'employee_id': emp.id, 'date_close': '2035-01-01'}).template_id, special)
