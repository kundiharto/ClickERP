from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, LockError, UserError, ValidationError
from odoo.tests import Form, tagged

from odoo.addons.clickerp_customer_protection.models.protection import internal

from .common import SalesCase


@tagged('post_install', '-at_install')
class TestAllocation(SalesCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Decision, cls.Compare = cls.env['clickerp.allocation.decision'], cls.env['clickerp.allocation.compare']
        cls.policy.write({'base_mode': 'fixed', 'base_points': 10, 'least_share': 0, 'most_share': 100, 'shadow_since': fields.Datetime.now() - timedelta(days=30)})
        cls.sales = (cls.ani, cls.budi, cls.citra)

    def ask(self, name='PT Baru', owner=None, lines=('Alat',), **vals):
        return self.env['pi.inquiry'].create({'customer_name': name if not vals.get('partner_id') else False, 'company_id': self.company.id, 'owner_id': (owner or self.ani).id, 'line_ids': [Command.create({'name': line}) for line in lines], **vals})

    def decide(self, *args, **vals):
        inquiry = self.ask(*args, **vals)
        self.env.flush_all()
        self.env.invalidate_all()
        return self.Decision._decide(inquiry, self.policy)

    def why(self, decision, user):
        return decision.candidate_ids.filtered(lambda c: c.user_id == user).why

    def run_cron(self):
        with patch.object(self.env.registry['ir.cron'], '_commit_progress', lambda *args, **kwargs: 100.0):
            self.Decision._cron_decide()

    # ------------------------------------------------------------------ skenario wajib
    def test_1_a_new_prospect_gets_a_reasoned_proposal(self):
        decision = self.decide('PT Serba Baru', owner=self.citra)
        self.assertEqual(decision.outcome, 'picked')
        self.assertIn(decision.picked_id, self.ani | self.budi | self.citra)
        self.assertIn('dari 3 calon', decision.reason)
        self.assertEqual(decision.candidate_ids.user_id, self.ani | self.budi | self.citra)
        self.assertEqual(decision.policy_version, self.policy.version)
        self.assertEqual(decision.settings['perf_push'], '3')
        self.assertEqual(len(decision.settings['curve']), 7)
        self.assertEqual(decision.inquiry_id.owner_id, self.citra, 'Bayangan tidak mengganti siapa pun')
        self.assertEqual(decision.inquiry_id.lead_id.user_id, self.citra)

    def test_2_the_best_but_full_gets_nothing(self):
        for user, score in ((self.ani, 95), (self.budi, 85)):
            self.env['clickerp.sales.index'].sudo().create({'user_id': user.id, 'company_id': self.company.id, 'date': self.today, 'score': score, 'scored': True, 'confidence': 'high'})
        self.env['crm.lead'].create([{'name': f'P{n}', 'type': 'opportunity', 'user_id': self.ani.id, 'company_id': self.company.id} for n in range(10)])
        self.profile(self.ani).sudo().credit = 0.7
        decision = self.decide(owner=self.citra)
        self.assertEqual(self.why(decision, self.ani), 'full')
        self.assertIn(decision.picked_id, self.budi | self.citra)
        self.assertEqual(self.profile(self.ani).credit, 0.7, 'Jatahnya tidak hilang karena sedang penuh')

    def test_3_equal_sales_take_turns(self):
        picked = [self.decide(f'PT Rata {n}', owner=self.ani).picked_id for n in range(9)]
        self.assertEqual({user: picked.count(user) for user in self.sales}, dict.fromkeys(self.sales, 3))

    def test_12_one_inquiry_one_decision(self):
        inquiry = self.ask()
        self.assertTrue(self.Decision._decide(inquiry, self.policy))
        self.assertFalse(self.Decision._decide(inquiry, self.policy))
        self.assertEqual(self.Decision.search_count([('inquiry_id', '=', inquiry.id)]), 1)
        self.assertAlmostEqual(sum(self.Capacity.search([('company_id', '=', self.company.id)]).mapped('credit')), 0, 9, 'Jatah tidak dibulatkan, supaya jumlahnya tidak bergeser')

    def test_12_locked_rules_are_tried_again_later(self):
        inquiry = self.ask()
        with patch.object(self.env.registry['clickerp.allocation.policy'], 'lock_for_update', side_effect=LockError('dipakai')):
            self.run_cron()
        self.assertFalse(self.Decision.search([('inquiry_id', '=', inquiry.id)]))
        self.run_cron()
        self.assertEqual(self.Decision.search([('inquiry_id', '=', inquiry.id)]).outcome, 'picked')

    # ------------------------------------------------------------------ antrean
    def test_the_shadow_carries_its_own_load(self):
        """Beban dihitung seandainya usulannya dijalankan, bukan menurut siapa yang kebetulan menanganinya."""
        for n in range(6):
            self.decide(f'PT Beban {n}', owner=self.ani)
        last = self.decide('PT Beban Akhir', owner=self.ani)
        used = {c.user_id: c.used for c in last.candidate_ids if c.user_id in self.ani | self.budi | self.citra}
        self.assertEqual(set(used.values()), {20.0})

    def test_load_follows_the_proposal_whoever_recorded_it(self):
        """Admin yang mencatat Inquiry bukan anggota tim, tetapi usulannya tetap menambah beban calonnya."""
        for n in range(6):
            self.decide(f'PT Dicatat Admin {n}', owner=self.boss)
        last = self.decide('PT Dicatat Admin Akhir', owner=self.boss)
        self.assertEqual({c.used for c in last.candidate_ids}, {20.0})

    def test_handler_follows_the_transfer(self):
        self.profile(self.budi).sudo().receives = self.profile(self.citra).sudo().receives = False
        decision = self.decide(owner=self.boss)
        self.assertEqual((decision.picked_id, decision.handler_id, decision.same), (self.ani, self.boss, False))
        decision.inquiry_id.lead_id.user_id = self.budi
        self.assertEqual((decision.handler_id, decision.first_owner_id), (self.budi, self.boss))
        decision.inquiry_id.lead_id.user_id = self.boss
        decision.inquiry_id.owner_id = self.ani
        self.assertTrue(decision.same)
        self.env.flush_all()
        self.assertEqual(self.Compare.search([('decision_id', '=', decision.id), ('side', '=', 'actual')]).user_id, self.ani)

    def test_two_inquiries_on_one_opportunity(self):
        first = self.decide(owner=self.boss)
        credits = {p.id: p.credit for p in self.Capacity.search([('company_id', '=', self.company.id)])}
        second = self.decide(lead_id=first.inquiry_id.lead_id.id, owner=self.boss)
        self.assertEqual((second.outcome, second.picked_id), ('owned', first.picked_id))
        self.assertEqual({p.id: p.credit for p in self.Capacity.search([('company_id', '=', self.company.id)])}, credits)

    def test_an_opportunity_worked_on_for_weeks(self):
        lead = self.env['crm.lead'].create({'name': 'Lama', 'partner_name': 'PT Lama', 'user_id': self.citra.id, 'company_id': self.company.id})
        self.env.flush_all()
        self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - interval '20 days' WHERE id = %s", [lead.id])
        self.env.invalidate_all()
        decision = self.decide(lead_id=lead.id, owner=self.ani)
        self.assertEqual((decision.outcome, decision.picked_id), ('owned', self.citra))

    def test_a_big_request_uses_two_turns(self):
        self.policy.complex_amount = 1000
        decision = self.decide(budget=5000)
        self.assertEqual(decision.cost, 2)
        self.assertAlmostEqual(sum(self.Capacity.search([('company_id', '=', self.company.id)]).mapped('credit')), 0)
        self.assertLess(self.profile(decision.picked_id).credit, -1)

    def test_cron_only_reads_new_customer_inquiries(self):
        self.policy.shadow_since = fields.Datetime.now() - timedelta(minutes=1)
        old, new, cancelled = self.ask('PT Lama'), self.ask('PT Masuk'), self.ask('PT Batal')
        cancelled._set_state('cancelled')
        self.env.flush_all()
        self.env.cr.execute("UPDATE pi_inquiry SET create_date = create_date - interval '2 days' WHERE id = %s", [old.id])
        self.env.invalidate_all()
        self.run_cron()
        self.assertEqual(self.Decision.search([('company_id', '=', self.company.id)]).inquiry_id, new)
        self.run_cron()
        self.assertEqual(self.Decision.search_count([('company_id', '=', self.company.id)]), 1)

    def test_switched_off_does_nothing(self):
        self.policy.mode = 'manual'
        self.ask()
        self.run_cron()
        self.assertFalse(self.Decision.search([('company_id', '=', self.company.id)]))
        self.policy.mode = 'shadow'
        self.assertGreater(self.policy.shadow_since, fields.Datetime.now() - timedelta(minutes=1), 'Yang masuk selagi mati tidak ikut dihitung')
        self.assertEqual(self.policy.review_on, self.today + timedelta(days=14))

    def test_one_failure_does_not_stop_the_rest(self):
        bad, good = self.ask('PT Rusak'), self.ask('PT Baik')
        real = type(self.Decision)._ask

        def ask(this, inquiry, policy):
            if inquiry.id == bad.id:
                raise ValueError('rusak')
            return real(this, inquiry, policy)
        with patch.object(type(self.Decision), '_ask', ask), self.assertLogs('odoo.addons.clickerp_sales_allocation.models.allocation', 'ERROR'):
            self.run_cron()
        self.assertEqual(self.Decision.search([('inquiry_id', '=', bad.id)]).outcome, 'error')
        self.assertEqual(self.Decision.search([('inquiry_id', '=', good.id)]).outcome, 'picked')
        self.env.cr.execute("UPDATE clickerp_allocation_decision SET write_date = write_date - interval '2 hours'")
        self.env.invalidate_all()
        self.run_cron()
        self.assertEqual(self.Decision.search([('inquiry_id', '=', bad.id)]).outcome, 'picked', 'Yang gagal dicoba lagi')

    # ------------------------------------------------------------------ syarat
    def test_reasons_for_being_left_out(self):
        self.profile(self.ani).sudo().write({'paused_until': self.today + timedelta(days=3), 'pause_reason': 'Pameran'})
        self.profile(self.budi).sudo().receives = False
        decision = self.decide()
        self.assertEqual((self.why(decision, self.ani), self.why(decision, self.budi)), ('away', 'off'))
        self.assertIn('Pameran', decision.candidate_ids.filtered(lambda c: c.user_id == self.ani).note)
        self.assertEqual(decision.picked_id, self.citra)
        self.profile(self.citra).sudo().receives = False
        decision = self.decide('PT Sepi')
        self.assertEqual((decision.outcome, bool(decision.picked_id)), ('nobody', False))

    def test_a_leader_divides_and_does_not_receive(self):
        self.team.write({'crm_team_member_ids': [Command.create({'user_id': self.lead_user.id})]})
        self.assertFalse(self.Capacity._ensure(self.company).filtered(lambda p: p.user_id == self.lead_user).receives)

    def test_daily_limit(self):
        self.policy.daily_max = 1
        self.assertEqual({self.decide(f'PT Harian {n}').picked_id for n in range(3)}, set(self.sales))
        self.assertEqual(self.decide('PT Harian 4').outcome, 'nobody')
        self.profile(self.budi).sudo().daily_max = 2
        self.assertEqual(self.decide('PT Harian 5').picked_id, self.budi)

    def test_refused_by_the_customer(self):
        partner = self.env['res.partner'].create({'name': 'PT Pilih-Pilih', 'is_company': True})
        partner.sudo().owner_refused_ids = self.ani | self.budi
        decision = self.decide(partner_id=partner.id)
        self.assertEqual((self.why(decision, self.ani), decision.picked_id), ('refused', self.citra))

    # ------------------------------------------------------------------ yang tidak dibagi
    def _customer(self, owner, name='PT Langganan'):
        partner = self.env['res.partner'].create({'name': name, 'is_company': True, 'user_id': owner.id})
        self.env.flush_all()
        old = fields.Datetime.now() - timedelta(days=90)
        self.env.cr.execute('UPDATE res_partner SET create_date = %s WHERE id = %s', [old, partner.id])
        self.env.cr.execute("UPDATE clickerp_ownership_history SET changed_at = %s WHERE res_model = 'res.partner' AND res_id = %s", [old, partner.id])
        self.env.invalidate_all()
        return partner

    def test_a_protected_customer_stays(self):
        partner = self._customer(self.budi)
        internal(self.env['clickerp.customer.protection'].sudo()).create({'partner_id': partner.id, 'company_id': self.company.id, 'basis': 'deal', 'note': 'kontrak', 'owner_id': self.budi.id, 'date_from': self.today - timedelta(days=5), 'date_to': self.today + timedelta(days=60)})
        decision = self.decide(partner_id=partner.id, owner=self.budi)
        self.assertEqual((decision.outcome, decision.picked_id, len(decision.candidate_ids)), ('owned', self.budi, 0))
        self.assertTrue(decision.same)
        self.assertFalse(any(self.Capacity.search([('company_id', '=', self.company.id)]).mapped('credit')), 'Pelanggan lama tidak memakai jatah')

    def test_its_own_quotation_is_no_protection(self):
        """Pekerjaan terjadwalnya bisa tertunda, dan penawarannya sudah terkirim lebih dulu."""
        partner = self._customer(self.budi, 'PT Cepat Ditawari')
        inquiry = self.ask(partner_id=partner.id, owner=self.budi)
        order = self.quote(self.budi, lead=inquiry.lead_id, partner_id=partner.id)
        self.env['clickerp.customer.protection']._sync(partner, self.company)
        self.env.flush_all()
        self.env.cr.execute("UPDATE pi_inquiry SET create_date = create_date - interval '1 hour' WHERE id = %s", [inquiry.id])
        self.env.invalidate_all()
        self.assertEqual(partner.protection_ids.order_id, order)
        self.assertEqual(self.Decision._decide(inquiry, self.policy).outcome, 'picked')

    def test_an_unprotected_customer_follows_the_setting(self):
        partner = self._customer(self.budi, 'PT Lama Sepi')
        self.assertEqual(self.decide(partner_id=partner.id).outcome, 'picked')
        self.policy.owned_rule = 'any'
        partner = self._customer(self.budi, 'PT Lama Sepi Dua')
        decision = self.decide(partner_id=partner.id)
        self.assertEqual((decision.outcome, decision.picked_id), ('owned', self.budi))

    def test_owner_set_by_this_inquiry_is_not_an_old_owner(self):
        self.policy.owned_rule = 'any'
        inquiry = self.ask('PT Kontak Baru', owner=self.ani)
        inquiry._create_contact()
        self.assertEqual(self.Decision._decide(inquiry, self.policy).outcome, 'picked')

    def test_a_contact_made_just_before_is_new(self):
        self.policy.owned_rule = 'any'
        partner = self.env['res.partner'].create({'name': 'PT Baru Semenit', 'is_company': True, 'user_id': self.ani.id})
        self.env.flush_all()
        self.env.cr.execute("UPDATE res_partner SET create_date = create_date - interval '1 minute' WHERE id = %s", [partner.id])
        self.env.cr.execute("UPDATE clickerp_ownership_history SET changed_at = changed_at - interval '1 minute' WHERE res_model = 'res.partner' AND res_id = %s", [partner.id])
        self.env.invalidate_all()
        self.assertEqual(self.decide(partner_id=partner.id).outcome, 'picked')

    def test_second_request_while_the_first_is_open(self):
        partner = self._customer(self.env['res.users'], 'PT Dua Kali')
        self.ask(partner_id=partner.id, owner=self.citra)
        self.env.flush_all()
        self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - interval '1 day' WHERE partner_id = %s", [partner.id])
        self.env.invalidate_all()
        decision = self.decide(partner_id=partner.id)
        self.assertEqual((decision.outcome, decision.picked_id), ('owned', self.citra))

    def test_same_phone_is_the_same_person(self):
        first = self.ask('Pak Joko', owner=self.budi, phone='0812 3456 7890')
        self.env.flush_all()
        self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - interval '1 day' WHERE id = %s", [first.lead_id.id])
        self.env.invalidate_all()
        decision = self.decide('Joko Susilo', phone='+62 812-3456-7890')
        self.assertEqual((decision.outcome, decision.picked_id), ('owned', self.budi))

    def test_a_market_project_goes_to_its_holder(self):
        project = self.env['clickerp.market.project'].with_user(self.citra).create({'name': 'Pengadaan Lab', 'company_id': self.company.id}).sudo()
        inquiry = self.ask(owner=self.ani)
        inquiry.market_project_id = project
        self.assertEqual(self.Decision._decide(inquiry, self.policy).mapped(lambda d: (d.outcome, d.picked_id)), [('project', self.citra)])
        self.policy.project_rule = False
        inquiry = self.ask('PT Proyek Dua', owner=self.ani)
        inquiry.market_project_id = project
        self.assertEqual(self.Decision._decide(inquiry, self.policy).outcome, 'picked')

    # ------------------------------------------------------------------ aturan khusus
    def _rule(self, users, **vals):
        return self.env['clickerp.allocation.rule'].create({'name': 'Bidang', 'company_id': self.company.id, 'user_ids': users.ids, **vals})

    def test_only_those_who_hold_the_field(self):
        self._rule(self.budi, keywords='gas detector, H2S', kind='must')
        decision = self.decide(lines=('Portable H2S meter',))
        self.assertEqual((decision.picked_id, self.why(decision, self.ani)), (self.budi, 'rule'))
        self.assertEqual({self.why(self.decide('PT Lain', lines=('Kertas pH2Slow',)), user) for user in self.sales}, {'ok'}, 'Harus satu kata utuh')

    def test_preferred_people_get_more(self):
        self._rule(self.citra, places='surabaya', kind='prefer')
        self.policy.prefer_boost = 100
        decision = self.decide(location='Pabrik di Surabaya')
        share = {c.user_id: c.share for c in decision.candidate_ids}
        self.assertAlmostEqual(share[self.citra], 50)
        self.assertEqual(decision.picked_id, self.citra)
        self.assertIn('memegang bidangnya', decision.reason)

    def test_a_rule_needs_a_condition(self):
        with self.assertRaises(ValidationError):
            self._rule(self.budi, keywords=' , ')

    # ------------------------------------------------------------------ hak
    def test_who_sees_and_who_changes(self):
        decision = self.decide()
        self.assertTrue(decision.with_user(self.boss).reason)
        with self.assertRaises(AccessError):
            decision.with_user(self.boss).write({'reason': 'diubah'})
        with self.assertRaises(AccessError):
            self.Decision.with_user(self.boss).create({'inquiry_id': self.ask('PT X').id, 'company_id': self.company.id, 'asked_at': fields.Datetime.now(), 'outcome': 'picked'})
        for model in ('decision', 'candidate', 'compare', 'rule', 'simulation'):
            with self.assertRaises(AccessError):
                self.env[f'clickerp.allocation.{model}'].with_user(self.ani).search([])
        with self.assertRaises(AccessError):
            self.profile(self.ani).with_user(self.ani).read(['credit'])
        with self.assertRaises(AccessError):
            self.profile(self.ani).with_user(self.boss).write({'credit': 5})
        with self.assertRaises(AccessError):
            self.profile(self.ani).with_user(self.ani).write({'receives': False})
        self.profile(self.ani).with_user(self.boss).write({'receives': False, 'daily_max': 3})

    def test_sales_create_as_usual(self):
        self.ani.write({'group_ids': [Command.link(self.env.ref('clickerp_pi_core.group_pi_sales').id)]})
        with patch.object(self.env.registry['ir.cron'], '_trigger') as trigger:
            inquiry = self.env['pi.inquiry'].with_user(self.ani).create({'customer_name': 'PT Dibuat Sales', 'company_id': self.company.id})
        self.assertTrue(trigger.called)
        self.assertEqual(inquiry.owner_id, self.ani)

    def test_the_manager_is_guided(self):
        decision = self.decide()
        guides = self.env['clickerp.guide.service'].with_user(self.boss).for_record(decision._name, decision.id, False)
        self.assertIn('Usulan ini hanya dicatat', [g['title'] for g in guides])

    def test_the_comparison(self):
        decision = self.decide(owner=self.ani)
        self.env.flush_all()
        rows = self.Compare.with_user(self.boss).search([('decision_id', '=', decision.id)])
        self.assertEqual({r.side: r.user_id for r in rows}, {'actual': self.ani, 'proposed': decision.picked_id})

    def test_the_manager_is_reminded_once(self):
        self.policy.review_on = self.today
        self.Decision._remind(self.company)
        self.Decision._remind(self.company)
        self.assertEqual(self.policy.activity_ids.user_id, self.boss)
        self.assertEqual(len(self.policy.activity_ids), 1)

    # ------------------------------------------------------------------ simulasi
    def _joined_long_ago(self, users):
        self.env['crm.lead'].create([{'name': 'Awal', 'user_id': user.id, 'company_id': self.company.id} for user in users])
        self.env.flush_all()
        self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - interval '60 days' WHERE company_id = %s AND name = 'Awal'", [self.company.id])
        self.env.invalidate_all()

    def test_simulation_reads_only(self):
        inquiries = self.env['pi.inquiry'].concat(*(self.ask(f'PT Simulasi {n}', owner=self.ani) for n in range(9)))
        self._joined_long_ago(self.budi | self.citra)
        simulation = self.env['clickerp.allocation.simulation'].with_user(self.boss).create({})
        self.assertEqual((simulation.perf_push, simulation.most_share), ('3', 100))
        simulation.action_run()
        self.assertEqual((simulation.split, simulation.kept, simulation.nobody), (9, 0, 0))
        self.assertEqual({line.user_id: (line.actual, line.proposed) for line in simulation.line_ids if line.user_id in self.ani | self.budi | self.citra}, {self.ani: (9, 3), self.budi: (0, 3), self.citra: (0, 3)})
        self.assertEqual((simulation.top_actual, round(simulation.top_proposed)), (100, 33))
        self.assertEqual(inquiries.owner_id, self.ani)
        self.assertFalse(self.Decision.search([('company_id', '=', self.company.id)]))
        self.assertFalse(any(self.Capacity.search([('company_id', '=', self.company.id)]).mapped('credit')))
        self.assertTrue(simulation.fresh)
        simulation.daily_max = 4
        self.assertFalse(simulation.fresh)
        with self.assertRaises(UserError):
            simulation.action_apply()
        simulation.action_run()
        simulation.action_apply()
        self.assertEqual(self.policy.daily_max, 4)

    def test_simulation_and_shadow_agree(self):
        """Inquiry yang sama harus dianggap dibagi, atau tidak dibagi, oleh keduanya."""
        project = self.env['clickerp.market.project'].with_user(self.citra).create({'name': 'Pengadaan Uji', 'company_id': self.company.id}).sudo()
        deal, plain = self._customer(self.budi, 'PT Sepakat'), self._customer(self.budi, 'PT Tanpa Lindungan')
        internal(self.env['clickerp.customer.protection'].sudo()).create({'partner_id': deal.id, 'company_id': self.company.id, 'basis': 'deal', 'note': 'kontrak', 'owner_id': self.budi.id, 'date_from': self.today - timedelta(days=5), 'date_to': self.today + timedelta(days=60)})
        quoted = self._customer(self.budi, 'PT Pernah Ditawari')
        order = self.quote(self.budi, partner_id=quoted.id)
        self.env.flush_all()
        self.env.cr.execute("UPDATE sale_order SET create_date = create_date - interval '3 days', date_order = date_order - interval '3 days' WHERE id = %s", [order.id])
        self.env.cr.execute("UPDATE clickerp_quotation_version SET sent_at = sent_at - interval '3 days' WHERE order_id = %s", [order.id])
        self.env.invalidate_all()
        self.env['clickerp.customer.protection']._sync(quoted, self.company)
        self._joined_long_ago(self.ani | self.budi | self.citra)
        asks = [self.ask('PT A', owner=self.boss, phone='0811 2222 3333'), self.ask(partner_id=deal.id), self.ask(partner_id=plain.id), self.ask(partner_id=quoted.id), self.ask('PT Proyek')]
        asks[4].market_project_id = project
        self.env.flush_all()
        self.env.cr.execute("UPDATE pi_inquiry SET create_date = create_date - interval '1 minute' WHERE id = %s", [asks[0].id])
        self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - interval '1 minute' WHERE id = %s", [asks[0].lead_id.id])
        self.env.invalidate_all()
        asks.append(self.ask('Bu A', phone='+62 811-2222-3333'))
        self.env.flush_all()
        self.env.invalidate_all()
        simulation = self.env['clickerp.allocation.simulation'].create({})
        simulation.action_run()
        outcomes = [self.Decision._decide(ask, self.policy).outcome for ask in asks]
        self.assertEqual(outcomes, ['picked', 'owned', 'picked', 'owned', 'project', 'owned'])
        self.assertEqual((simulation.split, simulation.kept), (2, 4))
        self.assertEqual(sum(simulation.line_ids.mapped('actual')), 2, 'Yang ditangani di luar daftar tetap dihitung')
        self.assertIn(self.boss, simulation.line_ids.filtered(lambda l: not l.joins).user_id)

    def test_simulation_knows_when_people_joined(self):
        inquiries = self.env['pi.inquiry'].concat(*(self.ask(f'PT Dulu {n}', owner=self.ani) for n in range(6)))
        joined = self.ask('PT Pertama Budi', owner=self.budi)
        self.env.flush_all()
        for rows, days in ((inquiries, 20), (joined, 5)):
            self.env.cr.execute("UPDATE pi_inquiry SET create_date = create_date - %s * interval '1 day' WHERE id = ANY(%s)", [days, rows.ids])
            self.env.cr.execute("UPDATE crm_lead SET create_date = create_date - %s * interval '1 day' WHERE id = ANY(%s)", [days, rows.lead_id.ids])
        self.env.invalidate_all()
        simulation = self.env['clickerp.allocation.simulation'].create({})
        simulation.action_run()
        self.assertEqual({line.user_id: line.proposed for line in simulation.line_ids if line.user_id in self.budi | self.citra}, {self.budi: 1, self.citra: 0})

    def test_simulation_range(self):
        with self.assertRaises(ValidationError):
            self.env['clickerp.allocation.simulation'].create({'date_from': self.today, 'date_to': self.today - timedelta(days=1)})

    # ------------------------------------------------------------------ dari usulan yang keliru ke aturan khusus
    def rule_form(self, decision):
        action = decision.with_user(self.boss).action_make_rule()
        return Form(self.env[action['res_model']].with_user(self.boss).with_context(action['context']))

    def test_a_wrong_proposal_becomes_a_rule(self):
        """Isian yang tersisa hanya memangkas katanya. Kotanya tidak ikut, karena semua syarat harus terpenuhi."""
        self.customer.city = 'Surabaya'
        self.profile(self.citra).receives = False
        decision = self.decide(partner_id=self.customer.id, owner=self.citra, lines=('Detektor gas H2S', 'Selang'))
        self.assertTrue(decision.can_make_rule)
        form = self.rule_form(decision)
        self.assertEqual((form.name, form.keywords, form.places, form.kind), ('Detektor gas H2S', 'Detektor gas H2S, Selang', False, 'prefer'))
        self.assertEqual(form.user_ids[:], self.citra)
        rule = form.save()
        self.assertEqual(rule.company_id, self.company)
        self.profile(self.citra).receives = True
        later = self.decide('PT Lain', owner=self.ani, lines=('Detektor gas H2S',))
        self.assertGreater(later.candidate_ids.filtered(lambda c: c.user_id == self.citra).expertise, 1)

    def test_commas_do_not_split_a_need(self):
        """Koma memisahkan kata. "AC 1,5 PK" tidak boleh menjadi "5 PK", yang cocok dengan barang lain."""
        self.profile(self.citra).receives = False
        decision = self.decide(owner=self.citra, lines=('AC 1,5 PK', 'AC 1,5 PK', 'Kabel, 10 meter'))
        self.assertEqual(self.rule_form(decision).keywords, 'AC 1, Kabel')

    def test_only_a_differing_proposal_offers_it(self):
        self.profile(self.budi).receives = self.profile(self.citra).receives = False
        self.assertFalse(self.decide(owner=self.ani).can_make_rule, 'sama dengan kenyataannya')
        self.profile(self.ani).receives = False
        self.assertTrue(self.decide('PT Tanpa Calon', owner=self.ani).can_make_rule, 'belum ada yang bisa')
        with self.assertRaises(AccessError):
            self.decide('PT Ketiga', owner=self.citra).with_user(self.ani).action_make_rule()

    def test_an_existing_rule_is_opened_instead(self):
        """Ditolak oleh aturan yang sudah ada: aturan kedua tidak akan menolong, jadi yang lama yang dibuka."""
        rule = self.env['clickerp.allocation.rule'].create({'name': 'Gas', 'company_id': self.company.id, 'keywords': 'gas', 'kind': 'must', 'user_ids': [Command.set(self.budi.ids)]})
        self.env['clickerp.allocation.rule'].create({'name': 'Lain', 'company_id': self.company.id, 'keywords': 'pompa', 'kind': 'must', 'user_ids': [Command.set(self.budi.ids)]})
        decision = self.decide(owner=self.ani, lines=('Detektor gas',))
        self.assertEqual((decision.can_make_rule, decision.blocked_by_rule), (False, True))
        action = decision.with_user(self.boss).action_open_blocking_rule()
        self.assertEqual((action['res_model'], action['res_id']), ('clickerp.allocation.rule', rule.id))
        rule.active = False
        with self.assertRaises(UserError):
            decision.with_user(self.boss).action_open_blocking_rule()
