from datetime import date, datetime, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_hcm_commission.tests.test_commission import CommissionCase


@tagged('post_install', '-at_install')
class TestAttribution(CommissionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'market_later': True})
        cls.boss = cls.person('bos_kontribusi', 'sales_team.group_sale_manager')
        cls.Attribution = cls.env['clickerp.attribution']
        cls.rule = cls.env['clickerp.contribution.policy']._for(cls.company)
        cls.rule.write({'since': date(2026, 1, 1), 'mode': 'propose'})
        cls._plan(cls.tech, tiers=((0, 1),), kind='support')

    def lead(self, holder, moved_to=None, day=date(2026, 6, 1), moved=date(2026, 6, 9)):
        """Peluang yang dicatat `holder`, lalu dialihkan."""
        lead = self.env['crm.lead'].with_user(holder).create({'name': 'Permintaan', 'partner_id': self.toko.id, 'user_id': holder.id, 'company_id': self.company.id}).sudo()
        if moved_to:
            lead.user_id = moved_to
        self.stamp(lead, create_date=datetime(day.year, day.month, day.day, 3))
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', 'crm.lead'), ('res_id', '=', lead.id)], order='id')
        self.env.cr.execute('UPDATE clickerp_ownership_history SET changed_at = %s WHERE id = ANY(%s)', [datetime(day.year, day.month, day.day, 3), history.ids])
        if moved_to:
            self.env.cr.execute('UPDATE clickerp_ownership_history SET changed_at = %s WHERE id = %s', [datetime(moved.year, moved.month, moved.day, 3), history[-1].id])
        self.env.invalidate_all()
        return lead

    def shared(self, **vals):
        """Budi menemukan dan menggarap delapan dari sembilan hari, Ani menutupnya."""
        order = self.sell(date(2026, 6, 10), opportunity_id=self.lead(self.budi, self.ani).id, **vals)
        return order, self.record(order)

    def record(self, order):
        self.Attribution._collect(order.sudo(), self.rule)
        self.env.invalidate_all()
        return self.Attribution.search([('order_id', '=', order.id)])

    def percent(self, rec):
        return {s.user_id: s.percent for s in rec.share_ids}

    def source(self, rec, key):
        return rec.contribution_ids.filtered(lambda c: c.source == key)

    # ------------------------------------------------------------------ skenario 13
    def test_13_transfer_before_closing_keeps_the_first_seller(self):
        order, rec = self.shared()
        self.assertEqual(self.source(rec, 'finder').user_id, self.budi)
        self.assertEqual(self.source(rec, 'close').user_id, self.ani)
        held = {c.user_id: round(c.part, 2) for c in self.source(rec, 'develop')}
        self.assertEqual(held, {self.budi: .89, self.ani: .11})
        self.assertEqual(self.percent(rec), {self.ani: 77, self.budi: 23})
        self.assertEqual((rec.state, rec.others), ('pending', 23))
        history = self.env['clickerp.ownership.history'].search_count([('res_model', '=', 'crm.lead'), ('res_id', '=', order.opportunity_id.id)])
        order.opportunity_id.sudo().user_id = self.tech.user_id
        self.toko.sudo().with_context(ownership_reason='uji').user_id = self.tech.user_id
        self.env.invalidate_all()
        self.assertEqual(self.source(rec, 'finder').user_id, self.budi, 'Pergantian sesudahnya tidak menghapus kontribusi')
        self.assertGreater(self.env['clickerp.ownership.history'].search_count([('res_model', '=', 'crm.lead'), ('res_id', '=', order.opportunity_id.id)]), history)

    def test_commission_follows_only_after_approval(self):
        order, rec = self.shared()
        self.pay(self.bill(order))
        period = self.period()
        self.assertEqual([self.sum(period, e) for e in (self.employee, self.mate)], [20, 0], 'Tanpa keputusan, komisi tetap milik penjualnya')
        rec.with_user(self.boss).action_approve()
        self.assertEqual(rec.state, 'approved')
        split = self.env['hcm.commission.split'].search([('invoice_id', '=', order.invoice_ids.id)])
        self.assertEqual((split.attribution_id, {l.employee_id: l.percent for l in split.line_ids}), (rec, {self.employee: 77, self.mate: 23}))
        period = self.period()
        self.assertAlmostEqual(self.sum(period, self.employee), 15.4)
        self.assertAlmostEqual(self.sum(period, self.mate), 4.6)

    def test_later_invoices_use_the_same_split(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        self.assertFalse(self.env['hcm.commission.split'].search([('attribution_id', '=', rec.id)]))
        invoice = self.bill(order)
        self.assertEqual(self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)]).attribution_id, rec)

    def test_refused_stays_with_the_seller(self):
        order, rec = self.shared()
        with self.assertRaisesRegex(UserError, 'Catatan Keputusan'):
            rec.with_user(self.boss).action_reject()
        rec.with_user(self.boss).decision_note = 'Budi hanya meneruskan'
        rec.with_user(self.boss).action_reject()
        self.bill(order)
        self.assertEqual(rec.state, 'rejected')
        self.assertFalse(self.env['hcm.commission.split'].search([('attribution_id', '=', rec.id)]))
        self.assertTrue(rec.contribution_ids)

    def test_approver_may_change_the_numbers(self):
        order, rec = self.shared()
        line = rec.share_ids.filtered(lambda s: s.user_id == self.budi)
        rec.with_user(self.boss).share_ids = [Command.update(line.id, {'percent': 30})]
        with self.assertRaisesRegex(UserError, '100'):
            rec.with_user(self.boss).action_approve()
        rec.with_user(self.boss).share_ids = [Command.update((rec.share_ids - line).id, {'percent': 70})]
        rec.with_user(self.boss).action_approve()
        self.assertEqual({l.employee_id: l.percent for l in self.env['hcm.commission.split'].search([('invoice_id', '=', self.bill(order).id)]).line_ids}, {self.employee: 70, self.mate: 30})
        with self.assertRaises(AccessError):
            rec.with_user(self.boss).share_ids = [Command.update(line.id, {'percent': 10})]

    # ------------------------------------------------------------------ siapa boleh apa
    def test_people_who_receive_do_not_decide(self):
        self.budi.sudo().group_ids += self.env.ref('sales_team.group_sale_manager')
        _order, rec = self.shared()
        self.assertNotIn(self.budi, rec.approval_request_id.approver_ids.user_id)
        with self.assertRaises(AccessError):
            rec.with_user(self.budi).action_approve()
        with self.assertRaises(AccessError):
            rec.with_user(self.ani).action_approve()

    def test_sales_only_see_what_they_took_part_in(self):
        _order, rec = self.shared()
        other = self.person('sales_lain', 'sales_team.group_sale_salesman')
        self.assertEqual(self.Attribution.with_user(self.budi).search([('id', '=', rec.id)]), rec)
        self.assertFalse(self.Attribution.with_user(other).search([('id', '=', rec.id)]))
        self.assertFalse(self.env['clickerp.contribution'].with_user(other).search([]))
        with self.assertRaises(AccessError):
            rec.with_user(self.budi).read(['split_ids'])
        with self.assertRaises(AccessError):
            rec.with_user(self.ani).share_ids[0].percent = 90
        with self.assertRaises(AccessError):
            rec.contribution_ids[0].with_user(self.boss).write({'weight': 90})
        with self.assertRaises(AccessError):
            self.Attribution.with_user(self.boss).create({'order_id': rec.order_id.id, 'company_id': self.company.id})
        with self.assertRaises(UserError):
            rec.contribution_ids[0].unlink()

    def test_no_self_made_split(self):
        invoice = self.full(user=self.ani).invoice_ids
        self.ani.sudo().group_ids += self.env.ref('sales_team.group_sale_manager')
        lines = [Command.create({'employee_id': self.employee.id, 'percent': 60}), Command.create({'employee_id': self.mate.id, 'percent': 40})]
        with self.assertRaises(AccessError):
            self.env['hcm.commission.split'].with_user(self.ani).create({'invoice_id': invoice.id, 'line_ids': lines})
        split = self.env['hcm.commission.split'].with_user(self.boss).create({'invoice_id': invoice.id, 'line_ids': lines})
        with self.assertRaises(AccessError):
            split.line_ids[0].with_user(self.ani).percent = 90
        with self.assertRaises(AccessError):
            split.with_user(self.ani).unlink()
        self.rule.self_split = 'allowed'
        split.with_user(self.ani).line_ids = [Command.update(split.line_ids[0].id, {'percent': 70}), Command.update(split.line_ids[1].id, {'percent': 30})]

    # ------------------------------------------------------------------ kontribusi yang dicatat orang
    def _claim(self, rec, user, who=None, **vals):
        kind = self.rule.kind_ids.filtered(lambda k: k.source == 'manual')
        return self.env['clickerp.contribution'].with_user(user).create({'attribution_id': rec.id, 'kind_id': kind.id, 'user_id': (who or user).id, 'evidence': 'Kunjungan teknis 5 Juni', **vals})

    def test_claims_wait_for_somebody_else(self):
        order = self.sell(date(2026, 6, 10))
        rec = self.record(order)
        self.assertEqual((self.percent(rec), rec.state), ({self.ani: 100}, 'recorded'))
        claim = self._claim(rec, self.boss, self.tech.user_id, state='recorded', weight=90)
        self.assertEqual((claim.state, claim.weight, claim.claimed_by), ('asked', 10, self.boss))
        self.assertEqual(self.percent(rec), {self.ani: 100})
        with self.assertRaises(AccessError):
            claim.with_user(self.boss).action_accept()
        judge = self.person('hakim_uji', 'clickerp_sales_attribution.group_approver')
        claim.with_user(judge).action_accept()
        self.assertEqual((self.percent(rec), rec.state), ({self.ani: 90, self.tech.user_id: 10}, 'pending'))
        with self.assertRaises(AccessError):
            self._claim(rec, self.ani, self.budi)
        with self.assertRaisesRegex(UserError, 'bukti'):
            self._claim(rec, self.ani, evidence=' ')

    def test_a_refused_claim_is_not_counted(self):
        rec = self.record(self.sell(date(2026, 6, 10)))
        claim = self._claim(rec, self.ani)
        claim.with_user(self.boss).action_refuse()
        self.assertEqual((claim.state, self.percent(rec)), ('refused', {self.ani: 100}))
        self.assertTrue(self._claim(rec, self.ani, evidence='Bukti lebih lengkap'))

    # ------------------------------------------------------------------ pengaturan
    def test_record_only(self):
        self.rule.mode = 'record'
        _order, rec = self.shared()
        self.assertEqual((rec.state, rec.others), ('recorded', 23))
        judge = self.person('hakim_dua', 'clickerp_sales_attribution.group_approver')
        rec.with_user(self.boss).action_propose()
        self.assertEqual(rec.state, 'pending')
        self.assertEqual(rec.approval_request_id.approver_ids.user_id & (self.boss | judge), self.boss | judge)
        rec.with_user(self.boss).action_approve()
        self.assertEqual(rec.state, 'approved')

    def test_small_parts_do_not_bother_anybody(self):
        self.rule.min_other = 30
        _order, rec = self.shared()
        self.assertEqual(rec.state, 'recorded')

    def test_weights_must_be_a_hundred(self):
        version = self.rule.version
        with self.assertRaises(ValidationError):
            self.rule.kind_ids = [Command.update(self.rule.kind_ids[0].id, {'weight': 90})]
        self.rule.kind_ids = [Command.update(self.rule.kind_ids[0].id, {'weight': 15}), Command.update(self.rule.kind_ids[1].id, {'weight': 5})]
        self.assertEqual(self.rule.version, version + 1)

    def test_no_employee_no_proposal(self):
        self.mate.user_id = False
        _order, rec = self.shared()
        self.assertEqual(rec.state, 'recorded')
        self.assertIn('data karyawan', rec.hold_reason)

    def test_a_clerk_who_only_sends_is_not_a_seller(self):
        order = self.sell(date(2026, 6, 10))
        self.assertNotIn(order.version_ids.sent_by, self.ani | self.budi)
        self.assertFalse(self.source(self.record(order), 'quote'))
        self.rule.who = 'all'
        self.assertEqual(self.source(self.record(self.sell(date(2026, 6, 11))), 'quote').user_id, order.version_ids.sent_by)

    # ------------------------------------------------------------------ sesudahnya
    def test_changes_after_approval_need_approval_again(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        invoice = self.bill(order)
        with self.assertRaisesRegex(UserError, 'Tinjau Ulang'):
            self._claim(rec, self.ani)
        rec.with_user(self.boss).action_review_again()
        split = self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)])
        self.assertEqual(len(split.line_ids), 2, 'Yang lama berlaku sampai ada keputusan baru')
        judge = self.person('hakim_tiga', 'clickerp_sales_attribution.group_approver')
        rec.with_user(self.boss).action_propose()
        lines = {s.user_id: s for s in rec.share_ids}
        rec.with_user(judge).share_ids = [Command.update(lines[self.budi].id, {'percent': 50}), Command.update(lines[self.ani].id, {'percent': 50})]
        rec.with_user(judge).action_approve()
        self.env.invalidate_all()
        self.assertEqual(split.line_ids.mapped('percent'), [50, 50])

    def test_locked_commission_is_left_alone(self):
        order, rec = self.shared()
        self.pay(self.bill(order))
        self.lock(self.period())
        rec.with_user(self.boss).action_approve()
        self.assertFalse(self.env['hcm.commission.split'].search([('invoice_id', '=', order.invoice_ids.id)]))
        self.assertIn('Tidak diterapkan', ''.join(rec.message_ids.mapped('body')))

    def test_hand_made_split_is_left_alone(self):
        order, rec = self.shared()
        invoice = self.bill(order)
        split = self.env['hcm.commission.split'].with_user(self.clerk).create({'invoice_id': invoice.id, 'line_ids': [Command.create({'employee_id': self.employee.id, 'percent': 100})]})
        rec.with_user(self.boss).action_approve()
        self.assertEqual((split.attribution_id.id, split.line_ids.percent), (False, 100))

    def test_cancelled_order(self):
        order, rec = self.shared()
        request = rec.approval_request_id
        order.sudo()._action_cancel()
        self.run_cron()
        self.assertEqual((rec.state, request.state), ('cancelled', 'cancel'))
        self.assertTrue(rec.contribution_ids)

    # ------------------------------------------------------------------ pekerjaan malam
    def run_cron(self):
        from unittest.mock import patch
        with patch.object(self.env.registry['ir.cron'], '_commit_progress', lambda *args, **kwargs: 100.0):
            self.Attribution._cron_collect()
        self.env.invalidate_all()

    def test_every_confirmed_order_once(self):
        self.rule.since = date(2026, 6, 5)
        old, new = self.sell(date(2026, 6, 2)), self.sell(date(2026, 6, 10))
        draft = self.quote()
        self.run_cron()
        self.run_cron()
        self.assertEqual(self.Attribution.search([('order_id', 'in', (old | new | draft).ids)]).order_id, new)
        self.rule.mode = 'off'
        late = self.sell(date(2026, 6, 11))
        self.run_cron()
        self.assertFalse(self.Attribution.search([('order_id', '=', late.id)]))

    def test_project_finder_is_only_acknowledged(self):
        project = self.env['clickerp.market.project'].with_user(self.budi).create({'name': 'Pengadaan Lab', 'company_id': self.company.id}).sudo()
        self.run_cron()
        self.assertFalse(self.env['clickerp.contribution'].search([('project_id', '=', project.id)]))
        self.stamp(project, verify_state='verified')
        self.run_cron()
        self.run_cron()
        found = self.env['clickerp.contribution'].search([('project_id', '=', project.id)])
        self.assertEqual((found.user_id, found.amount, len(found)), (self.budi, 0, 1))
        order = self.sell(date(2026, 6, 10))
        order.sudo().market_project_id = project
        rec = self.record(order)
        self.assertEqual((self.source(rec, 'project').user_id, self.percent(rec)), (self.budi, {self.ani: 100}))

    def test_owner_at_that_time(self):
        self.toko.sudo().with_context(ownership_reason='uji').user_id = self.budi
        order = self.sell(date(2026, 6, 10))
        self.env.cr.execute("UPDATE clickerp_ownership_history SET changed_at = '2026-05-01' WHERE res_model = 'res.partner' AND res_id = %s", [self.toko.id])
        self.env.invalidate_all()
        self.toko.sudo().with_context(ownership_reason='uji').user_id = self.tech.user_id
        rec = self.record(order)
        self.assertEqual(self.source(rec, 'relation').user_id, self.budi)
        self.assertEqual(self.percent(rec), {self.ani: 95, self.budi: 5})
        self.assertEqual(rec.state, 'recorded')

    def test_two_orders_on_one_invoice(self):
        first, rec = self.shared()
        second = self.sell(date(2026, 6, 10))
        rec.with_user(self.boss).action_approve()
        invoice = (first | second).sudo()._create_invoices()
        self.assertEqual(len(invoice), 1)
        invoice.write({'invoice_date': date(2026, 6, 15), 'date': date(2026, 6, 15)})
        invoice.action_post()
        split = self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)])
        self.assertEqual({l.employee_id: l.percent for l in split.line_ids}, {self.employee: 88.5, self.mate: 11.5})

    # ------------------------------------------------------------------ uang tidak dobel dan tidak hilang
    def test_a_base_confirmed_before_the_split_is_scaled(self):
        """Keuangan memastikan dasar 100% milik Ani, lalu pembagiannya disetujui: totalnya tetap 100%, bukan 123%."""
        order, rec = self.shared()
        self.plan.basis = 'margin'
        self.pay(self.bill(order))
        entry = self.period().entry_ids
        entry.sudo().write({'cost_status': 'confirmed', 'confirmed_base': 1000, 'base': 1000})
        self.env.cr.execute('UPDATE hcm_commission_entry SET base = 1000 WHERE id = %s', [entry.id])
        self.env.invalidate_all()
        rec.with_user(self.boss).action_approve()
        rows = {e.employee_id: e for e in self.period().entry_ids}
        self.assertEqual(rows[self.employee].share, 77)
        if rows[self.employee].cost_status == 'confirmed':
            self.assertAlmostEqual(rows[self.employee].base, 770)
        self.assertLessEqual(sum(e.base for e in rows.values()), 1000)

    def test_someone_without_a_plan_is_acknowledged_only(self):
        self.plan.employee_ids = [Command.set(self.employee.ids)]
        order, rec = self.shared()
        self.assertEqual((self.percent(rec), rec.state), ({self.ani: 100}, 'recorded'))
        self.assertIn('tidak ada di skema komisi', rec.hold_reason)
        self.assertEqual(self.source(rec, 'finder').user_id, self.budi)

    def test_company_without_any_plan_only_records(self):
        self.env['hcm.commission.plan'].search([]).active = False
        _order, rec = self.shared()
        self.assertEqual((rec.state, rec.others), ('recorded', 23))
        with self.assertRaisesRegex(UserError, 'Skema Komisi'):
            rec.with_user(self.boss).action_propose()

    def test_a_share_nobody_is_paid_for_shows_up_as_a_gap(self):
        invoice = self.full().invoice_ids
        stray = self._employee('Tanpa Skema', self.person('tanpa_skema', 'base.group_user'))
        self.env['hcm.commission.split'].with_user(self.clerk).create({'invoice_id': invoice.id, 'line_ids': [Command.create({'employee_id': self.employee.id, 'percent': 60}), Command.create({'employee_id': stray.id, 'percent': 40})]})
        period = self.period()
        self.assertEqual((period.gap_ids.employee_id, period.gap_ids.reason), (stray, 'no_plan'))

    def test_posting_never_fails_because_of_the_split(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        self.mate.user_id = False
        invoice = self.bill(order)
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual({l.employee_id: l.percent for l in self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)]).line_ids}, {self.employee: 77, self.mate: 23}, 'Karyawannya dikunci saat disetujui')

    def test_an_approved_split_is_not_edited_by_hand(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        self.bill(order)
        split = self.env['hcm.commission.split'].search([('attribution_id', '=', rec.id)])
        for user in (self.clerk, self.boss):
            with self.assertRaisesRegex(UserError, 'Tinjau Ulang'):
                split.with_user(user).line_ids = [Command.update(split.line_ids[0].id, {'percent': 10}), Command.update(split.line_ids[1].id, {'percent': 90})]
            with self.assertRaisesRegex(UserError, 'Tinjau Ulang'):
                split.line_ids[0].with_user(user).percent = 5
            with self.assertRaisesRegex(UserError, 'Tinjau Ulang'):
                split.with_user(user).unlink()

    def test_extra_lines_belong_to_the_seller(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        invoice = order.sudo()._create_invoices()
        invoice.write({'invoice_date': date(2026, 6, 15), 'invoice_line_ids': [Command.create({'name': 'Ongkos tambahan', 'quantity': 1, 'price_unit': 3000, 'tax_ids': False})]})
        invoice.action_post()
        split = self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)])
        self.assertEqual({l.employee_id: l.percent for l in split.line_ids}, {self.employee: 94.25, self.mate: 5.75})

    def test_down_payment_and_rest(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        wizard = self.env['sale.advance.payment.inv'].sudo().with_context(active_ids=order.ids, active_model='sale.order').create({'advance_payment_method': 'percentage', 'amount': 30})
        wizard.create_invoices()
        down = order.invoice_ids
        down.invoice_date = date(2026, 6, 12)
        down.action_post()
        final = order.sudo()._create_invoices(final=True)
        final.invoice_date = date(2026, 6, 15)
        final.action_post()
        for invoice in (down, final):
            self.assertEqual({l.employee_id: l.percent for l in self.env['hcm.commission.split'].search([('invoice_id', '=', invoice.id)]).line_ids}, {self.employee: 77, self.mate: 23})
        down.button_draft()
        down.action_post()
        self.assertEqual(self.env['hcm.commission.split'].search_count([('invoice_id', '=', down.id)]), 1)

    # ------------------------------------------------------------------ keputusan
    def test_a_stand_in_who_is_involved_cannot_refuse(self):
        _order, rec = self.shared()
        self.ani.sudo().group_ids += self.env.ref('sales_team.group_sale_manager')
        rec.approval_request_id.sudo().approver_ids.write({'user_id': self.ani.id}) if len(rec.approval_request_id.approver_ids) == 1 else rec.approval_request_id.sudo().write({'approver_ids': [Command.create({'user_id': self.ani.id, 'status': 'pending'})]})
        self.env.invalidate_all()
        self.assertFalse(rec.with_user(self.ani).can_decide)
        with self.assertRaises((AccessError, UserError)):
            rec.with_user(self.ani).action_reject()
        with self.assertRaises(UserError):
            rec.approval_request_id.with_user(self.ani).action_refuse()

    def test_refusing_a_change_keeps_the_agreed_split(self):
        order, rec = self.shared()
        rec.with_user(self.boss).action_approve()
        rec.with_user(self.boss).action_review_again()
        during = self.bill(order)
        self.assertEqual(len(self.env['hcm.commission.split'].search([('invoice_id', '=', during.id)]).line_ids), 2, 'Faktur yang terbit selama ditinjau memakai yang lama')
        rec.with_user(self.boss).action_propose()
        rec.with_user(self.boss).share_ids = [Command.update(rec.share_ids[0].id, {'percent': 50}), Command.update(rec.share_ids[1].id, {'percent': 50})]
        with self.assertRaisesRegex(UserError, 'Catatan Keputusan'):
            rec.with_user(self.boss).action_reject()
        rec.with_user(self.boss).decision_note = 'Tetap seperti semula'
        rec.with_user(self.boss).action_reject()
        self.assertEqual((rec.state, self.percent(rec)), ('approved', {self.ani: 77, self.budi: 23}))

    def test_an_order_confirmed_again(self):
        order, rec = self.shared()
        order.sudo()._action_cancel()
        self.run_cron()
        self.assertEqual(rec.state, 'cancelled')
        order.sudo().action_draft()
        order.sudo().action_confirm()
        self.stamp(order, date_order=datetime(2026, 6, 10, 3))       # waktu konfirmasi yang baru ikut menentukan lamanya memegang
        self.run_cron()
        self.assertEqual((rec.state, rec.others), ('pending', 23))

    def test_an_old_request_does_not_touch_the_new_one(self):
        _order, rec = self.shared()
        rec.with_user(self.boss).decision_note = 'Belum lengkap'
        old = rec.approval_request_id
        rec.with_user(self.boss).action_reject()
        rec.with_user(self.boss).action_propose()
        self.assertFalse(rec.decision_note, 'Alasan lama tidak terbawa')
        try:
            old.sudo().action_cancel()
        except UserError:
            pass
        self.assertEqual(rec.state, 'pending')
        rec.with_user(self.boss).action_approve()
        self.assertEqual(rec.state, 'approved')

    def test_refusing_a_claim_leaves_the_proposal(self):
        _order, rec = self.shared()
        request = rec.approval_request_id
        claim = self._claim(rec, self.ani)
        with self.assertRaisesRegex(UserError, 'menunggu diperiksa'):
            rec.with_user(self.boss).action_approve()
        self.budi.sudo().group_ids += self.env.ref('sales_team.group_sale_manager')
        with self.assertRaises(AccessError):
            claim.with_user(self.budi).action_refuse()
        claim.with_user(self.boss).action_refuse()
        self.assertEqual((rec.state, rec.approval_request_id), ('pending', request))
        self.assertFalse(rec.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_sales_attribution.activity_claim')))
        rec.with_user(self.boss).action_approve()

    def test_split_catches_up_when_the_period_is_withdrawn(self):
        order, rec = self.shared()
        self.pay(self.bill(order))
        period = self.period()
        period.with_user(self.clerk).action_submit()
        rec.with_user(self.boss).action_approve()
        self.assertTrue(rec.unapplied)
        period.with_user(self.clerk).action_withdraw()
        period.action_compute()
        self.assertAlmostEqual(self.sum(period, self.mate), 4.6)
        self.assertFalse(rec.unapplied)

    # ------------------------------------------------------------------ bukti
    def test_first_pic_of_the_inquiry(self):
        lead = self.lead(self.budi)
        ask = self.env['pi.inquiry'].sudo().create({'lead_id': lead.id, 'partner_id': self.toko.id, 'owner_id': self.budi.id, 'line_ids': [Command.create({'name': 'Alat'})]})
        ask.owner_id = self.ani
        rec = self.record(self.sell(date(2026, 6, 10), opportunity_id=lead.id))
        self.assertEqual(self.source(rec, 'qualify').user_id, self.budi)

    def test_merged_opportunities_keep_their_own_timeline(self):
        mine, twin = self.lead(self.budi), self.lead(self.ani, day=date(2026, 6, 5))
        (mine | twin).with_user(self.boss).merge_opportunity()
        self.env.invalidate_all()
        head = (mine | twin).exists()
        self.assertEqual(len(head), 1)
        changes = self.Attribution.new({'lead_id': head.id})._changes(head)
        self.assertLessEqual({who for _at, before, after in changes for who in (before, after) if who}, {head.user_id.id, self.boss.id})

    def test_wrong_seller_corrected_later(self):
        order = self.sell(date(2026, 6, 10))
        rec = self.record(order)
        order.sudo().with_context(ownership_reason='uji').user_id = self.budi
        rec.with_user(self.boss).action_refresh()
        self.assertEqual((rec.seller_id, self.percent(rec)), (self.budi, {self.budi: 100}))

    def test_broken_orders_do_not_block_the_rest(self):
        from unittest.mock import patch
        bad, good = self.sell(date(2026, 6, 10)), self.sell(date(2026, 6, 11))
        real = type(self.Attribution)._from_close

        def close(this):
            if this.order_id == bad:
                raise ValueError('rusak')
            return real(this)
        with patch.object(type(self.Attribution), '_from_close', close), self.assertLogs('odoo.addons.clickerp_sales_attribution.models.attribution', 'ERROR'):
            self.run_cron()
        rows = {r.order_id: r for r in self.Attribution.search([('order_id', 'in', (bad | good).ids)])}
        self.assertEqual((rows[bad].tries, rows[good].tries, len(rows[good].share_ids)), (1, 0, 1))
        self.stamp(rows[bad], write_date=datetime(2026, 1, 1))
        self.run_cron()
        self.assertEqual((rows[bad].tries, self.percent(rows[bad])), (0, {self.ani: 100}))
