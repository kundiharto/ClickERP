from odoo.addons.clickerp_ai.models.ai_tools import SECRET_FIELDS, WRITE_DENIED_MODELS
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .common import MoneyCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestAccess(MoneyCommon):

    def _ask(self, case, user):
        wizard = case.env['clickerp.fund.note'].browse(case.action_ask()['res_id'])
        wizard.user_id = user
        wizard.action_confirm()

    def test_sales_sees_only_what_they_are_asked(self):
        asked, hidden = self._case(self._in(1000, 'DITANYA', account_number='12121')), self._case(self._in(2000, 'LAIN'))
        mine = self.Case.with_user(self.seller)
        self.assertFalse(mine.search([('id', 'in', (asked | hidden).ids)]))
        self._ask(asked, self.seller)
        self.assertEqual(mine.search([('id', 'in', (asked | hidden).ids)]), asked)
        shown = mine.browse(asked.id)
        self.assertEqual(shown.read(['label', 'amount'])[0]['label'], 'DITANYA')
        for secret in ('sender_account', 'statement_line_id', 'candidate_html', 'bank_ref'):
            with self.assertRaises(AccessError):
                shown.read([secret])
        arch = mine.get_view(view_type='form')['arch']
        self.assertNotIn('sender_account', arch)
        self.assertNotIn('action_owner', arch)
        for call in (shown.action_investigate, shown.action_match_best, shown.action_owner, shown.action_park):
            with self.assertRaises(AccessError):
                call()
        with self.assertRaises(AccessError):
            shown.write({'deadline': False})

    def test_readonly_finance_cannot_act(self):
        reader = new_test_user(self.env, 'dana_baca', 'base.group_user,account.group_account_readonly')
        case = self._case(self._in(1000, 'A')).with_user(reader)
        self.assertTrue(case.read(['sender_account', 'state', 'candidate_html']))
        for call in (case.action_investigate, case.action_owner, case.action_refresh, self.Case.with_user(reader).action_collect, self._in(5, 'B').with_user(reader).action_money_case):
            with self.assertRaises(AccessError):
                call()

    def test_decisions_only_through_buttons(self):
        case = self._case(self._in(1000, 'A'))
        for values in ({'partner_id': self.andal.id}, {'work_state': 'disputed'}, {'state': 'closed'}, {'level': 'exact'}, {'answer': 'yes'}, {'statement_line_id': self._in(9, 'Z').id}):
            with self.assertRaisesRegex(UserError, 'lewat tombolnya'):
                case.write(values)
        with self.assertRaises(AccessError):
            self.Case.with_user(self.staff).create({'statement_line_id': self._in(8, 'Y').id})
        with self.assertRaises(AccessError):
            case.unlink()

    def test_other_company_is_invisible(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Dana Lain'})
        case = self._case(self._in(1000, 'A'))
        stranger = new_test_user(self.env, 'dana_lain', 'base.group_user,account.group_account_user,account.group_account_manager', company_id=other.id, company_ids=[(6, 0, other.ids)])
        self.assertFalse(self.Case.with_user(stranger).search([('id', '=', case.id)]))
        self.assertFalse(self.Event.with_user(stranger).search([('company_id', '=', self.company.id)]))
        with self.assertRaises(AccessError):
            case.with_user(stranger).with_company(other).read(['amount'])
        wizard = case.env['clickerp.fund.note'].browse(case.action_ask()['res_id'])
        wizard.user_id = stranger
        with self.assertRaisesRegex(UserError, 'akses ke perusahaan'):
            wizard.action_confirm()

    def test_only_the_asked_person_answers(self):
        case = self._case(self._in(1000, 'A'))
        self._ask(case, self.seller)
        answer = self.env['clickerp.fund.answer'].with_user(self.other).create({'case_id': case.id, 'partner_id': self.andal.id})
        with self.assertRaisesRegex(UserError, 'dijawab atau dialihkan'):
            answer.action_known()

    def test_setup_is_for_the_manager(self):
        Setup = self.env['clickerp.money.setup']
        with self.assertRaises(AccessError):
            Setup.with_user(self.staff).create({})
        setup = Setup.browse(Setup.with_user(self.manager).action_open()['res_id']).with_user(self.manager)
        self.assertEqual((setup.money_deposit_account_id, setup.money_deadline_days), (self.deposit, 3))
        setup.write({'money_deadline_days': 5, 'money_user_id': self.staff.id})
        setup.action_save()
        self.assertEqual((self.company.money_deadline_days, self.company.money_user_id), (5, self.staff))
        self.assertEqual(self.Event.search([], limit=1).action, 'setup')
        self.assertEqual(self._case(self._in(1000, 'A')).user_id, self.staff)
        self.assertIn('Akun titipan dipilih', setup.checks_html)

    def test_ai_cannot_decide_or_see_accounts(self):
        self.assertTrue({'clickerp.fund.case', 'clickerp.money.event'} <= WRITE_DENIED_MODELS)
        self.assertTrue({'sender_account', 'transaction_details'} <= SECRET_FIELDS)
