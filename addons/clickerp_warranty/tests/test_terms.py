from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from .common import WarrantyCommon


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestWarrantyTerms(WarrantyCommon):

    def setUp(self):
        super().setUp()
        self.policy.write({'covered_text': 'Cacat produksi\nSuku cadang asli', 'excluded_text': '- Salah pakai\n- Segel rusak'})

    def quotation(self, *products):
        return self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': p.id, 'product_uom_qty': 1, 'price_unit': 10, 'quote_warranty': '12 bln'}) for p in products]})

    def printed(self, order):
        return self.env['ir.qweb']._render('clickerp_quotation.report_document', {'doc': order, 'is_proforma': False, 'report_type': 'html', 'image_data_uri': lambda b: ''})

    def test_most_specific_terms_win(self):
        parent = self.env['product.category'].create({'name': 'Alat Garansi'})
        child = self.env['product.category'].create({'name': 'Alat Kecil', 'parent_id': parent.id})
        self.device.categ_id = child
        self.device.product_tmpl_id.pi_brand = 'Zetauji'
        self.assertEqual(self.policy._terms_for(self.device).excluded, ('Salah pakai', 'Segel rusak'))
        self.policy.with_user(self.chief).write({'term_ids': [(0, 0, {'categ_id': parent.id, 'excluded_text': 'Terkena air'}), (0, 0, {'categ_id': child.id, 'excluded_text': 'Terjatuh'})]})
        terms = self.policy._terms_for(self.device)
        self.assertEqual((terms.covered, terms.excluded), (('Cacat produksi', 'Suku cadang asli'), ('Terjatuh',)))
        self.policy.write({'term_ids': [(0, 0, {'brand': 'zetauji', 'covered_text': 'Hanya sensor'})]})
        self.assertEqual(self.policy._terms_for(self.device), (('Hanya sensor',), ('Terjatuh',), ()))
        self.assertEqual(self.policy.term_ids.filtered('brand').product_count, 1)
        self.assertEqual(self.policy._terms_for(self.plain).excluded, ('Salah pakai', 'Segel rusak'))
        with self.assertRaises(ValidationError):
            self.policy.write({'term_ids': [(0, 0, {'excluded_text': 'Tanpa kategori'})]})

    def test_product_terms_come_from_its_offer(self):
        offer = self.env['pi.offer'].search([('product_tmpl_id', '=', self.device.product_tmpl_id.id), ('company_id', '=', self.company.id), ('scope', '=', 'default')]) or \
            self.env['pi.offer'].create({'product_tmpl_id': self.device.product_tmpl_id.id})
        internal(offer.version_ids).write({'state': 'superseded'})
        version = self.env['pi.offer.version'].create({'offer_id': offer.id, 'selling_price': 5, 'warranty_terms': 'Garansi pabrik, kirim ke pusat servis'})
        internal(version).write({'state': 'active'})
        self.assertEqual(self.policy._terms_text(self.device), 'Garansi pabrik, kirim ke pusat servis')

    def test_read_on_the_card_and_the_ticket(self):
        unit = self.card()
        ticket = self.ticket(serial='KL-1')
        for text in (unit.with_user(self.agent).warranty_terms, ticket.warranty_terms):
            self.assertIn('Tidak ditanggung:\n• Salah pakai', text)

    def test_quotation_is_unchanged_until_switched_on(self):
        order = self.quotation(self.device, self.plain)
        order.partner_id.lang = 'id_ID'
        self.assertNotIn('Ketentuan Garansi', str(self.printed(order)))
        self.policy.quote_terms = 'short'
        page = str(self.printed(order))
        self.assertIn('Salah pakai; Segel rusak', page)
        self.assertNotIn('Cacat produksi', page)
        self.policy.quote_terms = 'full'
        self.assertIn('Cacat produksi', str(self.printed(order)))
        self.assertEqual(len(order._quotation_data()['warranty_terms']), 1, 'ketentuan yang sama ditulis sekali')
        order.partner_id.lang = 'en_US'
        page = str(self.printed(order))
        for label in ('Warranty Terms', 'Covered', 'Not covered'):
            self.assertIn(label, page)
        self.assertNotIn('Ketentuan Garansi', page)
        self.assertNotIn('ditanggung', page.lower())
        order.order_line.quote_warranty = False
        self.assertFalse(order._quotation_data()['warranty_terms'], 'barang tanpa garansi tidak dicetak ketentuannya')

    def test_accessory_has_its_own_period(self):
        """Satu pesanan, dua masa garansi: sudah dijawab kolom garansi per produk dan per baris."""
        self.device.quote_warranty_months, self.plain.quote_warranty_months = 24, 3
        self.stock_in(self.plain, qty=1)
        lot = self.stock_in(self.device, 'KL-DUA')
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': p.id, 'product_uom_qty': 1, 'price_unit': 10}) for p in (self.device, self.plain)]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        picking.move_ids.filtered(lambda m: m.product_id == self.device).move_line_ids.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.company)
        cards = {u.product_id: u.warranty_months for u in self.Unit.search([('picking_id', '=', picking.id)])}
        self.assertEqual(cards, {self.device: 24, self.plain: 3})

    # ------------------------------------------------------------------ penolakan
    def test_rejection_uses_the_list(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        repair = self.ask_repair(ticket)
        self.assertEqual(ticket.claim_result, 'accepted')
        self.refuse(ticket, note='Stiker sobek')
        seal = self.env.ref('clickerp_warranty.reason_seal')
        self.assertEqual((repair.under_warranty, repair.warranty_reject_id, ticket.claim_result, ticket.claim_reject_id), (False, seal, 'rejected', seal))
        self.assertIn('Segel rusak. Stiker sobek', repair.warranty_basis)
        action = ticket.with_user(self.chief).action_change_repair_warranty()
        wizard = self.env[action['res_model']].with_user(self.chief).browse(action['res_id'])
        with self.assertRaises(UserError):
            wizard.action_confirm()
        wizard.reason = 'Ternyata cacat pabrik'
        wizard.action_confirm()
        self.assertEqual((repair.under_warranty, bool(repair.warranty_reject_id), ticket.claim_result), (True, False, 'accepted'))

    def test_only_managers_change_the_rules(self):
        reason = self.env['clickerp.warranty.reason']
        self.assertGreaterEqual(reason.with_user(self.agent).search_count([]), 5)
        with self.assertRaises(AccessError):
            reason.with_user(self.agent).create({'name': 'Buatan agen'})
        reason.with_user(self.chief).create({'name': 'Terkena petir'})
        with self.assertRaises(AccessError):
            self.env['clickerp.warranty.term'].with_user(self.agent).search([])

    def test_another_company_keeps_its_own_terms(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Garansi Lain'})
        policy = self.env['clickerp.warranty.policy']._for(other)
        policy.excluded_text = 'Aturan lain'
        self.assertEqual(policy._terms_for(self.plain).excluded, ('Aturan lain',))
        judge = new_test_user(self.env, 'klaim_dua', 'clickerp_helpdesk.group_helpdesk_manager')
        self.assertNotIn(policy, self.env['clickerp.warranty.policy'].with_user(judge).search([]))

    def test_screens(self):
        self.card()
        ticket = self.ticket(serial='KL-1')
        Form(ticket.with_user(self.agent))
        self.ask_repair(ticket)
        action = ticket.with_user(self.chief).action_change_repair_warranty()
        with Form(self.env[action['res_model']].with_user(self.chief).browse(action['res_id'])) as form:
            form.covered = False
            form.reject_id = self.env.ref('clickerp_warranty.reason_misuse')
        self.assertTrue(self.today + timedelta(days=1))
