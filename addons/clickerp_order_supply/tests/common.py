from datetime import datetime, time, timedelta

from odoo.tools import format_date

from odoo.addons.clickerp_roles.tests.test_insights_operation import OperationCase


class SupplyCase(OperationCase):
    """Pesanan dan pembelian kecil. `sell` dan `buy` memakai akun sales dan pembeli, bukan Administrator."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.keeper = cls.person('Gudang Insight', 'role_warehouse')
        cls.cable = cls.item('Kabel Uji')
        cls.stock = cls.warehouse.lot_stock_id

    @classmethod
    def item(cls, name, vendor=True, **vals):
        return cls.env['product.product'].create({'name': name, 'is_storable': True, 'list_price': 50000, 'seller_ids': [(0, 0, {'partner_id': cls.vendor.id, 'price': 20000})] if vendor else [], **vals})

    def day(self, days=0):
        return self.company._clickerp_local_day() + timedelta(days=days)

    def moment(self, days):
        return datetime.combine(self.day(days), time(5))

    def short(self, days):
        """Tanggal seperti tampil di layar; tahunnya disebut bila bukan tahun ini."""
        day = self.day(days)
        return format_date(self.env, day, lang_code=self.company.partner_id.lang or 'en_US', date_format='d MMM' if day.year == self.day().year else 'd MMM y')

    def sell(self, lines, days=30, confirm=True, **vals):
        order = self.env['sale.order'].with_user(self.sales).create({
            'partner_id': self.partner.id, 'user_id': self.sales.id, 'commitment_date': self.moment(days),
            'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': qty, 'price_unit': 100000}) for product, qty in lines.items()], **vals})
        if confirm:
            order.sudo().action_confirm()
        return order.sudo()

    def buy(self, lines, days=5, confirm=True, **vals):
        order = self.env['purchase.order'].with_user(self.supply).create({
            'partner_id': self.vendor.id, 'user_id': self.supply.id,
            'order_line': [(0, 0, {'product_id': product.id, 'product_qty': qty, 'price_unit': 54321, 'date_planned': self.moment(days)}) for product, qty in lines.items()], **vals})
        if confirm:
            order.sudo().button_confirm()
        return order.sudo()

    def have(self, product, qty):
        self.env['stock.quant'].sudo()._update_available_quantity(product, self.stock, qty)

    def receive(self, purchase, qty=None):
        """Terima semua, atau sebagian dengan sisa menunggu di penerimaan berikutnya."""
        picking = purchase.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty if qty is None else qty
            move.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.sync()

    def ship(self, order):
        picking = order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
        for move in picking.move_ids:
            move.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.sync()

    def sync(self):
        self.env.flush_all()
        self.env.invalidate_all()
        self.env['sale.order']._cron_sync_ready_date()

    def state(self, order, product=None):
        self.sync()
        return order.order_line.filtered(lambda l: not product or l.product_id == product).supply_state
