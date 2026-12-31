from datetime import timedelta

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged

from .common import WarrantyCommon

MODEL = 'clickerp.warranty.cost'


@tagged('post_install', '-at_install', 'clickerp_warranty')
class TestWarrantyCost(WarrantyCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.viewer = new_test_user(cls.env, 'klaim_biaya', 'purchase.group_purchase_user,clickerp_pi_core.group_pi_cost', name='Pemegang Hak Biaya')
        cls.vendor = cls.env['res.partner'].with_context(skip_dedupe_check=True).create({'name': 'Pemasok Garansi', 'is_company': True})
        cls.device.write({'standard_price': 700_000, 'seller_ids': [(0, 0, {'partner_id': cls.vendor.id, 'price': 700_000})]})
        cls.part = cls.env['product.product'].create({'name': 'Sensor Uji', 'type': 'consu', 'is_storable': True, 'standard_price': 40_000})
        cls.free = cls.env['product.product'].create({'name': 'Baut Tanpa Nilai', 'type': 'consu', 'is_storable': True, 'standard_price': 0})
        cls.work = cls.env['product.product'].create({'name': 'Jasa Teknisi', 'type': 'service', 'standard_price': 25_000})
        cls.stock_in(cls.part, qty=50)
        cls.stock_in(cls.free, qty=50)

    def row(self, ticket=None, **domain):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env[MODEL].with_user(self.viewer).search([('kind', '=', 'claim'), ('source', '=', 'ticket'), ('source_id', '=', ticket.id)] if ticket else [(k, '=', v) for k, v in domain.items()])

    def claim(self, serial='KL-1', parts=None, work=0):
        ticket = self.ticket(serial=serial)
        repair = self.ask_repair(ticket)
        if work:
            self.env['repair.service.line'].create({'repair_id': repair.id, 'product_id': self.work.id, 'quantity': work})
        self.assertEqual(self.row(ticket).cost_status, 'open')
        self.finish(repair, parts)
        return ticket

    def test_parts_and_service(self):
        self.card()
        ticket = self.claim(parts={self.part: 2}, work=3)
        value = sum(ticket.sudo().repair_ids.move_ids.filtered(lambda m: m.repair_line_type == 'add').mapped('value'))
        self.assertEqual(abs(value), 80_000, 'nilai yang dicatat stok')
        entries = self.env['account.move'].search_count([])
        row = self.row(ticket)
        self.assertEqual((row.parts_cost, row.service_cost, row.total_cost, row.net_cost, row.cost_status), (80_000, 75_000, 155_000, 155_000, 'known'))
        self.assertEqual((row.product_id, row.vendor_id, row.partner_id, row.serial), (self.device, self.vendor, self.customer, 'KL-1'))
        self.assertEqual(self.env['account.move'].search_count([]), entries, 'laporannya tidak membuat jurnal')

    def test_unknown_is_not_zero(self):
        self.card()
        ticket = self.claim(parts={self.part: 1, self.free: 1})
        row = self.row(ticket)
        self.assertEqual((row.total_cost, row.cost_status, row.unknown_count), (40_000, 'partial', 1))
        self.assertIn('suku cadang', row.cost_note)
        self.card('KL-2')
        bare = self.claim('KL-2')
        self.assertEqual((self.row(bare).cost_status, self.row(bare).unknown_count), ('unknown', 1))
        group = self.env[MODEL].with_user(self.viewer)._read_group([('source_id', '=', bare.id), ('kind', '=', 'claim')], [], ['total_cost:sum', 'unknown_count:sum'])
        self.assertEqual((group[0][0] or None, group[0][1]), (None, 1))

    def test_other_costs_are_recorded_by_hand(self):
        self.card()
        ticket = self.claim()
        action = self.row(ticket).action_add_expense()
        Expense = self.env[action['res_model']].with_user(self.viewer).with_context(**action['context'])
        with Form(Expense) as form:
            form.note, form.amount = 'Ongkos kirim', 0
        self.assertEqual((self.row(ticket).total_cost, self.row(ticket).cost_status), (0, 'known'), 'nol yang ditulis orang berarti memang tanpa biaya')
        Expense.create({'note': 'Bengkel luar', 'amount': 90_000})
        row = self.row(ticket)
        self.assertEqual((row.other_cost, row.net_cost, len(row.expense_ids)), (90_000, 90_000, 2))
        with self.assertRaises(ValidationError):
            self.env['clickerp.warranty.expense'].with_user(self.viewer).create({'note': 'Tanpa klaim', 'amount': 1})

    def test_paid_and_cancelled_repairs_are_left_out(self):
        unit = self.card()
        ticket = self.ticket(serial='KL-1')
        repair = self.ask_repair(ticket)
        self.refuse(ticket)
        self.finish(repair, {self.part: 1})
        self.assertFalse(self.row(ticket))
        own = self.env['repair.order'].create({'product_id': self.device.id, 'under_warranty': True})
        self.assertFalse(self.row(source='repair', source_id=own.id), 'perbaikan barang sendiri bukan klaim pelanggan')
        loose = self.env['repair.order'].create({'product_id': self.device.id, 'under_warranty': True, 'partner_id': self.customer.id, 'lot_id': unit.lot_id.id})
        self.finish(loose, {self.part: 1})
        self.assertEqual(self.row(source='repair', source_id=loose.id).total_cost, 40_000)

    def test_replacement_less_the_vendor_credit(self):
        self.card('KL-GANTI')
        ticket = self.ticket(serial='KL-GANTI')
        ticket.with_user(self.agent).action_return_case()
        case = ticket.sudo().return_case_ids
        case.with_user(self.chief).action_send_replacement()
        self.assertEqual(self.row(ticket).cost_status, 'open')
        lot, picking = self.stock_in(self.device, 'KL-GANTI-2'), case.replacement_id
        picking.action_assign()
        picking.move_ids.move_line_ids.lot_id = lot
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        row = self.row(ticket)
        self.assertEqual((row.replacement_cost, row.total_cost, row.cost_status), (abs(picking.move_ids.value), abs(picking.move_ids.value), 'known'))
        self.assertEqual(row.replacement_cost, 700_000)
        case.sudo().claim_state = 'accepted'
        self.assertTrue(self.row(ticket).refund_waiting)
        credit = self.env['account.move'].create({'move_type': 'in_refund', 'partner_id': self.vendor.id, 'invoice_date': self.today, 'ref': 'NK-GARANSI-1',
                                                  'invoice_line_ids': [(0, 0, {'product_id': self.device.id, 'quantity': 1, 'price_unit': 500_000, 'tax_ids': [(5,)]})]})
        case.sudo().vendor_refund_id = credit
        self.assertTrue(self.row(ticket).refund_waiting, 'draf belum dihitung')
        credit.action_post()
        row = self.row(ticket)
        self.assertEqual((row.vendor_refund, row.net_cost, row.refund_waiting), (500_000, 200_000, False))

    def test_provision_of_what_was_sold(self):
        self.env['pi.landed.cost.sheet'].create({'product_tmpl_id': self.device.product_tmpl_id.id, 'fob_unit': 700_000, 'warranty_provision': 15_000, 'effective_date': self.today - timedelta(days=400)})
        self.env['pi.landed.cost.sheet'].create({'product_tmpl_id': self.device.product_tmpl_id.id, 'fob_unit': 700_000, 'warranty_provision': 99_000, 'effective_date': self.today})
        self.card()
        self.card('KL-2')
        self.claim(parts={self.part: 1})
        self.env.flush_all()
        rows = self.env[MODEL].with_user(self.viewer)._read_group([('product_id', '=', self.device.id)], ['vendor_id'], ['provision:sum', 'net_cost:sum', 'claim_count:sum', 'sold_qty:sum'])
        self.assertEqual(rows, [(self.vendor.with_user(self.viewer), 30_000, 40_000, 1, 2)])

    def test_only_cost_viewers(self):
        self.card()
        ticket = self.claim(parts={self.part: 1})
        for user in (self.agent, self.chief, self.keeper):
            with self.assertRaises(AccessError):
                self.env[MODEL].with_user(user).search([])
            if user == self.keeper:
                with self.assertRaises(AccessError):
                    self.env['clickerp.warranty.expense'].with_user(user).search([])
            shown = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()
            self.assertNotIn(self.env.ref('clickerp_warranty.menu_cost_helpdesk').id, shown)
        with self.assertRaises(AccessError):
            self.row(ticket).action_open_source()
        both = new_test_user(self.env, 'klaim_dua_hak', 'clickerp_helpdesk.group_helpdesk_user,clickerp_pi_core.group_pi_cost')
        self.assertEqual(self.row(ticket).with_user(both).action_open_source()['res_id'], ticket.id)
        self.assertIn(self.env.ref('clickerp_warranty.menu_cost_helpdesk').id, self.env['ir.ui.menu'].with_user(both)._visible_menu_ids())
        Form(self.row(ticket))
        self.env[MODEL].with_user(self.viewer).get_views([(False, name) for name in ('list', 'form', 'pivot', 'graph', 'search')])

    def test_other_companies_are_hidden(self):
        self.card()
        ticket = self.claim(parts={self.part: 1})
        other = self.env['res.company'].create({'name': 'Perusahaan Biaya Lain'})
        stranger = new_test_user(self.env, 'klaim_asing', 'base.group_user,clickerp_pi_core.group_pi_cost', company_id=other.id, company_ids=[(6, 0, other.ids)])
        self.assertTrue(self.row(ticket))
        self.assertFalse(self.env[MODEL].with_user(stranger).search([]))
