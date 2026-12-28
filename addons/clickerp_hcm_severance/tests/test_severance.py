from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import LAST, SeveranceCase

# Pasal PP 35/2021 → (pengali pesangon, pengali penghargaan masa kerja, uang pisah)
FACTORS = {
    '41': (1, 1, False), '42 (1)': (1, 1, False), '42 (2)': (0.5, 1, False), '43 (1)': (0.5, 1, False), '43 (2)': (1, 1, False), '44 (1)': (0.5, 1, False), '44 (2)': (1, 1, False),
    '45 (1)': (0.5, 1, False), '45 (2)': (0.75, 1, False), '46 (1)': (0.5, 1, False), '46 (2)': (1, 1, False), '47': (0.5, 1, False), '48': (1, 1, False), '49': (0, 0, True),
    '50': (0, 0, True), '51': (0, 0, True), '52 (1)': (0.5, 1, False), '52 (2)': (0, 0, True), '54 (1)': (0, 0, True), '54 (2)': (0, 1, False), '55': (2, 1, False),
    '56': (1.75, 1, False), '57': (2, 1, False)}


@tagged('post_install', '-at_install')
class TestSeverance(SeveranceCase):

    # ------------------------------------------------------------------ peraturan
    def test_factors_match_the_regulation(self):
        found = {r.article: (r.severance_factor, r.service_factor, r.parting) for r in self.set.reason_ids}
        self.assertEqual(found, FACTORS)

    def test_months_match_the_regulation(self):
        severance = [self.set._months('severance', years) for years in range(0, 10)]
        self.assertEqual(severance, [1, 2, 3, 4, 5, 6, 7, 8, 9, 9])
        service = {years: self.set._months('service', years) for years in (0, 2, 3, 5, 6, 9, 12, 15, 18, 21, 23, 24, 40)}
        self.assertEqual(service, {0: 0, 2: 0, 3: 2, 5: 2, 6: 3, 9: 4, 12: 5, 15: 6, 18: 7, 21: 8, 23: 8, 24: 10, 40: 10})

    def test_tax_brackets(self):
        self.assertEqual([self.set._tax(amount) for amount in (0, 50e6, 50e6 + 100, 100e6, 500e6, 600e6)], [0, 0, 5, 2.5e6, 62.5e6, 87.5e6])

    # ------------------------------------------------------------------ hitungan
    def test_example_from_leaving_to_net(self):
        right = self.leave()
        self.assertEqual((right.wage, right.years), (8000000, 7))
        self.assertIn('7 tahun 3 bulan', right.service_label)
        self.assertEqual((right.severance_amount, right.service_amount), (64000000, 24000000))
        self.assertEqual((right.gross, right.tax, right.net), (88000000, 1900000, 86100000))

    def test_last_day_counts_as_worked(self):
        """1 Juli 2019 sampai 30 Juni 2026 tepat tujuh tahun. Sehari kurang masih enam tahun."""
        self.assertEqual(self.leave(start=date(2019, 7, 1)).severance_amount, 8 * 8000000)
        self.assertEqual(self.leave(start=date(2019, 7, 2)).severance_amount, 7 * 8000000)

    def test_pension_and_death_multiply_the_severance_only(self):
        self.assertEqual((lambda r: (r.severance_amount, r.service_amount))(self.leave(article='56')), (8 * 1.75 * 8000000, 3 * 8000000))
        self.assertEqual((lambda r: (r.severance_amount, r.service_amount))(self.leave(article='57')), (8 * 2 * 8000000, 3 * 8000000))

    def test_resigning_gets_compensation_of_rights_and_parting_money(self):
        right = self.leave(article='50', leave_days=5, parting_amount=3000000, travel_amount=500000)
        self.assertEqual((right.severance_amount, right.service_amount), (0, 0))
        self.assertEqual(right.leave_amount, 1904762, 'dibulatkan ke rupiah penuh: 5 × 8.000.000 ÷ 21')
        self.assertEqual(right.gross, right.leave_amount + 3500000)
        right.reason_id = self.reason('43 (2)')
        self.assertEqual(right.parting_amount, 0, 'uang pisah hanya untuk alasan yang tidak mendapat pesangon')

    def test_six_day_week_divides_by_twenty_five(self):
        right = self.leave(article='50')
        right.employee_id.sudo().resource_calendar_id = self._calendar(6)
        right.action_recompute()
        right.leave_days = 5
        self.assertEqual(right.leave_amount, 5 * 8000000 / 25)

    def test_remaining_leave_is_filled_in(self):
        annual = self.rules.annual_type_id
        person = self._employee('Cuti', start=date(2024, 1, 1), employee_type_id=self.permanent.id)
        self.env['hr.leave.allocation'].create({'employee_id': person.id, 'work_entry_type_id': annual.id, 'number_of_days': 7, 'date_from': date(2026, 1, 1), 'state': 'confirm', 'name': 'Uji'}).action_approve()
        going = self.env['hcm.offboarding'].create({'employee_id': person.id, 'last_day': LAST, 'notice_date': date(2026, 6, 1)})
        self.assertEqual(self.env['hcm.severance'].browse(going.action_severance()['res_id']).leave_days, 7)

    def test_reason_already_given_is_not_asked_again(self):
        """Mengundurkan diri, pensiun, dan meninggal sudah jelas dari Keluar Kerja. "Dipecat" punya banyak pasal, jadi tetap dipilih."""
        for name, article in (('resigned', '50'), ('retired', '56'), ('dead', '57'), ('fired', False)):
            person = self._employee(f'Alasan {name}', start=date(2019, 4, 1), employee_type_id=self.permanent.id)
            going = self.env['hcm.offboarding'].create({'employee_id': person.id, 'last_day': LAST, 'notice_date': date(2026, 6, 1), 'reason_id': self.env.ref(f'hr.departure_{name}').id})
            self.assertEqual(self.env['hcm.severance'].browse(going.action_severance()['res_id']).article, article, name)

    def test_article_is_shown_beside_the_amount(self):
        right = self.leave()
        self.assertEqual((right.severance_basis, right.service_basis), ('8 bulan upah × 1, Pasal 43 (2)', '3 bulan upah × 1, Pasal 43 (2)'))

    def test_unknown_leave_balance_is_told(self):
        """Sisa cuti nol karena belum diatur tidak boleh terlihat seperti nol yang sungguhan."""
        self.assertNotIn('Sisa cuti', self.leave().warning)
        self.rules.annual_type_id = False
        self.assertIn('Sisa cuti', self.leave().warning)

    def test_contract_worker_gets_compensation(self):
        right = self.leave(start=date(2025, 10, 1), kind=self.contract)
        self.assertEqual((right.kind, right.severance_amount, right.service_amount), ('contract', 0, 0))
        self.assertEqual(right.compensation_amount, 8000000 * 9 / 12)
        self.assertEqual(right.tax, 0)
        self.assertIn('konsultan', right.warning)
        self.assertEqual(self.leave(start=date(2026, 6, 15), kind=self.contract).compensation_amount, 0, 'belum genap sebulan')
        self.assertEqual(self.leave(start=date(2024, 7, 1), kind=self.contract).compensation_amount, 16000000, 'lebih dari setahun tetap sebanding')

    def test_wage_can_be_corrected_with_a_reason(self):
        right = self.leave()
        right.wage = 9000000
        self.assertEqual(right.severance_amount, 72000000)
        self.assertIn('8.000.000', right.warning.replace(',', '.'))

    # ------------------------------------------------------------------ aturan bertanggal
    def test_new_rules_apply_from_their_date_only(self):
        old = self.leave()
        newer = self.set.copy({'date_from': date(2027, 1, 1), 'company_id': self.company.id})
        self.assertEqual(len(newer.reason_ids), len(FACTORS))
        self.reason('43 (2)', newer).severance_factor = 0.25
        late = self.leave(last=date(2027, 1, 31), article='43 (2)')
        self.assertEqual(late.rule_id, newer)
        late.reason_id = self.reason('43 (2)', newer)
        self.assertEqual(late.severance_amount, 8 * 0.25 * 8000000)
        self.assertEqual(old.severance_amount, 64000000)

    def test_approved_result_does_not_follow_later_changes(self):
        right = self.approve(self.leave())
        self.reason('43 (2)').severance_factor = 0.1
        self.set.tax_ids.rate = 50
        right.employee_id.sudo().version_id.wage = 1
        self.env.invalidate_all()
        self.assertEqual((right.wage, right.gross, right.tax), (8000000, 88000000, 1900000))
        with self.assertRaises(UserError):
            right.wage = 1

    # ------------------------------------------------------------------ keputusan dan tagihan
    def test_second_person_decides_then_finance_gets_the_bill(self):
        right = self.leave()
        right.action_submit()
        request = right.sudo().approval_request_id
        self.assertEqual((right.state, request.approver_ids.user_id), ('waiting', self.hr_boss_user))
        self.assertFalse(right.bill_id)
        request.with_user(self.hr_boss_user).action_approve()
        bill = right.sudo().bill_id
        self.assertEqual((right.state, bill.state, bill.move_type, bill.amount_total), ('approved', 'draft', 'in_receipt', 86100000))
        self.assertEqual(bill.partner_id, right.sudo().employee_id.work_contact_id)
        self.assertEqual({(l.account_id, l.balance) for l in bill.invoice_line_ids}, {(self.cost, 64000000), (self.cost, 24000000), (self.tax_owed, -1900000)})
        self.assertEqual(bill.activity_ids.user_id, self.accountant)

    def test_refused_can_be_corrected_and_sent_again(self):
        right = self.leave()
        right.action_submit()
        right.sudo().approval_request_id.with_user(self.hr_boss_user).action_refuse('Alasannya keliru')
        self.assertEqual(right.state, 'draft')
        self.assertFalse(right.bill_id)
        right.reason_id = self.reason('43 (1)')
        self.approve(right)
        self.assertEqual(right.severance_amount, 32000000)

    def test_without_a_superior_the_manager_decides_and_it_is_marked(self):
        self.hr_staff.parent_id = False
        right = self.leave()
        right.action_submit()
        self.assertEqual(right.sudo().approval_request_id.approver_ids.user_id, self.hr_user)
        self.assertTrue(right.self_decided)

    def test_missing_account_is_told_before_asking(self):
        self.rules.write({'severance_account_id': False})
        right = self.leave()
        with self.assertRaisesRegex(UserError, 'Kebijakan SDM'):
            right.action_submit()
        self.assertEqual(right.state, 'draft')

    def test_changed_last_day_must_be_recalculated(self):
        right = self.leave()
        right.offboarding_id.write({'notice_date': date(2026, 3, 1), 'last_day': date(2026, 3, 31)})
        self.assertIn('31/03/2026', right.warning)
        with self.assertRaisesRegex(UserError, 'Hitung Ulang'):
            right.action_submit()
        right.action_recompute()
        self.assertEqual((right.last_day, right.years, right.severance_amount), (date(2026, 3, 31), 7, 64000000))
        self.assertNotIn('31/03/2026', right.warning)

    def test_reason_is_required_for_permanent_employees(self):
        right = self.leave()
        right.reason_id = False
        with self.assertRaisesRegex(UserError, 'alasan'):
            right.action_submit()

    def test_cancelling_the_leaving_cancels_the_rights(self):
        right = self.approve(self.leave())
        bill = right.sudo().bill_id
        right.offboarding_id.action_cancel()
        self.assertEqual((right.state, bill.state), ('cancelled', 'cancel'))
        paid = self.approve(self.leave())
        paid.sudo().bill_id.with_user(self.accountant).action_post()
        with self.assertRaisesRegex(UserError, 'tagihan'):
            paid.offboarding_id.action_cancel()

    def test_cancelled_request_opens_the_calculation_again(self):
        right = self.leave()
        right.action_submit()
        right.sudo().approval_request_id.with_user(self.hr_user).action_cancel()
        self.assertEqual(right.state, 'draft')
        right.leave_days = 3
        self.approve(right)
        self.assertEqual(right.state, 'approved')

    def test_old_requests_cannot_be_revived(self):
        right = self.leave()
        right.action_submit()
        request = right.sudo().approval_request_id
        request.with_user(self.hr_boss_user).action_refuse('Keliru')
        for action in ('action_withdraw', 'action_draft'):
            with self.assertRaisesRegex(UserError, 'Hak Akhir'):
                getattr(request.with_user(self.hr_boss_user), action)()
        self.approve(right)
        with self.assertRaisesRegex(UserError, 'Keluar Kerja'):
            right.sudo().approval_request_id.with_user(self.hr_user).action_cancel()

    def test_decider_reads_everything_in_the_request(self):
        """Atasan belum tentu berhak membuka data gaji, jadi permintaannya sendiri harus cukup."""
        right = self.leave()
        right.action_submit()
        request = right.sudo().approval_request_id.with_user(self.hr_boss_user)
        for text in ('Rini', '7 tahun 3 bulan', '64.000.000', '86.100.000', 'Pasal 43', 'belum diperiksa konsultan'):
            self.assertIn(text, str(request.reason).replace(',', '.'))
        with self.assertRaisesRegex(UserError, 'sudah tertulis'):
            request.action_open_linked()

    def test_nobody_can_force_it(self):
        right = self.leave()
        right.action_submit()
        officer = new_test_user(self.env, 'petugas_setuju_hak', groups='clickerp_approvals.group_approval_manager')
        with self.assertRaisesRegex(UserError, 'dipaksa|paksa'):
            right.sudo().approval_request_id.with_user(officer).action_force_approve()

    def test_another_hr_manager_can_cancel_while_waiting(self):
        right = self.leave()
        right.action_submit()
        other = new_test_user(self.env, 'sdm_lain_hak', groups='hr.group_hr_manager,clickerp_payroll.group_payroll_manager')
        right.offboarding_id.with_user(other).action_cancel()
        self.assertEqual((right.state, right.sudo().approval_request_id.state), ('cancelled', 'cancel'))

    def test_one_calculation_per_leaving(self):
        right = self.leave()
        self.assertEqual(right.offboarding_id.action_severance()['res_id'], right.id)

    # ------------------------------------------------------------------ kerahasiaan
    def test_amounts_are_only_for_payroll_and_the_decider(self):
        right = self.leave()
        clerk = new_test_user(self.env, 'staf_sdm_hak', groups='hr.group_hr_user')
        for user in (clerk, self.staff_user, self.accountant):
            with self.assertRaises(AccessError):
                right.with_user(user).read(['gross'])
        self.assertFalse(right.offboarding_id.with_user(clerk).can_see_severance)
        self.assertTrue(right.offboarding_id.with_user(self.hr_user).can_see_severance)

    def test_printed_breakdown(self):
        right = self.approve(self.leave(leave_days=2))
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_hcm_severance.report_severance', right.ids)[0].decode()
        for text in ('Rini', '7 tahun 3 bulan', 'Pasal 43', '64.000.000', '24.000.000'):
            self.assertIn(text, html.replace(',', '.'))
