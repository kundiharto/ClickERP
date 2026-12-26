from datetime import date

from odoo.tests import new_test_user

from odoo.addons.clickerp_payroll_policy.tests.common import PolicyCase

JUNE, JULY = (date(2025, 6, 1), date(2025, 6, 30)), (date(2025, 7, 1), date(2025, 7, 31))


class PayCase(PolicyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rules = cls.env['hcm.policy']._for(cls.company)
        cls.maker = new_test_user(cls.env, 'penyiap_uji', groups='clickerp_payroll.group_payroll_manager')
        cls.checker = new_test_user(cls.env, 'pemeriksa_uji', groups='base.group_user')
        cls.locker = new_test_user(cls.env, 'pengunci_uji', groups='base.group_user')
        nobody = {f'{name}_group_ids': [(5,)] for name in ('pay', 'verify', 'advance')}
        cls.rules.write({**nobody, 'pay_user_ids': [(6, 0, (cls.maker | cls.checker | cls.locker).ids)], 'verify_user_ids': [(6, 0, cls.checker.ids)], 'advance_user_ids': [(6, 0, cls.checker.ids)],
                         'pay_control': True, 'pay_lock': 'approve', 'verify_rule': 'block'})
        cls._verify_all()

    @classmethod
    def _verify_all(cls):
        cls.env['hr.rule.parameter.value'].sudo().search([]).write({'source_reference': 'Uji', 'verified_at': '2025-01-01 00:00:00'})

    def _codes(self, slip, state='open'):
        slip.action_find()
        return set(slip.finding_ids.filtered(lambda f: f.state == state).mapped('code'))

    def _lock_slip(self, slip):
        slip.with_user(self.maker).action_send_review()
        slip.with_user(self.checker).action_approve_pay()
        return slip
