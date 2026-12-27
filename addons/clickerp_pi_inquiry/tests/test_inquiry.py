from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.tests.common import PiCommon


class InquiryCommon(PiCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')
        cls.department = cls.env['hr.department'].create({'name': 'Pemasaran'})

    def customer_inquiry(self, lines=(), user=None, **vals):
        env = self.env(user=user or self.sales)
        return env['pi.inquiry'].create({'origin': 'customer', 'partner_id': self.partner.id, **vals,
                                         'line_ids': [(0, 0, dict(l)) for l in lines]})

    def internal_inquiry(self, lines=(), user=None, **vals):
        env = self.env(user=user or self.tech)
        return env['pi.inquiry'].create({'origin': 'internal', 'department_id': self.department.id, 'purpose_kind': 'price_check',
                                         'purpose_text': 'Cek harga terbaru', **vals,
                                         'line_ids': [(0, 0, dict(l)) for l in lines]})

    def ready_product(self, name='Anemometer Testo 425', part='0560 4251', **vals):
        product = self.make_product(name, pi_part_number=part, **vals)
        self.verify(product)
        self.make_version(product, approve=True)
        return product


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestInquiry(InquiryCommon):

    # ------------------------------------------------------------------ asal & lead
    def test_customer_inquiry_creates_lead_and_links_existing_partner_by_email(self):
        self.partner.email = 'beli@pelangganuji.co.id'
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create({
            'origin': 'customer', 'customer_name': 'Pelanggan Uji', 'email_from': 'beli@pelangganuji.co.id'})
        self.assertTrue(inquiry.lead_id)
        self.assertEqual(inquiry.partner_id, self.partner)
        self.assertEqual(inquiry.lead_id.partner_id, self.partner)
        fresh = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'customer_name': 'CV Baru Sekali'})
        self.assertEqual(fresh.lead_id.partner_name, 'CV Baru Sekali')
        self.assertFalse(fresh.partner_id)
        # Tanpa fitur Lead, permintaan langsung menjadi peluang supaya tampil di Pipeline
        uses_leads = self.sales.has_group('crm.group_use_lead')
        self.assertEqual(fresh.lead_id.type, 'lead' if uses_leads else 'opportunity')
        self.assertTrue(fresh.lead_id.stage_id)

    def test_internal_requirements(self):
        for purpose in ('price_check', 'product_exploration', 'content_info', 'internal_procurement'):
            inquiry = self.internal_inquiry(purpose_kind=purpose)
            self.assertFalse(inquiry.lead_id)
            self.assertFalse(inquiry.partner_id)
            self.assertEqual(inquiry.requester_id, self.tech)
        with self.assertRaises(ValidationError):
            self.env['pi.inquiry'].with_user(self.tech).create({'origin': 'internal', 'purpose_kind': 'price_check'})
        with self.assertRaises(ValidationError):
            self.internal_inquiry(partner_id=self.partner.id)

    def test_only_sales_may_create_customer_inquiry(self):
        with self.assertRaises(AccessError):
            self.customer_inquiry(user=self.tech)

    def test_internal_requester_sees_only_own(self):
        mine = self.internal_inquiry(user=self.tech)
        other = self.customer_inquiry()
        visible = self.env['pi.inquiry'].with_user(self.tech).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(other, visible)

    def test_cardinality(self):
        product = self.ready_product()
        first = self.customer_inquiry([{'name': 'a', 'product_tmpl_id': product.id}, {'name': 'b', 'product_tmpl_id': product.id}])
        second = self.customer_inquiry([{'name': 'c', 'product_tmpl_id': product.id}], lead_id=first.lead_id.id)
        self.assertEqual(first.lead_id, second.lead_id)
        self.assertEqual(len(first.lead_id.pi_inquiry_ids), 2)
        self.assertEqual(len(first.line_ids), 2)
        lines = self.env['pi.inquiry.line'].search([('product_tmpl_id', '=', product.id)])
        self.assertEqual(len(lines.inquiry_id), 2)

    def test_channels_are_data(self):
        channel = self.env['pi.inquiry.channel'].create({'name': 'Marketplace', 'code': 'mkt'})
        self.assertEqual(self.customer_inquiry(channel_id=channel.id).channel_id, channel)
        self.assertGreaterEqual(self.env['pi.inquiry.channel'].search_count([]), 6)

    # ------------------------------------------------------------------ pencocokan
    def test_exact_part_number_alias_and_typo(self):
        maker = self.env['pi.manufacturer'].create({'name': 'Testo SE', 'aliases': 'Testo'})
        a = self.make_product('Anemometer Testo 425', pi_part_number='0560 4251', pi_manufacturer_id=maker.id, pi_model='425')
        b = self.make_product('Termometer Kimo', pi_part_number='KT-99', pi_brand='Kimo', pi_model='KT99')
        Service = self.env['pi.matching.service']
        top = Service.find_matches('butuh part 05604251 segera')[0]
        self.assertEqual((top['product'], top['score'], top['matched_by']), (a, 100, 'rule'))
        top = Service.find_matches('mohon penawaran testo 425')[0]
        self.assertEqual(top['product'], a)
        self.assertGreaterEqual(top['score'], 85)
        self.assertTrue(top['reasons'])
        matches = Service.find_matches('anemomter testo')
        self.assertEqual(matches[0]['product'], a, 'salah ketik tetap ketemu')
        self.assertFalse([m for m in Service.find_matches('mesin cuci piring industri') if m['score'] >= 60])
        self.assertEqual(Service.find_matches('KT-99')[0]['product'], b)

    def test_requirements_adjust_score(self):
        product = self.make_product('Anemometer IP65', pi_part_number='AN65', description_sale='tahan air IP65')
        line = self.customer_inquiry([{'name': 'AN65', 'requirement_ids': [
            (0, 0, {'name': 'IP', 'value': 'IP65'}), (0, 0, {'name': 'Warna', 'value': 'ungu'})]}]).line_ids
        line.action_match()
        match = line.match_ids.filtered(lambda m: m.product_tmpl_id == product)
        self.assertIn('IP65', match.reasons)
        self.assertIn('Belum terbukti', match.reasons)

    def test_classification(self):
        ready = self.ready_product()
        no_offer = self.make_product('Tanpa Penawaran')
        candidate = self.make_product('Kandidat', pi_state='candidate')
        dead = self.make_product('Dihentikan')
        dead.with_user(self.admin_product).action_pi_discontinue()
        expired = self.make_product('Kedaluwarsa')
        self.verify(expired)
        self.shift(self.make_version(expired, approve=True), 'selling_price', -10, -1)
        inquiry = self.customer_inquiry([
            {'name': 'a', 'product_tmpl_id': ready.id}, {'name': 'b', 'product_tmpl_id': no_offer.id},
            {'name': 'c', 'product_tmpl_id': candidate.id}, {'name': 'd', 'product_tmpl_id': dead.id},
            {'name': 'e', 'product_tmpl_id': expired.id}, {'name': 'zzzz qqqq tidak ada'}])
        inquiry.action_analyze()
        self.assertEqual(inquiry.line_ids.mapped('match_status'),
                         ['ready', 'incomplete', 'incomplete', 'unfulfillable', 'expired', 'unmatched'])
        self.assertEqual(inquiry.state, 'analyzing')

    def test_blocked_product_cannot_be_chosen(self):
        product = self.ready_product()
        line = self.customer_inquiry([{'name': 'Testo 425'}]).line_ids
        line.action_match()
        match = line.match_ids.filtered(lambda m: m.product_tmpl_id == product)
        product.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'Recall'})
        with self.assertRaises(UserError):
            match.action_choose()
        with self.assertRaises(ValidationError):
            line.write({'product_tmpl_id': product.id})

    def test_match_choice_keeps_reasons_and_line_not_done_automatically(self):
        product = self.ready_product()
        line = self.customer_inquiry([{'name': '0560 4251'}]).line_ids
        line.action_match()
        self.assertEqual(line.match_status, 'pending', 'menemukan produk tidak menyelesaikan baris')
        self.assertFalse(line.product_tmpl_id)
        match = line.match_ids[0]
        self.assertEqual(match.action_choose()['tag'], 'soft_reload', 'Tombol Penawaran Cepat bergantung pada inquiry-nya, jadi layarnya dimuat ulang')
        self.assertEqual((line.product_tmpl_id, line.match_status), (product, 'ready'))
        self.assertTrue(match.chosen and match.reasons)
        self.assertFalse(line.quoted)

    def test_system_fields_cannot_be_forged(self):
        line = self.customer_inquiry([{'name': 'x'}]).line_ids
        for vals in ({'match_status': 'ready'}, {'quoted': True}):
            with self.assertRaises(UserError):
                line.write(vals)
        with self.assertRaises(UserError):
            line.inquiry_id.write({'state': 'won'})

    def test_ai_suggestions_limited_to_readable_products(self):
        product = self.ready_product()
        line = self.customer_inquiry([{'name': 'alat ukur angin'}]).line_ids
        with patch.object(self.env.registry['clickerp.ai.service'], 'ask_json', lambda *a, **k: {'matches': [
                {'id': product.id, 'score': 99, 'reason': 'cocok'}, {'id': 999999, 'score': 99, 'reason': 'palsu'}]}):
            line.action_ai_suggest()
        self.assertEqual(line.match_ids.product_tmpl_id, product)
        self.assertEqual((line.match_ids.matched_by, line.match_ids.score), ('ai', 80))
        self.assertEqual(line.match_status, 'pending')

    # ------------------------------------------------------------------ discovery
    def test_discovery_task_once_and_event(self):
        inquiry = self.customer_inquiry([{'name': 'Gas detector H2S portable zzz'}])
        inquiry.action_analyze()
        line = inquiry.line_ids
        self.assertEqual(line.match_status, 'unmatched')
        event = self.env['clickerp.domain.event'].search([('code', '=', 'pi.inquiry.line.unmatched'), ('res_id', '=', line.id)])
        self.assertEqual(len(event), 1)
        event._process()
        self.assertTrue(line.discovery_task_id)
        task = line.discovery_task_id
        line.action_request_discovery()
        self.assertEqual(line.discovery_task_id, task)
        self.assertEqual(inquiry.state, 'sourcing')

    # ------------------------------------------------------------------ penawaran
    def test_quick_quote_only_ready_lines_then_quoted_and_won(self):
        ready = self.ready_product()
        other = self.make_product('Tanpa Penawaran')
        inquiry = self.customer_inquiry([{'name': 'a', 'product_tmpl_id': ready.id, 'qty': 3},
                                         {'name': 'b', 'product_tmpl_id': other.id}])
        action = inquiry.action_quick_quote()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual(order.order_line.product_id, ready.product_variant_id)
        self.assertEqual((order.order_line.product_uom_qty, order.order_line.price_unit), (3, 1000.0))
        self.assertEqual(order.opportunity_id, inquiry.lead_id)
        self.assertTrue(order.validity_date)
        self.assertEqual(inquiry.line_ids[0].sale_line_id, order.order_line)
        self.assertFalse(inquiry.line_ids[0].quoted)
        self.assertNotEqual(inquiry.state, 'quoted', 'belum terbit')
        order.action_quotation_sent()
        self.assertTrue(inquiry.line_ids[0].quoted)
        self.assertEqual(inquiry.state, 'quoted')
        order.action_confirm()
        self.assertEqual(inquiry.state, 'won')

    def test_quoted_requires_passing_eligibility_at_send_time(self):
        product = self.ready_product()
        inquiry = self.customer_inquiry([{'name': 'a', 'product_tmpl_id': product.id}])
        order = self.env['sale.order'].browse(inquiry.action_quick_quote()['res_id'])
        product.with_user(self.admin_product).write({'pi_blocked': True, 'pi_block_reason': 'Recall'})
        order.action_quotation_sent()
        self.assertFalse(inquiry.line_ids.quoted)
        self.assertNotEqual(inquiry.state, 'quoted')

    def test_quick_quote_rejects_without_ready_lines_and_for_internal(self):
        inquiry = self.customer_inquiry([{'name': 'zzz tak ada'}])
        with self.assertRaises(UserError):
            inquiry.action_quick_quote()
        product = self.ready_product()
        internal = self.internal_inquiry([{'name': 'a', 'product_tmpl_id': product.id}], user=self.sales)
        with self.assertRaises(UserError):
            internal.action_quick_quote()
        internal.action_share_result()
        self.assertFalse(internal.sale_order_ids)
        with self.assertRaises(UserError):
            self.env['pi.quote.builder'].with_user(self.sales)._from_inquiry(internal)

    def test_lead_quick_quote_wizard(self):
        ready = self.ready_product()
        other = self.make_product('Tanpa Penawaran')
        lead = self.env['crm.lead'].with_user(self.sales).create({'name': 'L', 'partner_id': self.partner.id})
        action = lead.action_pi_quick_quote()
        wizard = self.env['pi.quick.quote'].with_user(self.sales).browse(action['res_id'])
        wizard.line_ids = [(0, 0, {'product_tmpl_id': other.id})]
        with self.assertRaises(UserError):
            wizard.action_create()
        wizard.line_ids = [(5, 0, 0), (0, 0, {'product_tmpl_id': ready.id, 'qty': 2})]
        self.assertEqual(wizard.line_ids.eligibility_status, 'eligible')
        order = self.env['sale.order'].browse(wizard.action_create()['res_id'])
        self.assertEqual(order.opportunity_id, lead)
        self.assertEqual(order.order_line.product_uom_qty, 2)

    def test_new_version_reclassifies_open_lines(self):
        product = self.make_product('Akan Siap')
        self.verify(product)
        inquiry = self.customer_inquiry([{'name': 'a', 'product_tmpl_id': product.id}])
        self.assertEqual(inquiry.line_ids.match_status, 'incomplete')
        self.make_version(product, approve=True)
        self.env['clickerp.domain.event']._cron_process()
        self.assertEqual(inquiry.line_ids.match_status, 'ready')
        self.assertEqual(inquiry.state, 'matched')

    def test_unmet_demand_separates_origin(self):
        self.customer_inquiry([{'name': 'zzqx wvkj satu'}]).action_analyze()
        self.internal_inquiry([{'name': 'qqjz pxvw dua'}], user=self.sales).action_analyze()
        groups = self.env['pi.inquiry.line']._read_group(
            [('match_status', '=', 'unmatched')], ['origin'], ['__count'])
        self.assertEqual({origin for origin, _count in groups}, {'customer', 'internal'})

    def test_attachments_are_centralized(self):
        inquiry = self.customer_inquiry()
        self.env['ir.attachment'].create({'name': 'spek.txt', 'raw': b'x', 'res_model': 'pi.inquiry', 'res_id': inquiry.id})
        self.assertTrue(self.env['clickerp.documents.document'].search([('res_model', '=', 'pi.inquiry'), ('res_id', '=', inquiry.id)]))

    def test_lead_guide_reaches_role_holders_through_implied_groups(self):
        role = self.env['res.groups'].create({'name': 'Peran uji', 'implied_ids': [(4, self.env.ref('clickerp_pi_core.group_pi_sales').id)]})
        user = self.env['res.users'].create({'name': 'pi_role', 'login': 'pi_role_user', 'group_ids': [(6, 0, [
            self.env.ref('base.group_user').id, role.id])]})
        lead = self.env['crm.lead'].with_user(user).create({'name': 'L', 'user_id': user.id})
        codes = [g['code'] for g in self.env['clickerp.guide.service'].with_user(user).for_record('crm.lead', lead.id)]
        self.assertIn('guide_pi_lead', codes)

    def test_insights_run_for_sales(self):
        self.customer_inquiry([{'name': 'zzqx wvkj'}]).action_analyze()
        self.env['clickerp.insight'].sudo()._refresh_for(self.sales)
        self.assertTrue(self.env['clickerp.insight'].sudo().search([('user_id', '=', self.sales.id),
                                                                    ('code', '=', 'pi_unmatched_demand')]))
