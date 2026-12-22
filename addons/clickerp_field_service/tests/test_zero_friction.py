from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_field_service', 'zf1')
class TestFieldServiceZeroFriction(TransactionCase):
    """Material hanya keluar dari stok sekali; data tiket ikut ke tugas (ZF-030)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project = cls.env.ref('clickerp_field_service.project_fsm')
        cls.project.write({'fsm_track_stock': True, 'fsm_confirm_order': True, 'fsm_require_signature': False, 'fsm_worksheet_template_id': False})
        cls.customer = cls.env['res.partner'].create({'name': 'Pelanggan FSM ZF'})
        cls.product = cls.env['product.product'].create({'name': 'Suku Cadang ZF', 'type': 'consu', 'is_storable': True, 'lst_price': 50000})

    def _task(self):
        if 'sale_line_id' not in self.env['stock.move']._fields:
            self.skipTest('sale_stock tidak terpasang')
        return self.env['project.task'].create({
            'name': 'Servis ZF', 'project_id': self.project.id, 'partner_id': self.customer.id,
            'fsm_material_ids': [(0, 0, {'product_id': self.product.id, 'quantity': 2})]})

    def _moves(self):
        return self.env['stock.move'].search([('product_id', '=', self.product.id), ('state', '!=', 'cancel')])

    def test_validate_then_invoice_moves_stock_once(self):
        task = self._task()
        task.action_fsm_validate()
        task.action_fsm_create_invoice()
        self.assertEqual(sum(self._moves().mapped('product_uom_qty')), 2)
        self.assertEqual(self._moves().sale_line_id.order_id, task.fsm_sale_order_id)

    def test_invoice_then_validate_moves_stock_once(self):
        task = self._task()
        task.action_fsm_create_invoice()
        task.action_fsm_validate()
        self.assertEqual(sum(self._moves().mapped('product_uom_qty')), 2)
        self.assertTrue(task.fsm_picking_id)

    def test_draft_order_confirmed_later_moves_stock_once(self):
        self.project.fsm_confirm_order = False
        task = self._task()
        task.action_fsm_create_invoice()
        task.action_fsm_validate()
        task.fsm_sale_order_id.action_confirm()
        self.assertEqual(sum(self._moves().mapped('product_uom_qty')), 2)

    def test_ticket_carries_priority_and_attachments(self):
        team = self.env['clickerp.helpdesk.team'].search([], limit=1)
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'AC bocor', 'team_id': team.id, 'partner_id': self.customer.id, 'priority': '3'})
        self.env['ir.attachment'].create({'name': 'foto.txt', 'res_model': ticket._name, 'res_id': ticket.id, 'raw': b'x'})
        ticket.action_create_fsm_task()
        task = ticket.fsm_task_id
        self.assertNotEqual(task.priority, '0')
        self.assertEqual(self.env['ir.attachment'].search([('res_model', '=', 'project.task'), ('res_id', '=', task.id)]).mapped('name'), ['foto.txt'])
