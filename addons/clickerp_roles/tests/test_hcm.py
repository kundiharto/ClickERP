"""SDM terpadu di antara modul lain: karyawan keluar, kartu kerja, dashboard, dan batas haknya."""
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase
from odoo.addons.clickerp_hcm_commission.models.engine import CommissionFacts

TAGS = ('post_install', '-at_install', 'clickerp_roles')
HCM_RULES = ('hcm_contract_expiring', 'hcm_probation_review_due', 'hcm_attendance_anomaly_nudge', 'hcm_leave_pending_approval', 'hcm_asset_return_overdue',
             'hcm_payroll_anomaly_blocker', 'hcm_commission_ready_review', 'hcm_reimbursement_pending', 'hcm_payslip_published')


@tagged(*TAGS)
class TestHcmOffboarding(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Uji', 'user_id': cls.staff_user.id})
        cls.product = cls.env['product.product'].create({'name': 'Barang Uji', 'type': 'service', 'list_price': 100})

    def order(self, **vals):
        return self.env['sale.order'].create({'partner_id': self.partner.id, 'user_id': self.staff_user.id, 'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 1})], **vals})

    def leaving(self):
        return self.env['hcm.offboarding'].with_user(self.hr_manager).create({'employee_id': self.staff.id, 'reason_id': self.env['hr.departure.reason'].search([], limit=1).id})

    def test_open_work_moves_and_history_stays(self):
        quote, closed = self.order(), self.order()
        closed.action_cancel()
        category = self.env['clickerp.approval.category'].create({'name': 'Uji Keluar', 'approver_ids': [(0, 0, {'user_id': self.staff_user.id})]})
        waiting, decided = [self.env['clickerp.approval.request'].with_user(self.other_user).create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.other_user.id}) for _n in range(2)]
        for request in (waiting, decided):
            request.action_confirm()
        decided.with_user(self.staff_user).action_approve()
        record = self.leaving()
        record.action_scan()
        impact = {i.key: i for i in record.impact_ids}
        self.assertEqual((impact['customer'].count, impact['quotation'].count, impact['approval'].count, impact['approval_rule'].count), (1, 1, 1, 1))
        self.assertEqual((impact['wa_chat'].status, impact['customer'].status), ('unavailable', 'available'))
        record.successor_id = self.boss
        record.action_transfer_all()
        self.assertEqual((quote.user_id, self.partner.user_id, closed.user_id), (self.boss_user, self.boss_user, self.staff_user))
        self.assertEqual((waiting.sudo().approver_ids.user_id, decided.sudo().approver_ids.user_id, category.approver_ids.user_id), (self.boss_user, self.staff_user, self.boss_user))
        waiting.with_user(self.boss_user).action_approve()
        self.assertEqual(waiting.state, 'approved')

    def _unpaid(self):
        move = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': fields.Date.today(), 'invoice_user_id': self.staff_user.id,
                                                'invoice_line_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 1, 'price_unit': 1000, 'tax_ids': [(5,)]})]})
        move.action_post()
        return move

    def _move_invoices(self):
        record = self.leaving()
        record.successor_id = self.boss
        record.action_scan()
        record.impact_ids.filtered(lambda i: i.key == 'invoice').action_transfer()

    def test_unpaid_invoice_keeps_its_seller(self):
        move = self._unpaid()
        self._move_invoices()
        self.assertEqual((move.invoice_user_id, move.sold_by_user_id), (self.boss_user, self.staff_user), 'penerus menagih, penjualannya tetap milik penjualnya')
        facts = CommissionFacts(self.env, self.company, fields.Date.today(), fields.Date.today())
        self.assertEqual((facts.invoice[move.id].user_id, facts.invoice[move.id].holder_id), (self.staff_user.id, self.boss_user.id))
        refund = move._reverse_moves([{'invoice_date': move.invoice_date}])
        self.assertEqual(refund.sold_by_user_id, self.staff_user, 'nota kreditnya mengurangi penjual yang sama')
        move.invoice_user_id = self.staff_user
        self.assertFalse(move.sold_by_user_id, 'dikembalikan ke penjualnya')

    def test_customers_of_a_leaver_are_reviewed(self):
        self.partner.customer_rank = 1
        control = self.env['clickerp.sale.control']._for(self.company) or self.env['clickerp.sale.control'].create({'company_id': self.company.id})
        for rule, owner, interim in (('wait', self.staff_user, True), ('review', self.boss_user, True), ('move', self.boss_user, False)):
            self.partner.write({'user_id': self.staff_user.id, 'owner_interim': False})
            control.leaver_customers = rule
            record = self.leaving()
            record.successor_id = self.boss
            record.action_scan()
            record.impact_ids.filtered(lambda i: i.key == 'customer').action_transfer()
            self.assertEqual((self.partner.user_id, self.partner.owner_interim), (owner, interim), rule)
            line = record.impact_ids.filtered(lambda i: i.key == 'customer')
            self.assertEqual(line.decision, 'keep' if rule == 'wait' else 'done')
            record.unlink()

    def test_market_project_moves_but_its_finder_stays(self):
        project = self.env['clickerp.market.project'].with_user(self.staff_user).sudo().create({'name': 'Proyek Uji', 'city': 'Solo', 'need': 'timbangan', 'user_id': self.staff_user.id})
        record = self.scanned()
        record.impact_ids.filtered(lambda i: i.key == 'market_project').action_transfer()
        self.assertEqual((project.user_id, project.first_touch_user_id), (self.boss_user, self.staff_user))

    def test_company_may_credit_the_heir(self):
        self.env['hcm.policy']._for(self.company).commission_leaver_credit = 'heir'
        move = self._unpaid()
        self._move_invoices()
        self.assertEqual((move.invoice_user_id, move.sold_by_user_id), (self.boss_user, self.env['res.users']))

    def test_shared_tasks_keep_the_colleague(self):
        task = self.env['project.task'].create({'name': 'Tugas Uji', 'project_id': self.env['project.project'].create({'name': 'Proyek Uji'}).id, 'user_ids': [(6, 0, (self.staff_user | self.other_user).ids)]})
        record = self.leaving()
        record.action_scan()
        record.successor_id = self.boss
        record.impact_ids.filtered(lambda i: i.key == 'task').action_transfer()
        self.assertEqual(task.user_ids, self.boss_user | self.other_user)

    def test_hr_sees_the_count_only(self):
        self.order()
        record = self.leaving()
        record.action_scan()
        with self.assertRaises(UserError):
            record.impact_ids.filtered(lambda i: i.key == 'quotation').action_open()


    # ------------------------------------------------------------------ serah terima dalam jumlah besar
    def scanned(self, heir=None):
        record = self.leaving()
        record.successor_id = heir or self.boss
        record.action_scan()
        return record

    def line(self, record, key):
        return record.impact_ids.filtered(lambda i: i.key == key)

    def test_many_documents_make_one_notice(self):
        self.boss_user.notification_type = 'email'
        self.env['res.partner'].create([{'name': f'Pelanggan {n}', 'user_id': self.staff_user.id} for n in range(5)])
        quote = self.order()
        record = self.scanned()
        mails = lambda: self.env['mail.mail'].search_count([])  # noqa: E731
        before = mails()
        record.action_transfer_all()
        self.assertLessEqual(mails() - before, 1)
        self.assertEqual(quote.user_id, self.boss_user)
        self.assertIn(self.boss_user.partner_id, quote.message_partner_ids, 'penerima tetap mendapat balasan pelanggan')
        note = self.env['mail.activity'].search([('user_id', '=', self.boss_user.id), ('res_model', '=', False)])
        self.assertEqual(len(note), 1)
        self.assertIn('Pelanggan dan kontak: 6', note.note)
        self.assertIn(quote.name, note.note)

    def test_live_quotations_are_named_before_expired_ones(self):
        today = fields.Date.today()
        expired, later, soon = [self.order(validity_date=today + timedelta(days=days)) for days in (-20, 9, 2)]
        found = self.line(self.scanned(), 'quotation')._highlights(expired | later | soon)
        self.assertEqual([next(o.name for o in (expired, later, soon) if o.name in text) for text in found], [soon.name, later.name, expired.name])

    def test_open_work_is_listed_above_empty_rows(self):
        self.order()
        record = self.scanned()
        record.impact_ids.invalidate_recordset()
        rows = self.env['hcm.offboarding.impact'].search([('offboarding_id', '=', record.id)])
        filled = [bool(r.count) for r in rows]
        self.assertEqual(filled, sorted(filled, reverse=True))
        self.assertEqual(rows.filtered(lambda r: not r.count)[0].status, 'unavailable')
        self.assertTrue(self.line(record, 'wa_chat').note.startswith('Tidak Tersedia. '))
        self.assertFalse(record.any_moved)
        record.impact_ids.filtered(lambda i: i.key == 'quotation').action_transfer()
        rows = self.env['hcm.offboarding.impact'].search([('offboarding_id', '=', record.id)])
        self.assertEqual(rows.filtered(lambda r: not r.count)[0].key, 'quotation')      # yang baru dialihkan tidak tenggelam di bawah
        self.assertTrue(record.any_moved)

    def test_reason_reaches_the_ownership_history(self):
        self.scanned().action_transfer_all()
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', self.partner.id), ('new_owner_id', '=', self.boss_user.id)])
        self.assertIn('keluar kerja', history.change_reason)

    def test_approval_of_the_heir_goes_one_level_up(self):
        """Penerima yang mengajukan sendiri tidak menjadi penyetuju permintaannya."""
        top_user = new_test_user(self.env, 'sdm_puncak', groups='base.group_user')
        self.boss.parent_id = self.env['hr.employee'].create({'name': 'Pimpinan Uji', 'user_id': top_user.id})
        category = self.env['clickerp.approval.category'].create({'name': 'Uji Keluar', 'approver_ids': [(0, 0, {'user_id': self.staff_user.id, 'required': True})]})
        request = self.env['clickerp.approval.request'].with_user(self.boss_user).create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.boss_user.id})
        request.action_confirm()
        record = self.scanned()
        self.assertFalse(self.line(record, 'activity').count, 'persetujuan dihitung di barisnya sendiri')
        record.action_transfer_all()
        self.assertEqual(request.sudo().approver_ids.user_id, top_user)
        self.assertEqual(request.sudo().activity_ids.user_id, top_user)
        self.assertEqual(self.line(record, 'approval').decision, 'done')

    def test_what_cannot_move_stays_undecided(self):
        category = self.env['clickerp.approval.category'].create({'name': 'Uji Keluar', 'approver_ids': [(0, 0, {'user_id': self.staff_user.id}), (0, 0, {'user_id': self.boss_user.id})]})
        request = self.env['clickerp.approval.request'].with_user(self.other_user).create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.other_user.id})
        request.action_confirm()
        record = self.scanned()
        record.action_transfer_all()
        line = self.line(record, 'approval')
        self.assertEqual((line.decision, line.count), ('pending', 1))
        self.assertTrue(line.note)

    def test_heir_without_access_is_reported(self):
        self.order()
        record = self.scanned()
        record.action_transfer_all()
        self.assertIn('belum bisa membuka', self.line(record, 'quotation').note)
        self.assertFalse(self.line(record, 'activity').note)

    def test_other_work_is_found_too(self):
        now = fields.Datetime.now()
        supplier = self.env['res.partner'].create({'name': 'Pemasok Uji', 'buyer_id': self.staff_user.id})
        meeting, past = self.env['calendar.event'].create([
            {'name': 'Rapat', 'user_id': self.staff_user.id, 'partner_ids': [(6, 0, (self.staff_user.partner_id | self.partner).ids)], 'start': now + timedelta(days=shift), 'stop': now + timedelta(days=shift, hours=1)}
            for shift in (2, -2)])
        team = self.env['crm.team'].create({'name': 'Tim Uji', 'user_id': self.staff_user.id})
        booking = self.env['clickerp.appointment.type'].create({'name': 'Kunjungan Uji', 'user_ids': [(6, 0, (self.staff_user | self.other_user).ids)]})
        record = self.scanned()
        found = {i.key: i.count for i in record.impact_ids}
        self.assertEqual([found[key] for key in ('supplier', 'meeting', 'team', 'booking')], [1, 1, 1, 1])
        record.action_transfer_all()
        self.assertEqual((supplier.buyer_id, meeting.user_id, past.user_id, team.user_id), (self.boss_user, self.boss_user, self.staff_user, self.boss_user))
        self.assertEqual(meeting.partner_ids, self.boss_user.partner_id | self.partner)
        self.assertEqual(booking.user_ids, self.boss_user | self.other_user)

    def test_leave_approver_follows(self):
        self.other.leave_manager_id = self.staff_user
        self.scanned().action_transfer_all()
        self.assertEqual(self.other.leave_manager_id, self.boss_user)

    # ------------------------------------------------------------------ akun yang terlanjur dimatikan
    def test_inactive_account_holding_work_is_raised_to_hr(self):
        self.order()
        user = self.staff_user
        rule = self.env['clickerp.insight.rule'].sudo().search([('code', '=', 'inactive_owner')])
        rows = lambda: (self.env['clickerp.insight.engine'].sudo()._evaluate(rule, user), self.env['clickerp.insight'].sudo().search([('rule_id', '=', rule.id), ('res_id', '=', user.id)]))[1]  # noqa: E731
        self.assertEqual(rule.state, 'active')
        self.assertFalse(rows())
        user.active = False
        found = rows()
        self.assertIn(self.hr_user, found.user_id)
        self.assertFalse(found.user_id & (self.boss_user | self.other_user))
        action = user.with_user(self.hr_user).action_insight_handover()
        self.assertEqual((action['res_model'], action['context']['default_employee_id']), ('hcm.offboarding', self.staff.id))
        record = self.env['hcm.offboarding'].with_user(self.hr_user).with_context(action['context']).create({'successor_id': self.boss.id})
        record.action_scan()
        record.action_transfer_all()
        self.assertFalse(user._insight_open_work()[user.id])

@tagged(*TAGS)
class TestHcmRoles(HcmCase):

    def test_role_reach(self):
        staff, manager, sales, director = [new_test_user(self.env, f'sdm_{r}', groups=f'clickerp_roles.{r}') for r in ('role_hr', 'role_hr_manager', 'role_sales', 'role_director')]
        can = lambda user, model, op='read': self.env[model].with_user(user).has_access(op)  # noqa: E731
        self.assertTrue(can(staff, 'hcm.document') and can(staff, 'hcm.attendance.import', 'create') and can(staff, 'hcm.attendance.issue', 'write'))
        self.assertFalse(can(staff, 'hcm.policy') or can(staff, 'hcm.audit.log'))
        self.assertTrue(can(manager, 'hcm.policy', 'write') and can(manager, 'hcm.audit.log'))
        for user in (sales, director):
            self.assertFalse(can(user, 'hcm.policy') or can(user, 'hcm.audit.log') or can(user, 'hcm.offboarding') or can(user, 'hcm.attendance.import'))
            self.assertFalse(self.env['hcm.document'].with_user(user).search([]))
        with self.assertRaises(AccessError):
            self.staff.with_user(sales).read(['identification_id'])

    def test_ai_and_whatsapp_never_reach_hcm(self):
        from odoo.addons.clickerp_ai.models.ai_tools import BLOCKED_MODELS, EXTERNAL_BLOCKED_MODELS
        from odoo.addons.clickerp_wa_hub.models.binding import DENIED_PREFIXES
        for blocked in (BLOCKED_MODELS, EXTERNAL_BLOCKED_MODELS, DENIED_PREFIXES):
            self.assertIn('hcm.', blocked)

    def test_dashboard(self):
        self.staff.contract_date_end = fields.Date.today() + timedelta(days=20)
        manager = new_test_user(self.env, 'sdm_papan', groups='clickerp_roles.role_hr_manager')
        board = self.env['clickerp.dashboard'].with_user(manager)
        layout = board.get_layout('hr')
        self.assertIn('kpi_attendance_issues', layout['kpis'])
        self.assertIn('hr_expiring', layout['lists'])
        cards = ['kpi_attendance_issues', 'kpi_overtime', 'hr_expiring', 'hr_moves', 'hr_assets']
        data = board.get_data([{'code': c} for c in cards])
        data = data.get('widgets', data)
        for card in cards:
            self.assertIn(data[card]['status'], ('ok', 'empty'), card)
        self.assertIn('Karyawan Uji', str(data['hr_expiring']))

    def test_people_view(self):
        """Kartu yang datanya belum ada berstatus kosong, bukan nol. Staf SDM tidak mendapat sudut pandang pimpinan."""
        manager, staff = [new_test_user(self.env, f'sdm_pimpin_{r}', groups=f'clickerp_roles.{r}') for r in ('role_hr_manager', 'role_hr')]
        Board = self.env['clickerp.dashboard']
        layout = Board.with_user(manager).get_layout('people')
        self.assertEqual(layout['view'], 'people')
        self.assertEqual(len(layout['focus']), 6)
        self.assertNotIn('people', [v['id'] for v in Board.with_user(staff).get_layout()['views']])
        cards = [*layout['kpis'], *layout['lists'], *layout['focus']]
        data = Board.with_user(manager).get_data([{'code': c} for c in cards])['widgets']
        for card in cards:
            self.assertIn(data[card]['status'], ('ok', 'empty'), card)
        empty = self.env['res.company'].create({'name': 'Kosong Papan Uji'})
        manager.company_ids |= empty
        alone = Board.with_user(manager).with_context(allowed_company_ids=empty.ids).get_data([{'code': c} for c in ('kpi_people_cost', 'hr_load', 'hr_scores', 'hr_training', 'hr_pulse')])['widgets']
        self.assertEqual({card: row['status'] for card, row in alone.items()}, dict.fromkeys(alone, 'empty'))

    def test_my_space_with_every_module(self):
        data = self.env['hcm.my.space'].with_user(self.staff_user).get_data()
        self.assertNotIn('error', [s['status'] for s in data['sections']])
        self.assertEqual(data['sections'][-1]['key'], 'help')


@tagged(*TAGS)
class TestHcmInsights(HcmCase):

    def rows(self, code, record):
        rule = self.env['clickerp.insight.rule'].sudo().search([('code', '=', code)])
        self.env['clickerp.insight.engine'].sudo()._evaluate(rule, record)
        return self.env['clickerp.insight'].sudo().search([('rule_id', '=', rule.id), ('res_id', '=', record.id)])

    def test_rules_are_active_and_pass_their_own_tests(self):
        rules = self.env['clickerp.insight.rule'].sudo().search([('code', 'in', HCM_RULES)])
        self.assertEqual(sorted(rules.mapped('code')), sorted(HCM_RULES))
        self.assertEqual(set(rules.mapped('state')), {'active'})

    def test_contract_reaches_hr_only_until_decided(self):
        self.staff.contract_date_end = fields.Date.today() + timedelta(days=5)
        people = self.rows('hcm_contract_expiring', self.staff).user_id
        self.assertIn(self.hr_user, people)
        self.assertFalse(people & (self.staff_user | self.boss_user | self.finance))

    def test_own_attendance_nudge(self):
        issue = self.env['hcm.attendance.issue'].sudo().create({'key': 'uji:1', 'employee_id': self.staff.id, 'company_id': self.company.id, 'date': fields.Date.today() - timedelta(days=2), 'kind': 'open', 'note': 'Masuk 08.00'})
        self.assertEqual(self.rows('hcm_attendance_anomaly_nudge', issue).user_id, self.staff_user)

    def test_overdue_asset_reminds_the_holder(self):
        gear = self.env['maintenance.equipment'].create({'name': 'Laptop Uji'})
        handover = self.env['hcm.asset.handover'].create({'equipment_id': gear.id, 'employee_id': self.staff.id, 'date_out': date(2024, 1, 5), 'date_due': fields.Date.today() - timedelta(days=1)})
        self.assertEqual(self.rows('hcm_asset_return_overdue', handover).user_id, self.staff_user)

    def test_substitute_receives_what_the_boss_would(self):
        self.env['clickerp.approval.delegation'].create({'user_id': self.boss_user.id, 'substitute_id': self.other_user.id, 'date_from': fields.Date.today() - timedelta(days=1), 'date_to': fields.Date.today() + timedelta(days=1), 'reason': 'Cuti'})
        self.assertIn(self.other_user, self.env['clickerp.insight.engine'].sudo()._stand_ins(self.boss_user))


@tagged(*TAGS)
class TestHcmSaleControl(HcmCase):

    def test_order_gate_uses_the_substitute(self):
        """Pengganti berlaku di mesin persetujuan yang sama dengan yang dipakai penjualan."""
        category = self.env['clickerp.approval.category'].create({'name': 'Kendali Uji', 'approver_ids': [(0, 0, {'user_id': self.boss_user.id, 'required': True})]})
        partner = self.env['res.partner'].create({'name': 'Pelanggan Uji'})
        order = self.env['sale.order'].create({'partner_id': partner.id})
        self.env['clickerp.approval.delegation'].create({'user_id': self.boss_user.id, 'substitute_id': self.other_user.id, 'date_from': fields.Date.today() - timedelta(days=1), 'date_to': fields.Date.today() + timedelta(days=1), 'reason': 'Cuti'})
        request = self.env['clickerp.approval.request'].create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.staff_user.id, 'res_model': 'sale.order', 'res_id': order.id})
        request.with_user(self.staff_user).action_confirm()
        self.assertEqual(request.sudo().approver_ids.user_id, self.other_user)
