from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import SalesCase


class AssistCase(SalesCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Decision = cls.env['clickerp.allocation.decision']
        cls.policy.write({'base_mode': 'fixed', 'base_points': 10, 'least_share': 0, 'most_share': 100, 'shadow_since': fields.Datetime.now() - timedelta(days=30), 'mode': 'assist'})
        cls.policy.assist_since = fields.Datetime.now() - timedelta(days=1)
        cls.lead_user.group_ids |= cls.env.ref('clickerp_pi_core.group_pi_sales')

    def ask(self, name='PT Baru', owner=None, **vals):
        return self.env['pi.inquiry'].create({'customer_name': name, 'company_id': self.company.id, 'owner_id': (owner or self.citra).id, 'line_ids': [Command.create({'name': 'Alat', 'qty': 1})], **vals})

    def decide(self, *args, **vals):
        inquiry = self.ask(*args, **vals)
        self.env.flush_all()
        self.env.invalidate_all()
        return self.Decision._decide(inquiry, self.policy)

    def only(self, user):
        """Hanya satu orang yang menerima, supaya usulannya pasti."""
        for person in (self.ani, self.budi, self.citra):
            self.profile(person).receives = person == user


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestAssist(AssistCase):

    # ------------------------------------------------------------------ di Inquiry
    def test_the_proposal_is_shown_and_handed_over(self):
        self.only(self.ani)
        decision = self.decide()
        inquiry = decision.inquiry_id.with_user(self.boss).sudo(False)
        self.boss.group_ids |= self.env.ref('clickerp_pi_core.group_pi_sales')
        self.assertTrue(decision.pending)
        self.assertIn('Ani', inquiry.allocation_note)
        inquiry.action_allocation_accept()
        self.assertEqual((inquiry.owner_id, inquiry.lead_id.sudo().user_id), (self.ani, self.ani))
        self.assertEqual((decision.settled_id, decision.settled_by_id, decision.pending), (self.ani, self.boss, False))
        self.env.flush_all()
        history = self.env['clickerp.ownership.history'].search([('res_model', '=', 'crm.lead'), ('res_id', '=', inquiry.lead_id.id), ('kind', '=', 'owner')], order='id desc', limit=1)
        self.assertEqual((history.previous_owner_id, history.new_owner_id, history.changed_by_user_id), (self.citra, self.ani, self.boss), 'tercatat di riwayat PJ atas nama yang memutuskan')
        self.assertFalse(inquiry.allocation_note)
        self.assertIn('Ani', ' '.join(inquiry.sudo().message_ids.mapped('body')))
        self.assertEqual(inquiry.sudo().activity_ids.user_id, self.ani, 'penerimanya diberi tahu')
        with self.assertRaises(UserError):
            decision.with_user(self.boss).action_accept()

    def test_the_customer_contact_keeps_its_owner(self):
        self.only(self.ani)
        self.customer.user_id = self.citra
        inquiry = self.ask(partner_id=self.customer.id, customer_name=False)
        self.policy.owned_rule = 'protected'
        decision = self.Decision._decide(inquiry, self.policy)
        if decision.outcome == 'picked':
            decision.with_user(self.boss).action_accept()
        self.assertEqual(self.customer.user_id, self.citra, 'PJ kontak punya persetujuannya sendiri')

    def test_nothing_is_shown_outside_assist(self):
        self.only(self.ani)
        decision = self.decide()
        self.policy.mode = 'shadow'
        self.env.invalidate_all()
        self.assertFalse(decision.pending)
        with self.assertRaises(UserError):
            decision.with_user(self.boss).action_accept()

    def test_older_proposals_do_not_pile_up(self):
        self.only(self.ani)
        decision = self.decide()
        self.policy.mode = 'shadow'
        self.policy.mode = 'assist'
        self.env.invalidate_all()
        self.assertFalse(decision.pending, 'usulan dari masa bayangan tidak ikut menunggu')
        self.assertTrue(self.policy.assist_since)

    def test_the_same_person_needs_no_decision(self):
        self.only(self.citra)
        self.assertFalse(self.decide(owner=self.citra).pending)

    # ------------------------------------------------------------------ memilih yang lain
    def test_another_choice_moves_the_turn(self):
        self.profile(self.citra).receives = False
        decision = self.decide()
        first, other = decision.picked_id, (self.ani | self.budi) - decision.picked_id
        before = {user: self.profile(user).credit for user in first | other[:1]}
        decision.candidate_ids.filtered(lambda c: c.user_id == other[:1]).with_user(self.boss).action_choose()
        self.assertEqual((decision.inquiry_id.owner_id, decision.settled_id, decision.picked_id), (other[:1], other[:1], first), 'usulannya tetap tercatat apa adanya')
        self.assertAlmostEqual(self.profile(first).credit, before[first] + 1, 6, 'gilirannya dikembalikan')
        self.assertAlmostEqual(self.profile(other[:1]).credit, before[other[:1]] - 1, 6)

    def test_keeping_it_is_also_a_decision(self):
        self.only(self.ani)
        decision = self.decide()
        decision.with_user(self.boss).action_keep()
        self.assertEqual((decision.inquiry_id.owner_id, decision.settled_id, decision.pending), (self.citra, self.citra, False))
        self.assertFalse(decision.inquiry_id.activity_ids)

    def test_load_follows_who_really_got_it(self):
        self.only(self.ani)
        decision = self.decide()
        self.assertGreater(self.Decision._loads(self.company, self.ani.ids, self.ask('PT Lain'))[self.ani.id], 0)
        decision.with_user(self.boss).action_keep()
        self.assertEqual(self.Decision._loads(self.company, self.ani.ids, self.ask('PT Ketiga'))[self.ani.id], 0)

    # ------------------------------------------------------------------ siapa yang boleh
    def test_a_leader_decides_for_the_team_only(self):
        self.only(self.ani)
        mine = self.decide().inquiry_id.with_user(self.lead_user)
        self.assertIn('Ani', mine.allocation_note)
        mine.action_allocation_accept()
        self.assertEqual(mine.owner_id, self.ani)
        self.only(self.citra)
        other = self.decide('PT Tim Lain', owner=self.ani)
        self.assertFalse(other.inquiry_id.with_user(self.lead_user).allocation_note, 'Citra bukan anggota timnya')
        with self.assertRaises(AccessError):
            other.inquiry_id.with_user(self.lead_user).action_allocation_accept()

    def test_sales_see_nothing(self):
        seller = new_test_user(self.env, 'dibantu_sales', 'clickerp_pi_core.group_pi_sales,sales_team.group_sale_salesman_all_leads', name='Penjual', company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.only(self.ani)
        inquiry = self.decide().inquiry_id.with_user(seller)
        self.assertFalse(inquiry.allocation_note)
        with self.assertRaises(AccessError):
            inquiry.action_allocation_accept()

    # ------------------------------------------------------------------ banyak sekaligus, dan pengingat
    def test_several_at_once(self):
        self.only(self.ani)
        rows = self.decide('PT Satu') | self.decide('PT Dua')
        self.assertEqual(self.Decision.with_user(self.boss).search([('pending', '=', True), ('company_id', '=', self.company.id)]), rows)
        rows.with_user(self.boss).action_accept()
        self.assertEqual(rows.inquiry_id.owner_id, self.ani)
        self.assertFalse(self.Decision.search([('pending', '=', True), ('company_id', '=', self.company.id)]))

    def test_the_manager_is_told_once(self):
        self.only(self.ani)
        inquiry = self.ask()
        with patch.object(self.env.registry['ir.cron'], '_commit_progress', lambda *args, **kwargs: 100.0):
            self.Decision._cron_decide()
            self.assertEqual(len(self.policy.activity_ids), 1)
            self.ask('PT Kedua')
            self.Decision._cron_decide()
        self.assertEqual(len(self.policy.activity_ids), 1, 'satu pengingat, bukan satu per prospek')
        self.Decision.search([('pending', '=', True), ('company_id', '=', self.company.id)]).with_user(self.boss).action_accept()
        self.assertEqual(inquiry.owner_id, self.ani)
        self.assertFalse(self.policy.activity_ids, 'hilang sendiri setelah semuanya diputuskan')


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestCompareOptions(AssistCase):

    def simulation(self):
        for number in range(12):
            self.ask(f'PT Banding {number}', owner=self.ani)
        self.env.flush_all()
        return self.env['clickerp.allocation.simulation'].with_user(self.boss).create({})

    def test_options_match_single_runs(self):
        simulation = self.simulation()
        simulation.action_compare()
        self.assertGreaterEqual(len(simulation.option_ids), 4)
        self.assertEqual(len(simulation.option_ids.filtered('best')), 1)
        for option in simulation.option_ids:
            single = self.env['clickerp.allocation.simulation'].with_user(self.boss).create({'perf_push': option.perf_push, 'least_share': option.least_share, 'most_share': option.most_share, 'daily_max': option.daily_max})
            single.action_run()
            self.assertEqual((round(single.top_proposed), single.nobody), (round(option.top), option.nobody), option.name)

    def test_comparing_changes_no_rule(self):
        before = {name: self.policy[name] for name in ('perf_push', 'least_share', 'most_share', 'daily_max')}
        simulation = self.simulation()
        simulation.action_compare()
        simulation.option_ids[-1].action_use()
        self.assertEqual({name: self.policy[name] for name in before}, before)
        self.assertTrue(simulation.fresh, 'hasilnya langsung tampil dan siap dijadikan aturan')
        self.assertEqual(simulation.most_share, simulation.option_ids[-1].most_share)
        simulation.action_apply()
        self.assertEqual(self.policy.most_share, simulation.option_ids[-1].most_share)

    def test_the_best_leaves_nobody_behind(self):
        simulation = self.simulation()
        simulation.option_ids = [Command.create({'name': 'Terlalu ketat', 'perf_push': '0', 'least_share': 0, 'most_share': 100, 'daily_max': 1}), Command.create({'name': 'Longgar', 'perf_push': '0', 'least_share': 0, 'most_share': 100, 'daily_max': 0})]
        simulation.action_compare()
        strict, loose = simulation.option_ids
        self.assertEqual(len(simulation.option_ids), 2, 'susunan yang diketik sendiri tidak ditimpa')
        self.assertGreater(strict.nobody, loose.nobody)
        self.assertTrue(loose.best)
