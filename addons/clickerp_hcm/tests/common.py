import base64
import os
from datetime import date
from unittest.mock import patch

from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase

KEY_1 = 'v1:' + base64.b64encode(b'1' * 32).decode()
KEY_2 = 'v2:' + base64.b64encode(b'2' * 32).decode()
NIK = '3170000101900001'        # nomor karangan


class HcmCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, mail_create_nolog=True, mail_notify_force_send=False))
        cls.company = cls.env.company
        cls.policy = cls.env['hcm.policy']._for(cls.company)
        cls.hr_user = new_test_user(cls.env, 'hcm_staf', groups='base.group_user,hr.group_hr_user')
        cls.hr_manager = new_test_user(cls.env, 'hcm_manajer', groups='base.group_user,hr.group_hr_manager')
        cls.finance = new_test_user(cls.env, 'hcm_keuangan', groups='base.group_user,account.group_account_manager')
        cls.staff_user = new_test_user(cls.env, 'hcm_karyawan', groups='base.group_user')
        cls.boss_user = new_test_user(cls.env, 'hcm_atasan', groups='base.group_user')
        cls.other_user = new_test_user(cls.env, 'hcm_orang_lain', groups='base.group_user')
        Employee = cls.env['hr.employee'].with_context(hcm_no_onboarding=True)
        cls.boss = Employee.create({'name': 'Atasan Uji', 'user_id': cls.boss_user.id, 'contract_date_start': date(2020, 1, 1)})
        cls.staff = Employee.create({'name': 'Karyawan Uji', 'user_id': cls.staff_user.id, 'parent_id': cls.boss.id, 'identification_id': NIK, 'private_phone': '081200001234',
                                     'private_email': 'pribadi@contoh.test', 'contract_date_start': date(2024, 1, 1)})
        cls.other = Employee.create({'name': 'Orang Lain Uji', 'user_id': cls.other_user.id})

    def today(self, company=None):
        """Hari menurut jam perusahaan; antara 00.00 dan 07.00 WIB berbeda dari hari UTC."""
        return self.env['hcm.reminder']._today(company or self.company)

    def keys(self, *keys):
        patcher = patch.dict(os.environ, {'HCM_ENCRYPTION_KEY': ','.join(keys)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def column(self, record, name):
        record.flush_recordset()
        self.env.cr.execute(f'SELECT {name} FROM {record._table} WHERE id = %s', [record.id])       # nama dari tes sendiri
        return self.env.cr.fetchone()[0]
