from odoo.tests import TransactionCase, new_test_user


class AssetCommon(TransactionCase):
    """Dua pelanggan, satu alat bernomor seri, dan pengiriman lewat pesanan sungguhan."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.tz = 'Asia/Jakarta'
        cls.agent = new_test_user(cls.env, 'agen_garansi', 'base.group_user,clickerp_helpdesk.group_helpdesk_user', name='Agen Garansi')
        cls.agent.tz = 'Asia/Jakarta'
        Partner = cls.env['res.partner'].with_context(skip_dedupe_check=True)
        cls.customer = Partner.create({'name': 'PT Batu Rijang', 'is_company': True, 'email': 'alat@baturijang.test'})
        cls.other = Partner.create({'name': 'CV Lembah Sagu', 'is_company': True})
        cls.device = cls.env['product.product'].create({'name': 'Anemometer Garansi', 'type': 'consu', 'is_storable': True, 'tracking': 'serial',
                                                        'default_code': 'ANG-1'})
        cls.plain = cls.env['product.product'].create({'name': 'Baterai Garansi', 'type': 'consu', 'is_storable': True})
        cls.team = cls.env['clickerp.helpdesk.team'].create({'name': 'Tim Garansi'})

    @classmethod
    def stock_in(cls, product, serial=None, qty=1):
        lot = cls.env['stock.lot'].create({'name': serial, 'product_id': product.id}) if serial else cls.env['stock.lot']
        warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.env['stock.quant']._update_available_quantity(product, warehouse.lot_stock_id, qty, lot_id=lot or None)
        return lot

    @classmethod
    def deliver(cls, partner, product, serial=None, warranty='12 bln', date=None, qty=1):
        lot = cls.stock_in(product, serial, qty)
        order = cls.env['sale.order'].create({'partner_id': partner.id, 'order_line': [
            (0, 0, {'product_id': product.id, 'product_uom_qty': qty, 'price_unit': 5_000_000, 'quote_warranty': warranty})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        for line in picking.move_ids.move_line_ids:
            line.lot_id = lot or line.lot_id
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        assert picking.state == 'done', picking.state
        if date:
            picking.move_ids.move_line_ids.date = date
        return order, picking

    def ticket(self, **vals):
        return self.env['clickerp.helpdesk.ticket'].with_user(self.agent).create({'name': 'Alat bermasalah', 'team_id': self.team.id, **vals})
