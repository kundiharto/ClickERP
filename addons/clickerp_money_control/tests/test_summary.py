from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from .refund_common import PaymentCommon


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestSummary(PaymentCommon):

    def _page(self, viewer=None, **filters):
        return self.env['clickerp.money.summary'].with_user(viewer or self.manager).get_page({'period': 'all', **filters})

    def _cards(self, *args, **filters):
        return {card['code']: card for section in self._page(*args, **filters)['sections'] for card in section['cards']}

    def _records(self, card, user=None):
        window = card['action']
        return self.env[window['res_model']].with_user(user or self.manager).with_context(**window.get('context', {})).search(window['domain'])

    def _scene(self):
        """Dana belum dikenal, kelebihan bayar, satu ditinjau, satu dibayar, satu selesai."""
        self._case(self._in(77_000, 'TIDAK DIKENAL', day=self.today))
        self._credit(self.bintang, 15_000)
        self._review(self._credit(self.andal, 20_000, label='SATU'))
        self._paid(self._credit(self.andal, 30_000, label='DUA'))
        self._bank_out(self._paid(self._credit(self.andal, 40_000, label='TIGA')))

    # ------------------------------------------------------------------ angka sama dengan daftarnya
    def test_every_number_equals_its_list(self):
        self._scene()
        cards = self._cards()
        self.assertGreaterEqual(len(cards), 12)
        for code, card in cards.items():
            records = self._records(card)
            with self.subTest(card=code):
                self.assertEqual(card['count'], len(records))
                field, currency = card['field'], card['currency_field']
                sums = {}
                for record in records if field else ():
                    sums[record[currency].id] = sums.get(record[currency].id, 0) + abs(record[field])
                self.assertEqual({row['currency']: round(row['amount'], 2) for row in card['amounts']}, {key: round(value, 2) for key, value in sums.items() if value})

    def test_known_scene(self):
        before = self._cards()
        self._scene()
        after = self._cards()
        change = {code: after[code]['count'] - before[code]['count'] for code in after}
        self.assertEqual({code: change[code] for code in ('requests', 'approved', 'paid', 'unmatched', 'unknown', 'credits', 'open_cases')},
                         {'requests': 3, 'approved': 2, 'paid': 2, 'unmatched': 1, 'unknown': 1, 'credits': 2, 'open_cases': 1})
        self.assertEqual(after['incoming']['count'], after['known']['count'] + after['unknown']['count'])

    def test_currencies_are_never_added_together(self):
        other = self.env.ref('base.EUR') if self.company.currency_id != self.env.ref('base.EUR') else self.env.ref('base.USD')
        other.active = True
        journal = self.env['account.journal'].create({'name': 'Bank Valas Uji', 'code': 'BVU', 'type': 'bank', 'currency_id': other.id})
        self.Line.create({'journal_id': journal.id, 'date': self.today, 'payment_ref': 'VALAS', 'amount': 100})
        self._in(5_000, 'RUPIAH', day=self.today)
        rows = {row['currency']: row['amount'] for row in self._cards()['incoming']['amounts']}
        self.assertEqual(rows[other.id], 100)
        self.assertEqual(self._cards(currency=other.id)['incoming']['count'], 1)

    # ------------------------------------------------------------------ saringan
    def test_filters_narrow_the_right_numbers(self):
        self._scene()
        base = self._cards()
        self.assertEqual(self._cards(partner=self.bintang.id)['requests']['count'], 0)
        self.assertEqual(self._cards(partner=self.andal.id)['requests']['count'], base['requests']['count'])
        self.assertEqual(self._cards(type=self._type('deposit').id)['requests']['count'], 0)
        self.assertEqual(self._cards(state='review')['requests']['count'], 1)
        self.assertEqual(self._cards(user=self.seller.id)['open_cases']['count'], 0)
        other = self.env['account.journal'].create({'name': 'Bank Lain Uji', 'code': 'BLU', 'type': 'bank'})
        narrowed = self._cards(journal=other.id)
        self.assertEqual((narrowed['incoming']['count'], narrowed['requests']['count']), (0, 0))
        self.assertEqual(self._cards(journal=self.journal.id)['requests']['count'], base['requests']['count'])

    def test_period(self):
        self._in(1_000, 'LAMA', day=self.today - timedelta(days=400))
        recent = self._cards(period='custom', date_from=str(self.today - timedelta(days=401)), date_to=str(self.today - timedelta(days=399)))
        self.assertEqual(recent['incoming']['count'], 1)
        for period in ('month', 'last_month', 'days30', 'year'):
            self.assertTrue(self._page(period=period)['period_label'])

    def test_bad_filters_are_harmless(self):
        for filters in ({'partner': 'x'}, {'journal': 10 ** 9}, {'state': "'; DROP"}, {'period': 'custom', 'date_from': 'kemarin'}, {'aneh': 1}):
            self.assertTrue(self._page(**filters)['sections'])

    # ------------------------------------------------------------------ hak
    def test_only_finance_opens_it(self):
        with self.assertRaises(AccessError):
            self._page(self.seller)
        reader = new_test_user(self.env, 'ringkas_baca', 'base.group_user,account.group_account_readonly')
        self.assertTrue(self._page(reader)['sections'])

    def test_other_company_is_not_counted(self):
        self._scene()
        other = self.env['res.company'].create({'name': 'Perusahaan Ringkasan Lain'})
        stranger = new_test_user(self.env, 'ringkas_lain', 'base.group_user,account.group_account_user,account.group_account_manager', company_id=other.id, company_ids=[(6, 0, other.ids)])
        self.assertEqual({card['count'] for card in self._cards(stranger).values()}, {0})
        self.assertFalse(self._page(stranger)['patterns'])

    # ------------------------------------------------------------------ pola
    def _patterns(self, viewer=None, **filters):
        return {row['code']: row for row in self._page(viewer, **filters)['patterns']}

    def test_one_account_for_many_customers(self):
        shared = {'dest': 'new', 'bank': 'Bank', 'number': '4040404040', 'dest_reason': 'x'}
        self.assertNotIn('shared_account', self._patterns())
        for contact, partner in ((self.contact_a, self.andal), (self.contact_b, self.bintang)):
            request = self._draft(contact, self._credit(partner, 12_000, label='POLA'), holder=partner.name, **shared)
            self._files(request, *request._missing_files())
            self.assertFalse(self._send(request))
        row = self._patterns()['shared_account']
        self.assertEqual(row['count'], 2)
        self.assertEqual(len(self._records(row)), 2)
        self.assertNotIn('4040404040', str(self._page()))

    def test_repeated_refunds(self):
        for index in range(3):
            self._review(self._credit(self.andal, 1_000 + index, label=f'ULANG{index}'))
        row = self._patterns()['repeated']
        self.assertGreaterEqual(row['count'], 3)
        self.assertIn(self.andal.name, row['reason'])

    def test_just_below_the_limit(self):
        for amount in (4_900_000, 4_950_000):
            self._review(self._credit(self.andal, amount, label=f'BATAS{amount}'))
        self.assertEqual(self._patterns()['below_limit']['count'], 2)

    def test_employee_account(self):
        account = self.env['res.partner.bank'].create({'account_number': '4445556667', 'partner_id': self.seller.partner_id.id})
        self.env['hr.employee'].create({'name': 'Karyawan Pola', 'bank_account_ids': [(6, 0, account.ids)]})
        request = self._draft(self.contact_a, self._credit(self.andal), dest='new', bank='Bank', number='4445556667', holder=self.andal.name, dest_reason='x')
        self._files(request, 'account', 'identity')
        self._send(request)
        self.assertEqual(self._records(self._patterns()['employee_account']), request)

    def test_patterns_are_not_shown_to_the_people_they_watch(self):
        """Akuntan mengerjakan pengajuannya, jadi polanya hanya untuk Manajer Keuangan (dan pimpinan lewat paket peran)."""
        for index in range(3):
            self._review(self._credit(self.andal, 1_000 + index, label=f'ULANG{index}'))
        self.assertTrue(self._page(self.manager)['patterns'])
        page = self._page(self.staff)
        self.assertEqual((page['patterns'], page['sees_patterns']), ([], False))

    # ------------------------------------------------------------------ penyebab
    def test_causes_and_speed(self):
        self._scene()
        page = self._page()
        rows = {row['label']: row for row in page['causes']}
        self.assertEqual(sum(row['count'] for row in rows.values()), self._cards()['requests']['count'])
        self.assertEqual(rows[self._type('overpaid').name]['count'], len(self._records(rows[self._type('overpaid').name])))
        self.assertEqual(page['speed']['count'], 2)

    # ------------------------------------------------------------------ tenggat
    def test_deadline_reminds_then_escalates(self):
        Employee = self.env['hr.employee']
        boss = Employee.create({'name': 'Atasan Dana', 'user_id': self.manager.id})
        Employee.create({'name': 'Staf Dana', 'user_id': self.staff.id, 'parent_id': boss.id})
        self.company.write({'money_user_id': self.staff.id, 'money_refund_days': 10})
        request = self._review()
        self.assertEqual(request.due_date, self.today + timedelta(days=10))
        mine = lambda user: request.activity_ids.filtered(lambda a: a.user_id == user and 'tenggat' in (a.summary or ''))      # noqa: E731
        self.Request._cron_watch()
        self.assertFalse(mine(self.staff))
        request.sudo().due_date = self.today - timedelta(days=1)
        self.assertEqual(self._cards()['late']['count'], 1)
        self.Request._cron_watch()
        self.Request._cron_watch()
        self.assertEqual((len(mine(self.staff)), len(mine(self.manager))), (1, 0))
        request.sudo().due_date = self.today - timedelta(days=6)
        self.Request._cron_watch()
        self.Request._cron_watch()
        self.assertEqual(len(mine(self.manager)), 1)
        self.assertTrue(self.Event.search([('action', '=', 'refund_late')]))

    def test_no_deadline_when_switched_off(self):
        self.company.money_refund_days = 0
        self.assertFalse(self._review().due_date)
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.company.money_refund_days = -1
            self.env.flush_all()

    # ------------------------------------------------------------------ Insights
    def test_one_attention_row(self):
        from odoo.addons.clickerp_money_control.models.insight_rules import refund_attention
        env = self.env(user=self.manager)
        self.env['clickerp.refund.request'].search([]).filtered('due_date').due_date = False
        self.assertIsNone(refund_attention(env))
        request = self._review()
        request.sudo().due_date = self.today - timedelta(days=1)
        row = refund_attention(env)
        self.assertEqual((row['count'], row['res_model'], row['prompt']), (1, 'clickerp.refund.request', ''))
        self.assertEqual(env[row['res_model']].search(row['domain']), request)

    def test_summary_never_changes_anything(self):
        self._scene()
        self.env.flush_all()
        self.env.cr.execute('SELECT count(*), max(id) FROM clickerp_money_event')
        before = self.env.cr.fetchone()
        self._page()
        self.env.flush_all()
        self.env.cr.execute('SELECT count(*), max(id) FROM clickerp_money_event')
        self.assertEqual(self.env.cr.fetchone(), before)
        self.assertLessEqual(self.today, fields.Date.context_today(self.Case))
        with self.assertRaises((UserError, AccessError)):
            self.env['clickerp.money.summary'].with_user(self.manager).create({})


@tagged('post_install', '-at_install', 'clickerp_money_control')
class TestSummaryScreen(PaymentCommon, HttpCase):

    def test_screen_opens_and_counts(self):
        self._in(5_000, 'LAYAR', day=self.today)
        new_test_user(self.env, 'ringkas_layar', 'base.group_user,account.group_account_user,account.group_account_manager', password='ringkas_layar')
        self.browser_js('/odoo/action-clickerp_money_control.action_summary', """
            const wait = async (find) => { for (let i = 0; i < 200; i++) { const el = find(); if (el) return el; await new Promise((r) => setTimeout(r, 100)); } throw new Error("tidak muncul"); };
            await wait(() => document.querySelectorAll(".mc-card").length >= 12);
            const period = await wait(() => document.querySelector(".mc-filters select[name=period]"));
            period.value = "last_month"; period.dispatchEvent(new Event("change", { bubbles: true }));
            await wait(() => document.querySelector(".mc-page[data-period=last_month]"));
            console.log("test successful");
        """, ready='odoo.isReady === true', login='ringkas_layar')
