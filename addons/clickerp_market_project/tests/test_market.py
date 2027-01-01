from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_market_project')
class TestMarket(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True})
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        sales = 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager,clickerp_pi_core.group_pi_sales'
        cls.ani, cls.budi, cls.citra = [new_test_user(cls.env, f'pasar_{n.lower()}', sales, name=n) for n in ('Ani', 'Budi', 'Citra')]
        cls.maya = new_test_user(cls.env, 'pasar_maya', f'{sales},sales_team.group_sale_manager', name='Maya')
        cls.rule = cls.env['clickerp.market.rule']._for(cls.company)
        cls.hospital, cls.contractor = cls.env['res.partner'].create([{'name': 'RSUD Harapan Jaya', 'is_company': True}, {'name': 'PT Karya Pemenang', 'is_company': True}])
        cls.env.cr.execute("UPDATE clickerp_market_project SET stage = 'cancelled'")      # contoh yang sudah ada di database
        cls.Project, cls.Match = cls.env['clickerp.market.project'], cls.env['clickerp.market.match']

    def project(self, user=None, **vals):
        return self.Project.with_user(user or self.ani).create({'name': 'Alat Laboratorium RSUD Harapan Jaya', 'end_user_id': self.hospital.id, 'city': 'Cirebon', 'need': 'spektrofotometer, sentrifus, inkubator', **vals})

    def verified(self, **vals):
        project = self.project(**vals)
        project.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'Rencana pengadaan', 'link': 'https://contoh.test/123'})]
        project.action_submit()
        project.with_user(self.maya).action_verify()
        return project

    def inquiry(self, user=None, text='Kami pemenang di RSUD Harapan Jaya, butuh spektrofotometer dan sentrifus', partner=None, **vals):
        partner = partner or self.contractor
        return self.env['pi.inquiry'].with_user(user or self.budi).create({'origin': 'customer', 'partner_id': partner.id, 'owner_id': (user or self.budi).id, 'note': text, 'line_ids': [Command.create({'name': 'Spektrofotometer', 'qty': 1})], **vals})

    # ------------------------------------------------------------------ mendaftar dan memeriksa
    def test_found_before_the_buyer_is_known(self):
        project = self.project()
        self.assertEqual((project.stage, project.first_touch_user_id, project.guard, project.verify_state), ('registered', self.ani, 'date', 'none'))
        self.assertFalse(project.winner_ids)
        with self.assertRaises(UserError):
            project.action_submit()         # belum ada bukti
        with self.assertRaises(AccessError):
            project.with_user(self.ani).write({'stage': 'qualified'})
        with self.assertRaises(AccessError):
            project.with_user(self.ani).write({'first_touch_user_id': self.budi.id})

    def test_two_business_proofs_or_one_official(self):
        project = self.project()
        project.evidence_ids = [Command.create({'kind': 'meeting', 'name': 'Rapat 1'})]
        with self.assertRaises(UserError):
            project.action_submit()
        project.evidence_ids = [Command.create({'kind': 'need', 'name': 'Daftar kebutuhan'})]
        project.action_submit()
        self.assertEqual((project.stage, project.verify_state, project.guard), ('checking', 'pending', 'temporary'))
        self.assertEqual(project.sudo().activity_ids.user_id, self.env.ref('sales_team.group_sale_manager').all_user_ids.filtered(lambda u: u in project.sudo().activity_ids.user_id))

    def test_nobody_verifies_their_own(self):
        project = self.project(user=self.maya)
        project.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        chief = new_test_user(self.env, 'pasar_doni', 'sales_team.group_sale_manager', name='Doni')
        project.action_submit()
        self.assertFalse(project.can_verify)
        with self.assertRaises(AccessError):
            project.action_verify()
        project.with_user(chief).action_verify()
        self.assertEqual((project.stage, project.guard, project.verified_by), ('qualified', 'full', chief))

    def test_more_proof_needed(self):
        project = self.project()
        project.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        project.action_submit()
        with self.assertRaises(UserError):
            project.with_user(self.maya).action_need_more()
        project.with_user(self.maya).verify_note = 'Tautannya tidak bisa dibuka'
        project.with_user(self.maya).action_need_more()
        self.assertEqual((project.stage, project.verify_state), ('registered', 'more'))

    def test_sleeping_is_no_way_around_the_check(self):
        project = self.project()
        project._sleep('uji')
        for step in ('action_develop', 'action_procure'):
            with self.assertRaises(UserError):
                getattr(project, step)()
        self.assertEqual(project.guard, 'date')
        project.action_reopen()
        self.assertEqual(project.stage, 'registered')

    def test_context_defaults_do_not_verify(self):
        project = self.Project.with_user(self.ani).with_context(default_verify_state='verified', default_stage='execution', default_verified_by=self.maya.id, default_first_touch_user_id=self.budi.id).create({'name': 'Lewat konteks', 'city': 'Solo', 'need': 'timbangan'})
        self.assertEqual((project.verify_state, project.stage, project.verified_by, project.first_touch_user_id), ('none', 'registered', self.env['res.users'], self.ani))

    def test_the_basis_is_locked_after_verification(self):
        project = self.verified()
        with self.assertRaises(AccessError):
            project.end_user_id = self.contractor
        project.with_user(self.maya).end_user_id = self.contractor
        project.need = 'spektrofotometer saja'

    def test_the_reviewer_keeps_the_task(self):
        project = self.project()
        project.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        project.action_submit()
        project.evidence_ids = [Command.create({'kind': 'meeting', 'name': 'tambahan', 'attachment_ids': [Command.create({'name': 'a.txt', 'raw': b'isi'})]})]
        project.value = 5
        self.assertTrue(project.sudo().activity_ids)
        self.assertEqual(project.evidence_ids.attachment_ids.with_user(self.maya).raw.content, b'isi')
        project.with_user(self.maya).action_verify()
        self.assertFalse(project.sudo().activity_ids)

    # ------------------------------------------------------------------ pemenang menghubungi sales lain
    def test_the_winner_calls_someone_else(self):
        project = self.verified()
        inquiry = self.inquiry()
        row = self.Match.search([('inquiry_id', '=', inquiry.id)])
        self.assertEqual((row.project_id, row.level, row.state), (project, 'high', 'open'))
        self.assertIn('Ani', inquiry.market_note)
        self.assertFalse(inquiry.market_project_id, 'tidak ditautkan tanpa keputusan orang')
        inquiry.action_market_link()
        self.assertEqual((inquiry.market_project_id.sudo(), inquiry.lead_id.sudo().market_project_id, inquiry.owner_id), (project.sudo(), project.sudo(), self.budi))
        self.assertEqual((project.first_touch_user_id, project.user_id), (self.ani, self.ani))
        self.assertIn(self.contractor, project.party_ids.partner_id)
        self.assertFalse(inquiry.market_note)
        with self.assertRaises(AccessError):
            project.with_user(self.budi).read(['need'])

    def test_not_this_project_is_not_asked_again(self):
        self.verified()
        inquiry = self.inquiry()
        inquiry.action_market_other()
        inquiry.note = 'Kami pemenang di RSUD Harapan Jaya, butuh spektrofotometer, sentrifus, dan inkubator'
        self.assertEqual(self.Match.search([('inquiry_id', '=', inquiry.id)]).state, 'other')

    def test_one_customer_other_purchase(self):
        project = self.verified()
        project.party_ids = [Command.create({'partner_id': self.contractor.id, 'role': 'winner', 'proven': True})]
        other = self.inquiry(text='Butuh kabel data untuk kantor kami', line_ids=[Command.create({'name': 'Kabel data', 'qty': 5})])
        self.assertFalse(other.market_project_id)
        self.assertNotIn('high', self.Match.search([('inquiry_id', '=', other.id)]).mapped('level'))

    def test_many_requests_for_one_project(self):
        project = self.verified()
        asks = [self.inquiry(user=user, partner=self.env['res.partner'].create({'name': f'PT Peserta {n}', 'is_company': True})) for n, user in enumerate((self.budi, self.citra))]
        for ask in asks:
            ask.action_market_link()
        self.assertEqual(len(project.sudo().inquiry_ids), 2)
        self.assertEqual(set(project.sudo().inquiry_ids.owner_id), {self.budi, self.citra})

    def test_request_that_came_first(self):
        inquiry = self.inquiry()
        self.assertFalse(inquiry.market_note)
        project = self.project()
        self.assertTrue(project.sudo().rematch)
        self.Project._cron_match()
        self.env.invalidate_all()
        self.assertEqual((self.Match.search([('inquiry_id', '=', inquiry.id)]).project_id, project.sudo().rematch), (project, False))

    def test_one_question_per_request(self):
        self.verified()
        inquiry = self.inquiry()
        self.assertFalse(self.Match.search([('lead_id', '=', inquiry.lead_id.id)]))

    def test_lead_shows_the_same_question(self):
        project = self.verified()
        self.contractor.city = 'Jakarta'
        lead = self.env['crm.lead'].with_user(self.budi).create({'name': 'Spektrofotometer dan sentrifus untuk RSUD Harapan Jaya', 'type': 'opportunity', 'partner_id': self.contractor.id, 'user_id': self.budi.id})
        self.assertIn('Ani', lead.market_note)
        lead.action_market_link()
        self.assertEqual(lead.sudo().market_project_id, project)
        self.assertFalse(lead.market_readable, 'tombolnya tidak ditawarkan bila isinya tidak terbuka')

    def test_the_present_holder_decides(self):
        self.verified()
        inquiry = self.inquiry()
        inquiry.sudo().owner_id = self.citra
        with self.assertRaises(AccessError):
            inquiry.action_market_link()
        inquiry.with_user(self.citra).action_market_link()
        self.assertTrue(inquiry.sudo().market_project_id)

    def test_closed_projects_are_no_longer_offered(self):
        project = self.verified()
        inquiry = self.inquiry()
        self.assertTrue(inquiry.market_note)
        project._go('cancelled')
        self.env.invalidate_all()
        self.assertFalse(inquiry.market_note)

    def test_strangers_cannot_decide(self):
        self.verified()
        row = self.Match.search([('inquiry_id', '=', self.inquiry().id)])
        with self.assertRaises(AccessError):
            row.with_user(self.citra).sudo(False).action_link()

    # ------------------------------------------------------------------ pendaftar ganda
    def test_two_people_register_the_same_project(self):
        first = self.project()
        second = self.project(user=self.budi, name='Pengadaan alat lab RSUD Harapan Jaya')
        row = self.Match.search([('kind', '=', 'twin')], limit=1)
        self.assertEqual(row.project_id | row.twin_id, first | second)
        second.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        second.action_submit()
        with self.assertRaises(AccessError):
            row.with_user(self.budi).action_link()
        row.with_user(self.maya).action_link()
        kept = first | second
        kept = kept.filtered(lambda p: p.stage != 'cancelled')
        self.assertEqual((len(kept), kept.first_touch_user_id), (1, self.ani), 'yang lebih dulu mencatat')
        self.assertIn(self.budi, kept.member_ids)
        gone = (first | second) - kept
        self.assertEqual(gone.sudo().merged_into_id, kept)
        with self.assertRaises(UserError):
            gone.with_user(self.maya).action_reopen()

    def test_the_second_registration_waits_for_the_decision(self):
        self.project()
        second = self.project(user=self.budi, name='Pengadaan alat lab RSUD Harapan Jaya')
        self.assertEqual(second.match_open, 1)
        self.assertTrue(second.match_view_ids)
        second.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        second.action_submit()
        with self.assertRaises(UserError):
            second.with_user(self.maya).action_verify()
        with self.assertRaises(AccessError):
            second.match_view_ids.action_other()        # bukan oleh pendaftarnya sendiri
        second.match_view_ids.with_user(self.maya).action_other()
        second.with_user(self.maya).action_verify()

    def test_merging_keeps_the_verified_one(self):
        first = self.project(tender_no=False)
        second = self.project(user=self.budi, name='Pengadaan alat lab RSUD Harapan Jaya', tender_no='RUP-998877', value=70)
        second.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        row = second.match_view_ids
        second.sudo()._judge.__self__.write({'verify_state': 'verified', 'stage': 'qualified'})
        row.with_user(self.maya).action_link()
        self.assertEqual((first.stage, second.stage, second.tender_no, second.first_touch_user_id), ('cancelled', 'qualified', 'RUP-998877', self.budi))
        self.assertIn(self.ani, second.sudo().member_ids)

    def test_merging_brings_the_tender_number(self):
        first, second = self.project(), self.project(user=self.budi, name='Pengadaan alat lab RSUD Harapan Jaya', tender_no='RUP-998877')
        second.match_view_ids.with_user(self.maya).action_link()
        self.assertEqual((first.tender_no, second.stage), ('RUP-998877', 'cancelled'))

    def test_same_tender_number_is_refused(self):
        self.project(tender_no='LPSE/2026/00123')
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.project(user=self.budi, name='Lain', tender_no='lpse 2026 00123')
            self.env.flush_all()

    # ------------------------------------------------------------------ paket
    def test_packages_have_their_own_owner_and_value(self):
        project = self.verified(value=900)
        project.package_ids = [Command.create({'name': 'Paket 1', 'need': 'spektrofotometer', 'value': 300, 'user_id': self.ani.id}), Command.create({'name': 'Paket 2', 'need': 'sentrifus', 'value': 500, 'user_id': self.ani.id})]
        self.assertEqual(project.value_total, 800)
        package = project.package_ids[0]
        package.with_user(self.maya).user_id = self.budi
        self.assertTrue(package.with_user(self.budi).has_access('write'))
        self.assertEqual(project.user_id, self.ani)
        with self.assertRaises(ValidationError):
            package.package_ids = [Command.create({'name': 'Terlalu dalam'})]

    def test_a_package_needs_the_right_to_its_parent(self):
        project = self.project()
        with self.assertRaises(AccessError):
            self.project(user=self.citra, name='Menumpang', parent_id=project.id)
        mine = self.project(user=self.citra, name='Punya sendiri', need='kabel', city='Kupang', end_user_id=False)
        with self.assertRaises(AccessError):
            mine.parent_id = project
        package = self.project(name='Paket 1', parent_id=project.id)
        package.with_user(self.maya).user_id = self.citra
        self.assertTrue(project.with_user(self.citra).has_access('read'))
        with self.assertRaises(AccessError):
            project.with_user(self.citra).need = 'x'

    # ------------------------------------------------------------------ tahap
    def test_name_change_keeps_the_old_name(self):
        project = self.project()
        project.name = 'Modernisasi Laboratorium RSUD'
        self.assertIn('Alat Laboratorium RSUD Harapan Jaya', project.aliases)

    def test_government_tender_needs_a_reference(self):
        project = self.project(segment='b2g')
        project.evidence_ids = [Command.create({'kind': 'meeting', 'name': str(n)}) for n in range(2)]
        project.action_submit()
        project.with_user(self.maya).action_verify()
        with self.assertRaises(UserError):
            project.action_procure()
        project.tender_no = 'RUP-556677'
        project.action_procure()
        self.env['clickerp.market.winner'].with_user(self.ani).create({'project_id': project.id, 'partner_id': self.contractor.id, 'source': 'pengumuman'}).action_confirm()
        self.assertEqual((project.stage, project.winner_ids), ('awarded', self.contractor))

    def test_cancelled_then_opened_again(self):
        project = self.verified()
        self.env['clickerp.market.reason'].with_user(self.ani).create({'project_id': project.id, 'kind': 'cancelled', 'reason': 'Anggaran dipotong'}).action_confirm()
        self.assertEqual((project.stage, project.guard), ('cancelled', 'credit'))
        project.action_reopen()
        self.assertEqual((project.stage, project.verify_state, project.first_touch_user_id), ('registered', 'none', self.ani))
        with self.assertRaises(UserError):
            project._go('awarded')

    def test_quiet_project_goes_to_sleep_but_not_away(self):
        project = self.verified()
        old = self.today - timedelta(days=self.rule.dormant_days + 1)
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_market_project SET last_touch = %s, review_on = %s WHERE id = %s', (old, old, project.id))
        self.env.invalidate_all()
        self.Project._cron_review()
        self.assertEqual(project.stage, 'dormant')
        self.assertTrue(project.sudo().activity_ids)
        project.sudo().activity_ids.unlink()
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_market_project SET review_on = %s WHERE id = %s', (old, project.id))
        self.env.invalidate_all()
        self.Project._cron_review()
        self.assertTrue(project.sudo().activity_ids, 'yang tidur tetap ditinjau berkala')
        project.action_develop()
        self.assertEqual(project.stage, 'development')

    def test_waiting_for_a_milestone_is_not_sleeping(self):
        project = self.verified(milestone='Anggaran turun', milestone_on=self.today + timedelta(days=200))
        old = self.today - timedelta(days=self.rule.dormant_days + 1)
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_market_project SET last_touch = %s, review_on = %s WHERE id = %s', (old, old, project.id))
        self.env.invalidate_all()
        self.Project._cron_review()
        self.assertEqual(project.stage, 'qualified')

    def test_order_moves_it_to_execution(self):
        project = self.verified()
        product = self.env['product.product'].create({'name': 'Alat', 'type': 'service', 'list_price': 100, 'taxes_id': [(5,)]})
        order = self.env['sale.order'].create({'partner_id': self.contractor.id, 'user_id': self.budi.id, 'market_project_id': project.id, 'order_line': [Command.create({'product_id': product.id})]})
        order.action_confirm()
        project.invalidate_recordset()
        self.assertEqual((project.stage, project.sold_total), ('execution', 100))
        self.assertEqual((order.user_id, project.first_touch_user_id), (self.budi, self.ani))
        order._action_cancel()
        self.assertEqual(project.stage, 'development', 'pesanan batal: mundur, bukan macet')

    def test_a_confirmed_order_follows_its_opportunity(self):
        project = self.verified()
        product = self.env['product.product'].create({'name': 'Alat', 'type': 'service', 'list_price': 100, 'taxes_id': [(5,)]})
        lead = self.env['crm.lead'].create({'name': 'Lama', 'type': 'opportunity', 'partner_id': self.contractor.id, 'user_id': self.budi.id})
        order = self.env['sale.order'].create({'partner_id': self.contractor.id, 'user_id': self.budi.id, 'opportunity_id': lead.id, 'order_line': [Command.create({'product_id': product.id})]})
        order.action_confirm()
        lead.market_project_id = project
        self.env.invalidate_all()
        self.assertEqual((order.market_project_id, project.stage, project.sold_total), (project, 'execution', 100))

    def test_one_finished_package_does_not_finish_the_project(self):
        project = self.verified()
        project.package_ids = [Command.create({'name': f'Paket {n}', 'need': 'alat'}) for n in (1, 2)]
        self.assertEqual(set(project.package_ids.mapped('stage')), {'qualified'})
        item = self.env['product.product'].create({'name': 'Barang', 'type': 'consu', 'list_price': 100})
        order = self.env['sale.order'].create({'partner_id': self.contractor.id, 'market_project_id': project.package_ids[0].id, 'order_line': [Command.create({'product_id': item.id})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        order.picking_ids.move_ids.write({'quantity': 1, 'picked': True})
        order.picking_ids.with_context(skip_backorder=True).button_validate()
        self.Project._cron_review()
        project.sudo().package_ids[0]._follow_orders()
        project.sudo()._follow_orders()
        self.assertEqual((project.package_ids[0].stage, project.stage), ('fulfilled', 'execution'))

    # ------------------------------------------------------------------ PJ
    def test_changing_the_owner_needs_approval(self):
        project = self.verified()
        with self.assertRaises(AccessError):
            project.with_user(self.ani).user_id = self.budi
        self.env['clickerp.market.reason'].with_user(self.ani).create({'project_id': project.id, 'kind': 'owner', 'new_owner_id': self.budi.id, 'reason': 'Pindah wilayah'}).action_confirm()
        row = self.env['clickerp.market.handover'].search([('project_id', '=', project.id)])
        self.assertEqual((row.state, project.user_id), ('pending', self.ani))
        request = row.approval_request_id
        request.with_user(self.maya).action_refuse()
        self.assertEqual((row.state, project.user_id), ('rejected', self.ani))
        with self.assertRaises(UserError):
            request.sudo().action_withdraw()
        with self.assertRaises(UserError):
            request.sudo().action_draft()
        self.env['clickerp.market.reason'].with_user(self.ani).create({'project_id': project.id, 'kind': 'owner', 'new_owner_id': self.budi.id, 'reason': 'Pindah wilayah'}).action_confirm()
        row = self.env['clickerp.market.handover'].search([('project_id', '=', project.id), ('state', '=', 'pending')])
        row.approval_request_id.with_user(self.maya).action_approve()
        self.assertEqual((project.user_id, project.first_touch_user_id), (self.budi, self.ani))
        self.assertIn(self.ani, project.member_ids)

    def test_manager_names_another_owner(self):
        project = self.verified()
        self.env['clickerp.market.reason'].with_user(self.ani).create({'project_id': project.id, 'kind': 'owner', 'new_owner_id': self.budi.id, 'reason': 'Pindah wilayah'}).action_confirm()
        row = self.env['clickerp.market.handover'].search([('project_id', '=', project.id), ('state', '=', 'pending')])
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.with_user(self.ani).ok_id = self.citra
        row.with_user(self.maya).ok_id = self.maya
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.maya).action_approve()       # menunjuk dirinya sendiri
        row.with_user(self.maya).ok_id = self.citra
        row.with_user(self.maya).action_approve()
        self.assertEqual((row.state, project.user_id, project.first_touch_user_id), ('approved', self.citra, self.ani))
        change = self.env['clickerp.approval.change'].search([('res_model', '=', row._name), ('res_id', '=', row.id)])
        self.assertEqual((change.asked, change.approved), (self.budi.name, self.citra.name))

    def test_verified_project_opens_the_customer_of_another_seller(self):
        self.contractor.user_id = self.citra
        control = self.env['clickerp.sale.control']._for(self.company) or self.env['clickerp.sale.control'].create({'company_id': self.company.id})
        control.protect_mode = 'warn'
        product = self.env['product.product'].create({'name': 'Alat', 'type': 'service', 'list_price': 100})
        Order = self.env['sale.order']
        theirs = Order.create({'partner_id': self.contractor.id, 'user_id': self.citra.id, 'order_line': [Command.create({'product_id': product.id})]})
        theirs.action_confirm()
        project = self.project()
        mine = Order.create({'partner_id': self.contractor.id, 'user_id': self.ani.id, 'market_project_id': project.id})
        self.assertTrue(mine.owner_note, 'belum terverifikasi: tetap diberi tahu')
        project.evidence_ids = [Command.create({'kind': 'notice', 'source_class': 'public', 'name': 'x', 'link': '1'})]
        project.action_submit()
        project.with_user(self.maya).action_verify()
        self.env.invalidate_all()
        self.assertTrue(mine.owner_note, 'pelanggannya belum menjadi pihak proyek')
        party = self.env['clickerp.market.party'].with_user(self.ani).create({'project_id': project.id, 'partner_id': self.contractor.id, 'role': 'winner', 'cleared': True})
        self.assertFalse(party.cleared, 'sales tidak bisa menyetujuinya sendiri')
        self.env.invalidate_all()
        self.assertTrue(mine.owner_note)
        party.with_user(self.maya).cleared = True
        self.env.invalidate_all()
        self.assertFalse(mine.owner_note)
        self.assertEqual(mine._owner_conflict()['mode'], 'note', 'tetap tercatat')
        self.contractor.sudo().owner_refused_ids = self.ani
        self.env.invalidate_all()
        self.assertTrue(mine.owner_note, 'pelanggan tidak mau dilayaninya')
        self.contractor.sudo().owner_refused_ids = False
        self.assertEqual(self.contractor.user_id, self.citra)
        mine.user_id = self.budi
        self.assertTrue(mine.owner_note, 'bukan anggota proyeknya')

    # ------------------------------------------------------------------ siapa yang melihat
    def test_visibility(self):
        project = self.verified()
        Board = self.env['clickerp.market.board'].with_user(self.citra)
        self.env.flush_all()
        self.assertIn(project.id, Board.search([]).ids)
        self.assertNotIn(project, self.Project.with_user(self.citra).search([]))
        self.rule.visibility = 'closed'
        self.env.flush_all()
        self.assertNotIn(project.id, Board.search([]).ids)
        inquiry = self.inquiry()
        self.assertNotIn('Laboratorium', inquiry.market_note)
        inquiry.action_market_link()
        self.assertNotIn('Laboratorium', str(inquiry.web_read({'market_project_id': {'fields': {'display_name': {}}}})))
        self.rule.visibility = 'open'
        self.env.flush_all()
        self.assertIn(project, self.Project.with_user(self.citra).search([]))
        with self.assertRaises(AccessError):
            project.with_user(self.citra).need = 'x'

    # ------------------------------------------------------------------ peluang
    def test_opportunity_becomes_a_project(self):
        lead = self.env['crm.lead'].with_user(self.budi).create({'name': 'Alat ukur pelabuhan', 'type': 'opportunity', 'partner_name': 'Pelabuhan Uji', 'city': 'Tegal', 'expected_revenue': 500, 'user_id': self.budi.id})
        project = self.Project.browse(lead.with_user(self.budi).action_make_project()['res_id'])
        self.assertEqual((project.first_touch_user_id, project.value, project.city, lead.market_project_id), (self.budi, 500, 'Tegal', project))
        self.assertEqual(lead.with_user(self.budi).action_make_project()['res_id'], project.id)

    def test_opportunities_of_two_projects_do_not_merge(self):
        one, two = self.project(), self.project(name='Alat berat bandara', need='crane', city='Kupang', end_user_id=False)
        leads = self.env['crm.lead'].create([{'name': n, 'type': 'opportunity', 'partner_id': self.contractor.id, 'market_project_id': p.id} for n, p in (('a', one), ('b', two))])
        with self.assertRaises(UserError):
            leads.merge_opportunity()
        leads[1].market_project_id = False
        self.assertEqual(leads.merge_opportunity().market_project_id, one)

    def test_screens(self):
        project = self.verified()
        for user in (self.ani, self.maya):
            Form(project.with_user(user))
        with Form(self.Project.with_user(self.citra)) as form:
            form.name, form.city, form.need = 'Uji layar', 'Solo', 'timbangan'
        self.assertEqual(form.record.stage, 'registered')
        Form(self.rule.with_user(self.maya))
        Form(self.inquiry())
