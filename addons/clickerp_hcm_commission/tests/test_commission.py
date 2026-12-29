from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_sales_marketing_report.tests.common import SalesReportCommon


class CommissionCase(SalesReportCommon):
    """Tarif 2% sampai 1.000, sesudahnya 5%. Periode yang diuji Juni 2026."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids += cls.env.ref('hr.group_hr_manager') | cls.env.ref('clickerp_payroll.group_payroll_manager')
        cls.kind_id = cls.env.ref('clickerp_payroll_id.structure_type_id_employee')
        cls.employee = cls._employee('Ani', cls.ani)
        cls.mate = cls._employee('Budi', cls.budi)
        cls.tech = cls._employee('Teknisi', cls.person('teknisi_uji', 'base.group_user'))
        cls.clerk = cls.person('gaji_uji', 'clickerp_payroll.group_payroll_user')
        cls.head = cls.person('kepala_uji', 'base.group_user')
        cls.finance = cls.person('keuangan_uji', 'account.group_account_manager')
        cls.rules = cls.env['hcm.policy']._for(cls.company)
        cls.rules.write({'commission_group_ids': [Command.clear()], 'commission_user_ids': [Command.set((cls.head | cls.clerk).ids)]})
        cls.plan = cls._plan()

    @classmethod
    def _employee(cls, name, user):
        return cls.env['hr.employee'].create({'name': name, 'user_id': user.id, 'company_id': cls.company.id, 'contract_date_start': date(2025, 1, 1), 'wage': 5000000, 'structure_type_id': cls.kind_id.id})

    @classmethod
    def _plan(cls, people=None, tiers=((0, 2), (1000, 5)), **vals):
        return cls.env['hcm.commission.plan'].create({'name': 'Uji', 'company_id': cls.company.id, 'date_from': '2026-01-01', 'employee_ids': [Command.set((people or cls.employee | cls.mate).ids)],
                                                      'tier_ids': [Command.create({'amount_from': start, 'rate': rate}) for start, rate in tiers], **vals})

    def period(self, month=date(2026, 6, 1)):
        found = self.env['hcm.commission.period'].search([('company_id', '=', self.company.id), ('date_from', '=', month)])
        if found:
            found.action_compute()
        return found or self.env['hcm.commission.period'].create({'company_id': self.company.id, 'date_from': month})

    def lock(self, period):
        period.with_user(self.clerk).action_submit()
        period.with_user(self.head).action_lock()
        return period

    def slip(self):
        return self.env['hr.payslip'].sudo().create({'employee_id': self.employee.id, 'date_from': '2026-07-01', 'date_to': '2026-07-31', 'struct_id': self.kind_id.sudo().default_struct_id.id, 'company_id': self.company.id})

    def sum(self, period, employee=None, kind='earned'):
        return sum(period.entry_ids.filtered(lambda e: e.employee_id == (employee or self.employee) and e.entry_type == kind).mapped('amount'))


@tagged('post_install', '-at_install')
class TestCommission(CommissionCase):

    # ------------------------------------------------------------------ dasar
    def test_new_month_from_the_form(self):
        """Formulir mengirim juga tanggal yang sudah terisi sendiri; akhir bulannya harus tetap terhitung."""
        self.pay(self.bill(self.sell(date(2026, 6, 2))))
        form = Form(self.env['hcm.commission.period'].with_company(self.company))
        form.date_from = date(2026, 6, 1)
        period = form.save()
        self.assertEqual((period.date_to, period.pay_date), (date(2026, 6, 30), date(2026, 7, 1)))
        self.assertTrue(period.computed_at and period.entry_ids)

    def test_only_collected_money_counts(self):
        self.quote()                                                                  # penawaran
        self.sell(date(2026, 6, 2))                                                   # pesanan
        self.bill(self.sell(date(2026, 6, 3)))                                        # piutang
        partial = self.bill(self.sell(date(2026, 6, 4)))
        self.pay(partial, amount=400)                                                 # baru sebagian
        self.assertFalse(self.period().entry_ids)
        self.full()
        period = self.period()
        self.assertEqual((len(period.entry_ids), period.entry_ids.base, period.entry_ids.amount), (1, 1000, 20))
        self.pay(partial, day=date(2026, 7, 3))
        self.assertEqual(len(self.period().entry_ids), 1)                              # lunas bulan Juli
        self.assertEqual(self.period().entry_ids.plan_id, self.plan)

    def test_tiers(self):
        for day in (1, 5, 10):
            self.full(date(2026, 6, day))
        period = self.period()
        self.assertEqual(self.sum(period), 1000 * .02 + 2000 * .05)
        self.plan.tier_mode = 'flat'
        self.assertEqual(self.sum(self.period()), 3000 * .05)

    def test_tier_limit_follows_the_days_worked(self):
        self.full(date(2026, 6, 16))
        self.employee.version_id.contract_date_start = date(2026, 6, 16)
        self.employee.invalidate_recordset()
        self.assertEqual(self.sum(self.period()), 500 * .02 + 500 * .05)
        self.plan.prorate = False
        self.assertEqual(self.sum(self.period()), 20)

    def test_hunter_and_farmer(self):
        self.plan.active = False
        hunter = self._plan(tiers=((0, 10),), kind='hunter')
        farmer = self._plan(tiers=((0, 1),), kind='farmer')
        old = self.full(date(2025, 3, 1))
        self.assertTrue(old)
        self.full(date(2026, 6, 5))
        self.full(date(2026, 6, 6), partner=self.pabrik)
        rows = {e.source_invoice_id.partner_id: e for e in self.period().entry_ids}
        self.assertEqual((rows[self.toko].plan_id, rows[self.toko].amount), (farmer, 10))
        self.assertEqual((rows[self.pabrik].plan_id, rows[self.pabrik].amount), (hunter, 100))

    # ------------------------------------------------------------------ pembagian
    def test_split(self):
        self._plan(self.tech, tiers=((0, 1),), kind='support')
        invoice = self.full().invoice_ids
        split = self.env['hcm.commission.split'].with_user(self.clerk).create({'invoice_id': invoice.id, 'line_ids': [Command.create({'employee_id': self.employee.id, 'percent': 60}), Command.create({'employee_id': self.mate.id, 'percent': 30}), Command.create({'employee_id': self.tech.id, 'percent': 10})]})
        period = self.period()
        self.assertEqual([self.sum(period, e) for e in (self.employee, self.mate, self.tech)], [12, 6, 1])
        with self.assertRaises(ValidationError):
            split.line_ids[0].percent = 50
            split._check_total()
        split.line_ids[0].percent = 60
        self.lock(period)
        with self.assertRaisesRegex(UserError, 'terkunci'):
            split.line_ids = [Command.update(split.line_ids[0].id, {'percent': 50}), Command.update(split.line_ids[1].id, {'percent': 40})]
        with self.assertRaises(UserError):
            split.line_ids[0].percent = 10
        with self.assertRaises(UserError):
            split.unlink()

    def test_a_leaver_keeps_the_commission_of_the_sale(self):
        invoice = self.full().invoice_ids
        invoice._keep_seller()
        invoice.invoice_user_id = self.budi       # dialihkan karena Ani keluar
        period = self.period()
        self.assertEqual((self.sum(period), self.sum(period, self.mate)), (20, 0))
        with Form(self.env['hcm.commission.split']) as form:
            form.invoice_id = invoice
        self.assertEqual(form.record.line_ids.employee_id, self.employee)

    def test_split_starts_with_the_seller(self):
        invoice = self.full().invoice_ids
        with Form(self.env['hcm.commission.split']) as form:
            form.invoice_id = invoice
        self.assertEqual(form.record.line_ids.employee_id, self.employee)

    # ------------------------------------------------------------------ retur
    def test_return_after_the_lock_takes_it_back_once(self):
        invoice = self.full().invoice_ids
        june = self.lock(self.period())
        note = invoice._reverse_moves([{'invoice_date': date(2026, 7, 5), 'date': date(2026, 7, 5)}])
        note.invoice_line_ids.quantity = 0.25
        note.action_post()
        self.full(date(2026, 7, 6))
        july = self.period(date(2026, 7, 1))
        self.assertEqual((self.sum(july), self.sum(july, kind='clawback')), (20, -5))
        self.assertEqual(july.statement_ids.payable, 15)
        self.lock(july)
        august = self.period(date(2026, 8, 1))
        self.assertFalse(august.entry_ids)
        self.assertEqual(self.sum(june), 20)

    def test_return_in_the_same_month_only_reduces_the_base(self):
        invoice = self.full().invoice_ids
        note = invoice._reverse_moves([{'invoice_date': date(2026, 6, 20), 'date': date(2026, 6, 20)}])
        note.invoice_line_ids.quantity = 0.5
        note.action_post()
        june = self.lock(self.period())
        self.assertEqual((june.entry_ids.base, june.entry_ids.amount), (500, 10))
        self.assertFalse(self.period(date(2026, 7, 1)).entry_ids)

    def test_debt_is_carried_not_cut_from_wages(self):
        invoice = self.full().invoice_ids
        self.lock(self.period())
        invoice._reverse_moves([{'invoice_date': date(2026, 7, 5), 'date': date(2026, 7, 5)}]).action_post()
        july = self.lock(self.period(date(2026, 7, 1)))
        self.assertEqual((july.statement_ids.payable, july.statement_ids.carried_out), (0, -20))
        self.assertFalse(july.statement_ids.sudo().attachment_id)
        self.full(date(2026, 8, 3))
        self.full(date(2026, 8, 4))
        august = self.period(date(2026, 8, 1))
        self.assertEqual((august.statement_ids.carried_in, august.statement_ids.payable), (-20, 50))

    def test_payment_taken_back(self):
        order = self.full()
        self.lock(self.period())
        order.invoice_ids.line_ids.remove_move_reconcile()
        july = self.period(date(2026, 7, 1))
        self.assertEqual(self.sum(july, kind='adjustment'), -20)

    # ------------------------------------------------------------------ margin
    def test_margin_needs_a_real_cost(self):
        self.plan.basis = 'margin'
        unknown = self.make_item('Tanpa Modal Uji', 500)
        self.full(date(2026, 6, 2), lines=[(unknown, 1, 500)])
        order = self.full(date(2026, 6, 3))
        period = self.period()
        rows = {e.source_invoice_id: e for e in period.entry_ids}
        missing, guess = rows[(period.entry_ids.source_invoice_id - order.invoice_ids)], rows[order.invoice_ids]
        self.assertEqual((missing.cost_status, missing.amount), ('unavailable', 0))
        self.assertEqual((guess.cost_status, guess.base), ('estimated', 400))
        self.assertEqual(period.held_count, 2)
        with self.assertRaisesRegex(UserError, 'perkiraan'):
            period.with_user(self.clerk).action_submit()
        with self.assertRaisesRegex(UserError, 'Manajer Keuangan'):
            guess.with_user(self.clerk).action_confirm_cost()
        with self.assertRaisesRegex(UserError, 'Isi dulu'):
            missing.with_user(self.finance).action_confirm_cost()
        missing.with_user(self.finance).confirmed_base = 100
        (missing | guess).with_user(self.finance).action_confirm_cost()
        self.assertEqual((missing.base, missing.amount, guess.amount, period.held_count), (100, 2, 8, 0))
        period.action_compute()
        self.assertEqual((missing.base, missing.cost_status), (100, 'confirmed'))
        self.lock(period)

    # ------------------------------------------------------------------ siklus
    def test_two_people_and_nobody_approves_their_own(self):
        self.full()
        self.rules.commission_user_ids = self.clerk | self.ani | self.head
        period = self.period()
        period.with_user(self.clerk).action_submit()
        self.assertEqual(period.approver_ids, self.head)
        for user in (self.clerk, self.ani):
            with self.assertRaises((UserError, AccessError)):
                period.with_user(user).action_lock()
        with self.assertRaises((UserError, AccessError)):
            period.with_user(self.clerk).state = 'locked'
        period.with_user(self.head).action_lock()
        self.assertEqual((period.state, period.approved_by_id), ('locked', self.head))
        for change in (period.action_compute, lambda: period.entry_ids[0].write({'amount': 1}), lambda: period.entry_ids.unlink(), period.unlink):
            with self.assertRaises(UserError):
                change()

    def test_locked_amount_enters_the_payslip_once(self):
        self.full()
        period = self.lock(self.period())
        extra = period.statement_ids.sudo().attachment_id
        self.assertEqual((extra.amount, extra.date_start, extra.employee_id), (20, date(2026, 7, 1), self.employee))
        with self.assertRaises(UserError):
            extra.with_user(self.clerk).amount = 900
        with self.assertRaises(UserError):
            extra.with_user(self.clerk).unlink()
        slip = self.slip()
        slip.action_compute_sheet()
        self.assertEqual(slip.line_ids.filtered(lambda l: l.code == 'COMMISSION').total, 20)
        slip.action_find()
        self.assertFalse(slip.finding_ids.filtered(lambda f: f.code.startswith('commission')))

    def test_payslip_mentions_open_commission(self):
        self.full()
        self.period()
        slip = self.slip()
        rule = slip.struct_id.rule_ids.filtered(lambda r: r.code == 'COMMISSION')
        slip.input_line_ids = [Command.create({'salary_rule_id': rule.id, 'amount': 50})]
        slip.action_compute_sheet()
        slip.action_find()
        self.assertLessEqual({'commission_open', 'commission_loose'}, set(slip.finding_ids.mapped('code')))

    def test_manual_adjustment(self):
        self.full()
        period = self.period()
        Entry = self.env['hcm.commission.entry'].with_user(self.clerk)
        with self.assertRaisesRegex(UserError, 'keterangan'):
            Entry.create({'period_id': period.id, 'employee_id': self.employee.id, 'amount': 30})
        row = Entry.create({'period_id': period.id, 'employee_id': self.employee.id, 'amount': 30, 'note': 'Kurang bulan lalu', 'entry_type': 'earned', 'base': 9})
        self.assertEqual((row.entry_type, row.base, period.statement_ids.payable), ('adjustment', 0, 50))
        with self.assertRaises(UserError):
            period.entry_ids.filtered(lambda e: e.entry_type == 'earned').with_user(self.clerk).amount = 99
        period.action_compute()
        self.assertEqual(period.statement_ids.payable, 50)

    def test_months_are_finished_in_order(self):
        self.full()
        self.period()
        with self.assertRaisesRegex(UserError, 'Selesaikan dulu'):
            self.period(date(2026, 7, 1))

    def test_used_plan_keeps_its_rules(self):
        self.full()
        period = self.lock(self.period())
        with self.assertRaisesRegex(UserError, 'skema baru'):
            self.plan.basis = 'margin'
        self.plan.date_to = date(2026, 6, 30)
        self.assertEqual(period.entry_ids.snapshot['plan']['tiers'], [[0, 2], [1000, 5]])

    def test_each_sees_their_own(self):
        self.full()
        self.full(date(2026, 6, 11), user=self.budi)
        period = self.period()
        mine = period.statement_ids.filtered(lambda s: s.employee_id == self.employee)
        with self.assertRaises(AccessError):
            mine.with_user(self.ani).read(['payable'])
        self.lock(period)
        self.assertEqual(mine.with_user(self.ani).payable, 20)
        self.assertEqual(self.env['hcm.commission.statement'].with_user(self.ani).search([]), mine)
        self.assertEqual(self.env['hcm.commission.entry'].with_user(self.ani).search([]).employee_id, self.employee)
        with self.assertRaises(AccessError):
            period.with_user(self.budi).read(['total'])

    def test_prepared_every_month(self):
        self.full()
        with self.subTest('sekali saja'):
            from freezegun import freeze_time
            with freeze_time('2026-07-10'):
                Period = self.env['hcm.commission.period']
                Period._cron_prepare()
                Period._cron_prepare()
            found = Period.search([('company_id', '=', self.company.id)])
            self.assertEqual((len(found), found.date_from), (1, date(2026, 6, 1)))

    def test_seller_without_employee_is_named(self):
        self.full(user=self.leader)
        gap = self.period().gap_ids
        self.assertEqual((gap.user_id, gap.reason), (self.leader, 'no_employee'))
        self.assertIn('INV', gap.invoice_refs)
